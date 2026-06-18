"""Application configuration settings."""

import os


class Settings:
    """Central configuration for the monolith application."""

    APP_NAME = "MonolithApp"
    VERSION = "2.4.1"
    DEBUG = os.environ.get("DEBUG", "false").lower() == "true"

    # Database
    DATABASE_URL = os.environ.get("DATABASE_URL", "postgresql://localhost:5432/monolith")
    DB_POOL_SIZE = int(os.environ.get("DB_POOL_SIZE", "10"))
    DB_MAX_OVERFLOW = int(os.environ.get("DB_MAX_OVERFLOW", "20"))

    # Auth
    JWT_SECRET = os.environ.get("JWT_SECRET", "change-me-in-production")
    JWT_ALGORITHM = "HS256"
    JWT_EXPIRY_MINUTES = int(os.environ.get("JWT_EXPIRY_MINUTES", "60"))
    SESSION_TIMEOUT_SECONDS = 3600

    # External Services
    PAYMENT_GATEWAY_URL = os.environ.get("PAYMENT_GATEWAY_URL", "https://api.stripe.com/v1")
    PAYMENT_API_KEY = os.environ.get("PAYMENT_API_KEY", "")
    EMAIL_SERVICE_URL = os.environ.get("EMAIL_SERVICE_URL", "https://api.sendgrid.com/v3")
    EMAIL_API_KEY = os.environ.get("EMAIL_API_KEY", "")

    # Rate Limiting
    RATE_LIMIT_REQUESTS = 100
    RATE_LIMIT_WINDOW_SECONDS = 60

    # Logging
    LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO")
    LOG_FORMAT = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"


settings = Settings()
