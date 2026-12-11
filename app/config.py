"""Application configuration loaded from environment variables."""
import os
import secrets
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _bool(name, default=False):
    val = os.environ.get(name)
    if val is None:
        return default
    return val.strip().lower() in {"1", "true", "yes", "on"}


class Config:
    ENV = os.environ.get("RESTOLUX_ENV", "development")
    # A random key is generated when none is set; tokens then reset on restart.
    SECRET_KEY = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
    DATABASE_PATH = os.environ.get("DATABASE_PATH", str(BASE_DIR / "instance" / "restolux.db"))
    JWT_EXPIRES_MINUTES = int(os.environ.get("JWT_EXPIRES_MINUTES", "480"))
    MAX_CONTENT_LENGTH = 9 * 1024 * 1024  # allows photo uploads up to 8 MB
    PHOTO_PREWARM = os.environ.get("PHOTO_PREWARM", "true").lower() == "true"
    SEED_DEMO_DATA = _bool("SEED_DEMO_DATA", True)
    # Set DEMO_ACCOUNTS=false for real use: sample logins are switched off and hidden.
    DEMO_ACCOUNTS = _bool("DEMO_ACCOUNTS", True)
    ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "admin@restolux.pk")
    ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "Admin@123")
    LOGIN_MAX_ATTEMPTS = int(os.environ.get("LOGIN_MAX_ATTEMPTS", "5"))
    LOGIN_WINDOW_SECONDS = int(os.environ.get("LOGIN_WINDOW_SECONDS", "900"))
    TIMEZONE = os.environ.get("TIMEZONE", "Asia/Karachi")
    FRONTEND_DIR = str(BASE_DIR / "frontend")
    TESTING = False


class TestConfig(Config):
    TESTING = True
    PHOTO_PREWARM = False
    SECRET_KEY = "test-secret-key-for-pytest-only-0000000000"
    SEED_DEMO_DATA = True
    LOGIN_MAX_ATTEMPTS = 3
