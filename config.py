"""Application configuration classes for AeroNexus."""

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def _as_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _normalize_database_url(url: str | None, fallback_sqlite: Path) -> str:
    if not url:
        return f"sqlite:///{fallback_sqlite.as_posix()}"
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql+psycopg2://", 1)
    return url


SUPPORTED_AIRPORTS = {
    "HYD": {
        "code": "HYD",
        "icao": "VOHS",
        "name": "Rajiv Gandhi International Airport",
        "city": "Hyderabad",
        "state": "Telangana",
        "country": "India",
        "lat": 17.2403,
        "lon": 78.4294,
        "runways": 2,
        "terminals": ["T1"],
        "timezone": "Asia/Kolkata",
    },
    "BOM": {
        "code": "BOM",
        "icao": "VABB",
        "name": "Chhatrapati Shivaji Maharaj International Airport",
        "city": "Mumbai",
        "state": "Maharashtra",
        "country": "India",
        "lat": 19.0896,
        "lon": 72.8656,
        "runways": 2,
        "terminals": ["T1", "T2"],
        "timezone": "Asia/Kolkata",
    },
    "VTZ": {
        "code": "VTZ",
        "icao": "VOVZ",
        "name": "Visakhapatnam International Airport",
        "city": "Visakhapatnam",
        "state": "Andhra Pradesh",
        "country": "India",
        "lat": 17.7212,
        "lon": 83.2245,
        "runways": 1,
        "terminals": ["T1"],
        "timezone": "Asia/Kolkata",
    },
}


class BaseConfig:
    """Shared base configuration."""

    APP_NAME = "AeroNexus"
    APP_TAGLINE = "AI-Powered Airport Disruption Management & Recovery Platform"
    APP_VERSION = "1.0.0"

    SECRET_KEY = os.getenv("SECRET_KEY", "aeronexus-dev-secret-change-in-prod")
    FLASK_ENV = os.getenv("FLASK_ENV", "development")
    PORT = int(os.getenv("PORT", "5000"))

    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}

    SUPPORTED_AIRPORTS = SUPPORTED_AIRPORTS

    # Groq LLM Configuration
    GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
    GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
    GROQ_TIMEOUT_SECONDS = int(os.getenv("GROQ_TIMEOUT_SECONDS", "25"))

    # External API Credentials
    AVIATIONSTACK_API_KEY = os.getenv("AVIATIONSTACK_API_KEY", "").strip()
    OPENWEATHER_API_KEY = os.getenv("OPENWEATHER_API_KEY", "").strip()
    OPENSKY_USERNAME = os.getenv("OPENSKY_USERNAME", "").strip()
    OPENSKY_PASSWORD = os.getenv("OPENSKY_PASSWORD", "").strip()

    # WhatsApp Cloud API
    WHATSAPP_ACCESS_TOKEN = os.getenv("WHATSAPP_ACCESS_TOKEN", "").strip()
    WHATSAPP_PHONE_NUMBER_ID = os.getenv("WHATSAPP_PHONE_NUMBER_ID", "").strip()
    WHATSAPP_API_VERSION = os.getenv("WHATSAPP_API_VERSION", "v20.0")
    WHATSAPP_TEMPLATE_NAME = os.getenv(
        "WHATSAPP_TEMPLATE_NAME", "flight_disruption_update"
    )

    SIMULATION_MODE = _as_bool(os.getenv("SIMULATION_MODE"), default=True)
    AUTO_SEED_DB = _as_bool(os.getenv("AUTO_SEED_DB"), default=True)

    # Aviation Regulatory Safety Defaults (DGCA / FDTL Inspired)
    MAX_CREW_DUTY_HOURS = 10.0
    MIN_CREW_REST_HOURS = 12.0
    MIN_TURNAROUND_MINUTES = 45
    MAX_DISRUPTION_AUTO_APPROVE = False  # Always require human sign-off

    BASE_DIR = BASE_DIR
    GENERATED_REPORTS_DIR = BASE_DIR / "database" / "reports"
    GENERATED_QR_DIR = BASE_DIR / "static" / "images" / "qr"


class DevelopmentConfig(BaseConfig):
    """Local development config using SQLite."""

    DEBUG = True
    TESTING = False
    SQLALCHEMY_DATABASE_URI = _normalize_database_url(
        os.getenv("DATABASE_URL"),
        BASE_DIR / "database" / "aeronexus_dev.db",
    )


class TestingConfig(BaseConfig):
    """Automated test suite configuration."""

    DEBUG = False
    TESTING = True
    SIMULATION_MODE = True
    AUTO_SEED_DB = False
    GROQ_API_KEY = ""
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    WTF_CSRF_ENABLED = False


class ProductionConfig(BaseConfig):
    """Production configuration using PostgreSQL or configured DATABASE_URL."""

    DEBUG = False
    TESTING = False
    SQLALCHEMY_DATABASE_URI = _normalize_database_url(
        os.getenv("DATABASE_URL"),
        BASE_DIR / "database" / "aeronexus_prod.db",
    )


CONFIG_MAP = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}


def get_config(config_name: str | None = None) -> type[BaseConfig]:
    """Return the requested configuration class."""
    key = (config_name or os.getenv("FLASK_ENV") or "development").lower()
    return CONFIG_MAP.get(key, DevelopmentConfig)
