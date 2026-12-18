"""
api.py
------
FastAPI wrapper around the detection pipeline (ingestion -> features ->
tier1 -> tier2 -> persistence), exposing it as a REST API so the React
frontend and Chrome extension can call it.

Matches the frontend's contract exactly:
  POST /api/analyze
  Request body:  { "platform": "instagram", "search_type": "username" | "profile_link", "value": "..." }
  Response body: { platform, tier1_score, escalated, threat_type,
                    recommended_action, evidence_points, snapshot_id, timestamp }

Run:
    uvicorn api:app --reload --port 8000
"""

import datetime as dt
import traceback

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from config import settings
from database import save_analysis_result
from features import build_feature_vector
from ingestion import ingest_profile
from tier1_model import predict as tier1_predict
from tier2_gemini import analyze_with_gemini

app = FastAPI(title="VeriShield Hybrid Fake Profile Detection API", version="1.0.0")

# Allow the Vercel frontend, local Vite dev server, and Chrome extensions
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


class AnalyzeRequest(BaseModel):
    platform: str
    search_type: str  # "profile_link" | "username"
    value: str


PLATFORM_URL_TEMPLATES = {
    "instagram": "https://www.instagram.com/{username}/",
    "facebook": "https://www.facebook.com/{username}",
    "x": "https://x.com/{username}",
    "linkedin": "https://www.linkedin.com/in/{username}/",
}


def resolve_profile_url(platform: str, search_type: str, value: str) -> str:
    """Turns a (platform, search_type, value) triple into a concrete profile URL."""
    value = value.strip()
    if search_type == "profile_link":
        if not (value.startswith("http://") or value.startswith("https://")):
            raise HTTPException(status_code=400, detail="Profile link must be a valid URL.")
        return value

    if search_type == "username":
        username = value.lstrip("@")
        template = PLATFORM_URL_TEMPLATES.get(platform)
        if not template:
            raise HTTPException(status_code=400, detail=f"Unsupported platform: {platform}")
        return template.format(username=username)

    raise HTTPException(status_code=400, detail=f"Unsupported search_type: {search_type}")


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "verishield", "version": "1.0.0"}


@app.post("/api/analyze")
def analyze(req: AnalyzeRequest):
    try:
        url = resolve_profile_url(req.platform, req.search_type, req.value)

        # --- Pipeline (same steps as main.py) ---
        profile = ingest_profile(url)
        fv = build_feature_vector(profile)
        tier1_score = tier1_predict(fv)
        escalated = tier1_score >= settings.ESCALATION_THRESHOLD

        forensic_verdict = None
        if escalated:
            try:
                verdict = analyze_with_gemini(profile, fv, tier1_score)
                if verdict:
                    forensic_verdict = verdict.model_dump()
                else:
                    forensic_verdict = {
                        "threat_type": "other",
                        "confidence": 0.0,
                        "evidence_points": ["Tier-2 response could not be validated."],
                        "recommended_action": "flag_for_review",
                    }
            except RuntimeError:
                # No LLM API key configured — degrade gracefully instead of failing the request.
                forensic_verdict = {
                    "threat_type": "unknown",
                    "confidence": 0.0,
                    "evidence_points": [
                        "Tier-2 skipped: No LLM API key configured (Gemini/Groq/OpenRouter)."
                    ],
                    "recommended_action": "flag_for_review",
                }

        snapshot_id = save_analysis_result(
            url=url,
            raw_metadata={
                "title": profile.title,
                "description": profile.description,
                "og_tags": profile.og_tags,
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
            "timestamp": dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00", "Z"),
        }

    except HTTPException:
        raise
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Analysis failed: {str(e)}")