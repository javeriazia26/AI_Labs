import os

from dotenv import load_dotenv

load_dotenv()

APP_TIMEZONE = "Asia/Karachi"

RISK_MODE = os.getenv("RISK_MODE", "shadow")   # "off", "shadow" or "enforce"

def _require(name: str) -> str:
    """Read a required setting, with a clear error if it is missing or empty."""
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(
            f"Missing setting {name}. Add it to your .env file (see .env.example)."
        )
    return value


class Config:
    # --- required ---
    SECRET_KEY = _require("SECRET_KEY")
    SQLALCHEMY_DATABASE_URI = _require("DATABASE_URL")

    # --- database behavior ---
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    # checks a connection is still alive before using it (avoids errors after idle time)
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}

    # --- encryption: Fernet key used by encryption_service / authenticator_service ---
    ENCRYPTION_KEY = _require("ENCRYPTION_KEY")
    
    # --- hashing: HMAC key used by otp_service ---
    HASH_KEY = _require("HASH_KEY")

    # --- email (SMTP) used by email_service; set these before sending any email ---
    MAIL_SERVER = os.environ.get("MAIL_SERVER")
    MAIL_PORT = int(os.environ.get("MAIL_PORT", "587"))
    MAIL_USERNAME = os.environ.get("MAIL_USERNAME")
    MAIL_PASSWORD = os.environ.get("MAIL_PASSWORD")

    # --- sessions and cookies ---
    # Set APP_ENV=production in .env when you deploy with HTTPS.
    APP_ENV = os.environ.get("APP_ENV", "development")
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = APP_ENV == "production"

    # --- Google login (optional until you set it up) ---
    GOOGLE_CLIENT_ID = os.environ.get("GOOGLE_CLIENT_ID")
    GOOGLE_CLIENT_SECRET = os.environ.get("GOOGLE_CLIENT_SECRET")

    # --- Supabase client keys (not used while Supabase is only the database) ---
    SUPABASE_URL = os.environ.get("SUPABASE_URL")
    SUPABASE_PUBLISHABLE_KEY = os.environ.get("SUPABASE_PUBLISHABLE_KEY")