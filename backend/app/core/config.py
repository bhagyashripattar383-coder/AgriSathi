"""
Centralized configuration loaded from environment variables (.env).
Never hardcode real API keys or production secrets in source files.
"""

from __future__ import annotations

import os
import secrets
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[2]
ENV_PATH = BASE_DIR / ".env"
ROOT_ENV_PATH = BASE_DIR.parent / ".env"

# Load backend/.env if present, otherwise fall back to project-root .env
if ENV_PATH.exists():
    load_dotenv(ENV_PATH)
elif ROOT_ENV_PATH.exists():
    load_dotenv(ROOT_ENV_PATH)


def _get_secret_key() -> str:
    env_key = os.getenv("SECRET_KEY", "").strip()
    if env_key and env_key != "change-this-to-a-long-random-secret-key-in-production":
        return env_key

    # For local college demo ease, generate and persist a random local secret
    # outside source control so tokens remain valid across reloads.
    key_file = BASE_DIR / ".local_secret_key"
    if key_file.exists():
        saved = key_file.read_text(encoding="utf-8").strip()
        if len(saved) >= 32:
            return saved

    generated = secrets.token_urlsafe(48)
    try:
        key_file.write_text(generated, encoding="utf-8")
    except OSError:
        pass
    return generated


class Settings:
    APP_NAME: str = "AgriSathi – Smart Agriculture Support System"
    APP_VERSION: str = "1.0.0"

    SECRET_KEY: str = _get_secret_key()
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "1440"))

    DATABASE_URL: str = os.getenv("DATABASE_URL", f"sqlite:///{(BASE_DIR / 'agrisathi.db').as_posix()}")

    ALLOWED_ORIGINS: list[str] = [
        origin.strip()
        for origin in os.getenv(
            "ALLOWED_ORIGINS",
            "http://127.0.0.1:5500,http://localhost:5500,http://127.0.0.1:3000,http://localhost:3000",
        ).split(",")
        if origin.strip()
    ]

    WEATHER_PROVIDER: str = os.getenv("WEATHER_PROVIDER", "open-meteo").strip().lower()
    OPENWEATHER_API_KEY: str = os.getenv("OPENWEATHER_API_KEY", "").strip()

    AI_PROVIDER: str = os.getenv("AI_PROVIDER", "gemini").strip().lower()
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "").strip()
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-2.0-flash").strip()
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "").strip()
    OPENAI_MODEL: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip()

    MAX_UPLOAD_MB: int = int(os.getenv("MAX_UPLOAD_MB", "5"))

    ML_DIR: Path = BASE_DIR / "ml"
    ML_DATA_PATH: Path = ML_DIR / "data" / "crop_recommendation.csv"
    ML_MODEL_PATH: Path = ML_DIR / "artifacts" / "crop_recommender.joblib"
    ML_METRICS_PATH: Path = ML_DIR / "artifacts" / "crop_model_metrics.json"
    DISEASE_MODEL_PATH: Path = ML_DIR / "artifacts" / "disease_classifier.joblib"
    DISEASE_METRICS_PATH: Path = ML_DIR / "artifacts" / "disease_model_metrics.json"

    def active_ai_provider(self) -> str | None:
        """Return whichever real AI provider has an API key configured."""
        if self.AI_PROVIDER == "openai" and self.OPENAI_API_KEY:
            return "openai"
        if self.AI_PROVIDER == "gemini" and self.GEMINI_API_KEY:
            return "gemini"
        if self.GEMINI_API_KEY:
            return "gemini"
        if self.OPENAI_API_KEY:
            return "openai"
        return None


settings = Settings()
