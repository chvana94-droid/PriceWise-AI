"""Application configuration classes for PriceWise AI.

Reads sensitive settings (such as SECRET_KEY and SMTP credentials) from environment
variables or a local .env file so secrets are never hardcoded in source code.
"""

import os
from pathlib import Path


# Resolve project root using pathlib so paths work cleanly on Windows and Linux.
BASE_DIR = Path(__file__).resolve().parent.parent
INSTANCE_DIR = BASE_DIR / "instance"


class Config:
    """Base configuration shared across all environments."""

    APP_NAME = "PriceWise AI"
    APP_TAGLINE = "Predict. Track. Save."
    OFFICIAL_PROJECT_TITLE = "Predictive Decision Support for E-Commerce Price Drops"

    # Security and session settings
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-change-in-env-pricewise-ai")
    WTF_CSRF_ENABLED = True
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"

    # Database configuration (SQLite stored in instance/pricewise.db by default)
    _default_db_path = (INSTANCE_DIR / "pricewise.db").as_posix()
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL", f"sqlite:///{_default_db_path}"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Email / SMTP settings (used starting in Stage 8)
    SMTP_HOST = os.environ.get("SMTP_HOST", "smtp.gmail.com")
    SMTP_PORT = int(os.environ.get("SMTP_PORT", "587"))
    SMTP_USERNAME = os.environ.get("SMTP_USERNAME", "")
    SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD", "")
    MAIL_FROM_NAME = os.environ.get("MAIL_FROM_NAME", "PriceWise AI")
    MAIL_BACKEND = os.environ.get("MAIL_BACKEND", "smtp")
    APP_BASE_URL = os.environ.get("APP_BASE_URL", "http://127.0.0.1:5000")

    # Background scheduler settings (Stage 8)
    SCHEDULER_ENABLED = os.environ.get("SCHEDULER_ENABLED", "true").lower() == "true"
    ALERT_CHECK_INTERVAL_MINUTES = int(os.environ.get("ALERT_CHECK_INTERVAL_MINUTES", "60"))


class DevelopmentConfig(Config):
    """Local development settings with debug mode enabled."""

    DEBUG = True


class TestingConfig(Config):
    """Isolated in-memory database settings for automated pytest runs."""

    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    WTF_CSRF_ENABLED = False
    SCHEDULER_ENABLED = False


class ProductionConfig(Config):
    """Production settings with debug disabled."""

    DEBUG = False


CONFIG_MAP = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}
