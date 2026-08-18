"""
config.py
---------
Central configuration for the Automated Hybrid Fake Profile Detection system.
Loads settings from environment variables (.env file) so secrets are never
hard-coded in source.
"""

import os
from dotenv import load_dotenv

load_dotenv()


class Settings:
    # --- Gemini / Tier-2 settings ---
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

    # --- Tier-1 escalation threshold ---
    # Profiles with P(Fake) >= this value are escalated to Tier-2.
    ESCALATION_THRESHOLD: float = float(os.getenv("ESCALATION_THRESHOLD", "0.65"))

    # --- Model paths ---
    TIER1_MODEL_PATH: str = os.getenv("TIER1_MODEL_PATH", "models/tier1_model.txt")
    EMBEDDING_MODEL_NAME: str = os.getenv("EMBEDDING_MODEL_NAME", "all-MiniLM-L6-v2")
    CLIP_MODEL_NAME: str = os.getenv("CLIP_MODEL_NAME", "openai/clip-vit-base-patch32")

    # --- Database ---
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///data/audit.db")

    # --- Ingestion ---
    REQUEST_TIMEOUT_SECONDS: int = int(os.getenv("REQUEST_TIMEOUT_SECONDS", "15"))
    USER_AGENT: str = os.getenv(
        "USER_AGENT",
        "FakeProfileAuditBot/1.0 (+authorized-audit; contact=admin@example.com)",
    )

    # --- Known scam-language reference phrases (used for semantic distance) ---
    SCAM_REFERENCE_PHRASES = [
        "send crypto to this wallet now",
        "click this link to claim your prize",
        "invest now for guaranteed returns",
        "verify your account immediately or it will be suspended",
        "dm me for a quick loan",
    ]


settings = Settings()
