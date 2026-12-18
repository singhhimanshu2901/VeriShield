"""
api.py
------
FastAPI wrapper around the detection pipeline (ingestion -> features ->
tier1 -> tier2 -> persistence).

Ensures non-existent, invalid, or scrape-blocked profiles are NEVER
falsely labeled as "clean".
"""

import datetime as dt
import re
import traceback
from ingestion import RawProfile, ingest_profile

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from config import settings
from database import save_analysis_result
from features import build_feature_vector
from ingestion import ingest_profile
from tier1_model import predict as tier1_predict
from tier2_gemini import analyze_with_gemini

app = FastAPI(title="VeriShield Hybrid Fake Profile Detection API", version="1.0.1")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://veri-shield-nine.vercel.app",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_origin_regex=r"^chrome-extension://.*$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class DOMData(BaseModel):
    title: str | None = None
    bio: str | None = None
    followers: int | None = None
    following: int | None = None


class AnalyzeRequest(BaseModel):
    platform: str
    search_type: str  # "profile_link" | "username"
    value: str
    dom_data: DOMData | None = None

PLATFORM_URL_TEMPLATES = {
    "instagram": "https://www.instagram.com/{username}/",
    "facebook": "https://www.facebook.com/{username}",
    "x": "https://x.com/{username}",
    "linkedin": "https://www.linkedin.com/in/{username}/",
}

VALID_HANDLE_RE = re.compile(r"^[a-zA-Z0-9._-]{1,64}$")


def resolve_profile_url(platform: str, search_type: str, value: str) -> tuple[str, str]:
    """Returns (url, handle)."""
    value = value.strip()
    if search_type == "profile_link":
        if not (value.startswith("http://") or value.startswith("https://")):
            raise HTTPException(status_code=400, detail="Profile link must be a valid URL.")
        return value, value.rstrip("/").split("/")[-1].lstrip("@")

    if search_type == "username":
        username = value.lstrip("@")
        template = PLATFORM_URL_TEMPLATES.get(platform)
        if not template:
            raise HTTPException(status_code=400, detail=f"Unsupported platform: {platform}")
        return template.format(username=username), username

    raise HTTPException(status_code=400, detail=f"Unsupported search_type: {search_type}")


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "verishield", "version": "1.0.1"}


@app.post("/api/analyze")
def analyze(req: AnalyzeRequest):
    try:
        url, handle = resolve_profile_url(req.platform, req.search_type, req.value)
        now_iso = dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00", "Z")

        # 1. Catch syntactically invalid usernames immediately (e.g. commas, quotes, slashes)
        if req.search_type == "username" and not VALID_HANDLE_RE.match(handle):
            verdict = {
                "threat_type": "invalid_handle",
                "confidence": 0.95,
                "evidence_points": [
                    f"Handle '@{handle}' contains invalid characters or formatting for {req.platform}.",
                    "Account is unlikely to exist in this form or may be obfuscated.",
                ],
                "recommended_action": "flag_for_review",
            }
            snapshot_id = save_analysis_result(
                url=url,
                raw_metadata={"handle": handle, "fetch_status": "invalid_handle"},
                features={},
                tier1_score=0.90,
                threshold=settings.ESCALATION_THRESHOLD,
                escalated=True,
                forensic_verdict=verdict,
            )
            return {
                "profile_url": url,
                "platform": req.platform,
                "snapshot_id": snapshot_id,
                "tier1_score": 0.90,
                "escalated": True,
                "threat_type": verdict["threat_type"],
                "confidence": verdict["confidence"],
                "evidence_points": verdict["evidence_points"],
                "recommended_action": verdict["recommended_action"],
                "timestamp": now_iso,
            }

        # 2. Use live DOM data from Chrome Extension if provided; otherwise scrape server-side
        if req.dom_data and (req.dom_data.bio or req.dom_data.followers is not None):
            profile = RawProfile(
                url=url,
                handle=handle,
                title=req.dom_data.title or f"@{handle}",
                description=req.dom_data.bio,
                bio=req.dom_data.bio,
                followers=req.dom_data.followers,
                following=req.dom_data.following,
                fetch_status="ok",
            )
        else:
            profile = ingest_profile(url)
            
        fv = build_feature_vector(profile)
        tier1_score = tier1_predict(fv)
        
        fv = build_feature_vector(profile)
        tier1_score = tier1_predict(fv)

        # Heuristic risk boost for strong, unambiguous scam/bot signals
        bio_text = (profile.bio or profile.description or "").lower()
        scam_keywords = [
            "double your crypto",
            "guaranteed profit",
            "verify your wallet",
            "free giveaway",
            "whatsapp me",
            "whatsapp immediately",
            "dm for crypto",
            "buy crypto from my link",
            "send usdt",
            "airdrop",
            "seed phrase",
        ]
        matched_scam_terms = [kw for kw in scam_keywords if kw in bio_text]

        boost = 0.0
        if matched_scam_terms:
            # +0.20 for first scam phrase, +0.08 per extra phrase (capped at +0.40)
            boost += min(0.40, 0.20 + 0.08 * (len(matched_scam_terms) - 1))

        if profile.followers is not None and profile.following is not None:
            if profile.following >= 500 and profile.followers <= 50:
                boost += 0.15  # Extreme mass-following bot ratio
            elif profile.following > 100 and profile.followers > 0 and (profile.following / profile.followers) >= 10:
                boost += 0.10

        if getattr(fv, "handle_entropy", 0.0) > 3.5:
            boost += 0.08

        tier1_score = min(0.99, tier1_score + boost)

        # 3. Handle missing / non-existent profiles explicitly
        if profile.fetch_status == "not_found":
            verdict = {
                "threat_type": "not_found",
                "confidence": 0.90,
                "evidence_points": [
                    f"Profile '{url}' returned HTTP 404 or 'Page Not Found'.",
                    "This username likely does not exist on the selected platform.",
                ],
                "recommended_action": "verify_handle",
            }
            snapshot_id = save_analysis_result(
                url=url,
                raw_metadata={"title": profile.title, "fetch_status": "not_found"},
                features=fv.as_dict(),
                tier1_score=tier1_score,
                threshold=settings.ESCALATION_THRESHOLD,
                escalated=False,
                forensic_verdict=verdict,
            )
            return {
                "profile_url": url,
                "platform": req.platform,
                "snapshot_id": snapshot_id,
                "tier1_score": round(float(tier1_score), 4),
                "escalated": False,
                "threat_type": verdict["threat_type"],
                "confidence": verdict["confidence"],
                "evidence_points": verdict["evidence_points"],
                "recommended_action": verdict["recommended_action"],
                "timestamp": now_iso,
            }

        # 4. Handle platform login-walls, generic boilerplate, and non-existent JS shells
        desc_lower = (profile.description or "").lower()
        title_lower = (profile.title or "").lower()

        generic_boilerplate = any(
            phrase in desc_lower or phrase in title_lower
            for phrase in [
                "create an account or log in",
                "log in to instagram",
                "login • instagram",
                "sign up for instagram",
                "page not found",
                "isn't available",
            ]
        )

        # 4. Handle platform login-walls, generic boilerplate, and unverified JS shells.
        #    On Instagram/Facebook/X/LinkedIn, server-side HTML rarely exposes real
        #    follower counts for public profiles — and non-existent pages often return
        #    HTTP 200 with generic metadata. Never label these "clean" without real data.
        desc_lower = (profile.description or "").lower()
        title_lower = (profile.title or "").lower()

        generic_boilerplate = any(
            phrase in desc_lower or phrase in title_lower
            for phrase in [
                "create an account or log in",
                "log in to instagram",
                "login • instagram",
                "sign up for instagram",
                "page not found",
                "isn't available",
            ]
        )

        is_social_platform = req.platform in ("instagram", "facebook", "x", "linkedin")
        missing_real_stats = is_social_platform and profile.followers is None

        is_unverified = (
            profile.fetch_status in ("blocked", "error")
            or generic_boilerplate
            or missing_real_stats
        )

        if is_unverified:
            verdict = {
                "threat_type": "unverified_blocked",
                "confidence": 0.45,
                "evidence_points": [
                    f"Platform '{req.platform}' did not expose verified profile stats (followers/bio) for '@{handle}'.",
                    "Account existence could not be confirmed via server-side fetch.",
                    "Score reflects handle-level signals only; verify manually or use the Chrome extension.",
                ],
                "recommended_action": "flag_for_review",
            }
            snapshot_id = save_analysis_result(
                url=url,
                raw_metadata={
                    "title": profile.title,
                    "description": profile.description,
                    "fetch_status": profile.fetch_status,
                    "generic_boilerplate": generic_boilerplate,
                    "missing_real_stats": missing_real_stats,
                },
                features=fv.as_dict(),
                tier1_score=tier1_score,
                threshold=settings.ESCALATION_THRESHOLD,
                escalated=True,
                forensic_verdict=verdict,
            )
            return {
                "profile_url": url,
                "platform": req.platform,
                "snapshot_id": snapshot_id,
                "tier1_score": round(float(tier1_score), 4),
                "escalated": True,
                "threat_type": verdict["threat_type"],
                "confidence": verdict["confidence"],
                "evidence_points": verdict["evidence_points"],
                "recommended_action": verdict["recommended_action"],
                "timestamp": now_iso,
            }
            
        # 5. 3-Tier risk banding: <50% clean, 50-65% moderate, >=65% high (Tier-2 escalated)
        escalated = tier1_score >= settings.ESCALATION_THRESHOLD  # 0.65
        forensic_verdict = None

        if escalated:
            # High risk (>= 65%): run Tier-2 LLM analysis
            try:
                verdict_obj = analyze_with_gemini(profile, fv, tier1_score)
                if verdict_obj:
                    forensic_verdict = verdict_obj.model_dump()
                else:
                    forensic_verdict = {
                        "threat_type": "high_risk",
                        "confidence": 0.0,
                        "evidence_points": ["Tier-2 response could not be validated."],
                        "recommended_action": "flag_for_review",
                    }
            except RuntimeError:
                forensic_verdict = {
                    "threat_type": "high_risk",
                    "confidence": 0.0,
                    "evidence_points": [
                        "Tier-2 skipped: No LLM API key configured (Gemini/Groq/OpenRouter)."
                    ],
                    "recommended_action": "flag_for_review",
                }
        elif tier1_score >= 0.50:
            # Moderate risk (50% - 64.9%)
            evidence = ["Profile risk score falls in the moderate range (50%–65%)."]
            if fv.scam_similarity > 0.15:
                evidence.append("Bio contains keywords commonly associated with promotional or crypto scams.")
            if fv.handle_entropy > 3.5:
                evidence.append("Username has high randomness/entropy typical of auto-generated accounts.")
            if fv.unicode_irregularity > 0.05:
                evidence.append("Handle or bio contains irregular/non-standard characters.")

            forensic_verdict = {
                "threat_type": "moderate_risk",
                "confidence": round(float(tier1_score), 2),
                "evidence_points": evidence,
                "recommended_action": "caution_verify",
            }
        else:
            # Clean (< 50%)
            forensic_verdict = {
                "threat_type": "clean",
                "confidence": round(float(1.0 - tier1_score), 2),
                "evidence_points": ["No major suspicious indicators detected."],
                "recommended_action": "no_action",
            }

        snapshot_id = save_analysis_result(
            url=url,
            raw_metadata={
                "title": profile.title,
                "description": profile.description,
                "og_tags": profile.og_tags,
                "fetch_status": profile.fetch_status,
            },
            features=fv.as_dict(),
            tier1_score=tier1_score,
            threshold=settings.ESCALATION_THRESHOLD,
            escalated=escalated,
            forensic_verdict=forensic_verdict,
        )

        return {
            "profile_url": url,
            "platform": req.platform,
            "snapshot_id": snapshot_id,
            "tier1_score": round(float(tier1_score), 4),
            "escalated": escalated,
            "threat_type": (forensic_verdict or {}).get(
                "threat_type", "clean" if not escalated else "unknown"
            ),
            "confidence": (forensic_verdict or {}).get("confidence"),
            "evidence_points": (forensic_verdict or {}).get("evidence_points", []),
            "recommended_action": (forensic_verdict or {}).get(
                "recommended_action", "no_action" if not escalated else "flag_for_review"
            ),
            "timestamp": now_iso,
        }

    except HTTPException:
        raise
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Analysis failed: {str(e)}")