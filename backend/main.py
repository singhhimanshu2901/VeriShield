"""
main.py
-------
Orchestrator for the Automated Hybrid Fake Profile Detection pipeline.

Flow:
  URL -> ingestion -> feature engineering -> Tier-1 ML score
      -> [if score >= threshold] Tier-2 Gemini reasoning
      -> validate -> persist -> print forensic dossier

Run:
    python main.py "https://example.com/some-public-profile"
"""

import argparse
import datetime as dt
import json
import sys

from config import settings
from database import save_analysis_result
from features import build_feature_vector
from ingestion import ingest_profile
from tier1_model import predict as tier1_predict
from tier2_gemini import analyze_with_gemini


def run_pipeline(url: str) -> dict:
    print(f"[1/6] Ingesting public profile artifacts from: {url}")
    profile = ingest_profile(url)

    print("[2/6] Building multimodal feature vector...")
    fv = build_feature_vector(profile)

    print("[3/6] Running Tier-1 local ML triage...")
    tier1_score = tier1_predict(fv)
    escalated = tier1_score >= settings.ESCALATION_THRESHOLD
    print(f"      P(Fake) = {tier1_score:.3f}  (threshold = {settings.ESCALATION_THRESHOLD})")
    print(f"      Escalate to Tier-2? {'YES' if escalated else 'no'}")

    forensic_verdict = None
    if escalated:
        print("[4/6] Escalating to Tier-2 Gemini forensic reasoning...")
        try:
            verdict = analyze_with_gemini(profile, fv, tier1_score)
            if verdict:
                forensic_verdict = verdict.model_dump()
            else:
                print("      Tier-2 response failed validation; flagging for manual review.")
                forensic_verdict = {
                    "threat_type": "other",
                    "confidence": 0.0,
                    "evidence_points": ["Tier-2 response could not be validated."],
                    "recommended_action": "flag_for_review",
                }
        except RuntimeError as e:
            print(f"      Tier-2 skipped: {e}")
    else:
        print("[4/6] Skipping Tier-2 (below escalation threshold).")

    print("[5/6] Persisting evidence to audit database...")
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

    print("[6/6] Building final forensic dossier...\n")
    dossier = {
        "profile_url": url,
        "snapshot_id": snapshot_id,
        "tier1_score": round(tier1_score, 4),
        "escalated": escalated,
        "threat_type": (forensic_verdict or {}).get("threat_type", "clean" if not escalated else "unknown"),
        "confidence": (forensic_verdict or {}).get("confidence"),
        "evidence_points": (forensic_verdict or {}).get("evidence_points", []),
        "recommended_action": (forensic_verdict or {}).get(
            "recommended_action", "no_action" if not escalated else "flag_for_review"
        ),
        "timestamp": dt.datetime.utcnow().isoformat() + "Z",
    }
    return dossier


def main():
    parser = argparse.ArgumentParser(
        description="Automated Hybrid Fake Profile Detection — run the full pipeline on one profile URL."
    )
    parser.add_argument("url", help="Public profile URL to analyze")
    args = parser.parse_args()

    dossier = run_pipeline(args.url)
    print(json.dumps(dossier, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python main.py <profile_url>")
        sys.exit(1)
    main()
