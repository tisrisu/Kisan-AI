"""
KisanAI backend configuration, read from environment variables and backend/.env.
Paths do not depend on the directory uvicorn is started from.
"""

import os
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # App
    APP_NAME: str = "KisanAI"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    API_PREFIX: str = "/api/v1"

    # Database — SQLite for local dev (no Docker needed)
    DATABASE_URL: str = f"sqlite+aiosqlite:///{(BACKEND_DIR / 'kisanai.db').as_posix()}"

    # Redis, for the fine-tuning task queue (not used yet)
    REDIS_URL: str = "redis://localhost:6379/0"

    # Local file storage (replaces MinIO for local dev)
    UPLOAD_DIR: str = str(REPO_ROOT / "data" / "uploads")

    # ML
    MODEL_DIR: str = str(REPO_ROOT / "models")
    KNOWLEDGE_BASE_DIR: str = str(REPO_ROOT / "data" / "knowledge_base")
    MAX_IMAGE_SIZE: int = 10 * 1024 * 1024  # 10MB

    # Abuse limits for a hosted copy. A check runs the model, so it is the costly call.
    DIAGNOSES_PER_HOUR: int = 30  # per client address
    MAX_REQUEST_SIZE: int = 11 * 1024 * 1024  # photo plus form fields

    # Shared password for a demo copy. Empty means the app is open to anyone who can reach it.
    DEMO_PASSWORD: str = ""

    # Photos and check records older than this are deleted once a day. 0 turns the cleanup off.
    RETENTION_DAYS: int = 365

    # CORS
    CORS_ORIGINS: list = ["http://localhost:3000", "http://localhost:3001", "http://127.0.0.1:3000"]
    # Also allow pages opened from another device on the home or office network (10.x, 172.16-31.x, 192.168.x).
    CORS_ORIGIN_REGEX: str = r"http://(10\.\d+|172\.(1[6-9]|2\d|3[01])|192\.168)\.\d+\.\d+(:\d+)?"

    # Below this top-prediction confidence (percent) the answer is flagged as uncertain.
    # Picked from ml.evaluate on the held-out test split (within crop): at 70 the model
    # answers about 98% of photos at about 99% accuracy. Revisit once field photos exist.
    CONFIDENCE_THRESHOLD: float = 70.0

    # Fine-tuning
    MIN_SUBMISSIONS_FOR_FINETUNE: int = 50

    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", case_sensitive=True)


settings = Settings()

# Ensure upload directory exists
os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
