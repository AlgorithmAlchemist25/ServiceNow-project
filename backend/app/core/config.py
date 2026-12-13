"""Backend configuration loader (reads backend/.env without exposing secrets)."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BACKEND_DIR / ".env")

JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256").strip() or "HS256"


def positive_integer_setting(value: str | None, name: str, default: int) -> int:
    raw = str(default) if value is None or not value.strip() else value.strip()
    try:
        parsed = int(raw)
    except (TypeError, ValueError):
        raise RuntimeError(f"{name} must be a positive integer.") from None
    if parsed < 1:
        raise RuntimeError(f"{name} must be a positive integer.")
    return parsed


ACCESS_TOKEN_EXPIRE_MINUTES = positive_integer_setting(
    os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES"), "ACCESS_TOKEN_EXPIRE_MINUTES", 60
)
MIN_JWT_SECRET_LENGTH = 32


def get_jwt_secret_key() -> str:
    """Return the configured JWT signing secret or fail clearly if missing/too short."""
    secret = os.getenv("JWT_SECRET_KEY", "").strip()
    if not secret:
        raise RuntimeError(
            "JWT_SECRET_KEY is missing from backend/.env or environment variables."
        )
    if len(secret) < MIN_JWT_SECRET_LENGTH:
        raise RuntimeError(
            f"JWT_SECRET_KEY must be at least {MIN_JWT_SECRET_LENGTH} characters long."
        )
    return secret
