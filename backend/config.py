import os
from datetime import timedelta
from dotenv import load_dotenv

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))


def _normalize_database_url(raw_url: str) -> str:
    """Normalize PostgreSQL URLs to use psycopg3, escape extra '@' in password, and require SSL for Supabase."""
    url = (raw_url or "").strip()
    if url.startswith("postgres://"):
        url = "postgresql+psycopg://" + url[len("postgres://") :]
    elif url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://") :]

    if "://" in url:
        scheme, rest = url.split("://", 1)
        if "/" in rest:
            authority, tail = rest.split("/", 1)
            suffix = "/" + tail
        else:
            authority, suffix = rest, ""
        if authority.count("@") > 1:
            userinfo, hostport = authority.rsplit("@", 1)
            if ":" in userinfo:
                user, password = userinfo.split(":", 1)
                password = password.replace("@", "%40")
                userinfo = f"{user}:{password}"
            authority = f"{userinfo}@{hostport}"
            url = f"{scheme}://{authority}{suffix}"

    if url.startswith("postgresql+psycopg://") and "supabase.com" in url and "sslmode=" not in url:
        separator = "&" if "?" in url else "?"
        url = f"{url}{separator}sslmode=require"
    return url


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-change-me")
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "dev-jwt-change-me")
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=12)
    DATABASE_CONFIGURED = bool((os.getenv("DATABASE_URL") or "").strip())
    SQLALCHEMY_DATABASE_URI = _normalize_database_url(
        os.getenv("DATABASE_URL")
        or (
            "sqlite:////tmp/hrdaya_unconfigured.db"
            if os.getenv("VERCEL")
            else "mysql+pymysql://root:password@localhost:3306/ai_student_buddy?charset=utf8mb4"
        )
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = (
        {}
        if SQLALCHEMY_DATABASE_URI.startswith("sqlite")
        else {
            "pool_pre_ping": True,
            "pool_recycle": 300,
            "pool_size": 1 if os.getenv("VERCEL") else 3,
            "max_overflow": 2 if os.getenv("VERCEL") else 5,
            "pool_timeout": 10,
            **(
                {
                    "connect_args": {
                        "connect_timeout": 10,
                        "prepare_threshold": None,
                    }
                }
                if SQLALCHEMY_DATABASE_URI.startswith("postgresql")
                else {}
            ),
        }
    )
    GOOGLE_CLIENT_ID = (
        os.getenv("GOOGLE_CLIENT_ID")
        or "386706976805-prr9tcms4uiblv6ta6pj858i8ei7d2dd.apps.googleusercontent.com"
    ).strip()
    _default_upload_folder = (
        "/tmp/hrdaya_uploads"
        if os.getenv("VERCEL")
        else os.path.join(BASE_DIR, "uploads")
    )
    UPLOAD_FOLDER = os.getenv("UPLOAD_FOLDER", _default_upload_folder)
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16 MB
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite"
    AI_API_KEY = os.getenv("AI_API_KEY", "").strip()
    AI_API_BASE_URL = os.getenv("AI_API_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    AI_MODEL = os.getenv("AI_MODEL", "gpt-4o-mini").strip() or "gpt-4o-mini"
