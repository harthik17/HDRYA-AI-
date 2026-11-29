import os
from datetime import timedelta

from dotenv import load_dotenv

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))


def _has_firebase_credentials() -> bool:
    if (os.getenv("FIREBASE_SERVICE_ACCOUNT_JSON") or "").strip():
        return True
    if (
        (os.getenv("FIREBASE_PROJECT_ID") or "").strip()
        and (os.getenv("FIREBASE_CLIENT_EMAIL") or "").strip()
        and (os.getenv("FIREBASE_PRIVATE_KEY") or "").strip()
    ):
        return True
    cred_path = (
        os.getenv("FIREBASE_CREDENTIALS_PATH")
        or os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
        or ""
    ).strip()
    if cred_path:
        abs_path = cred_path if os.path.isabs(cred_path) else os.path.join(BASE_DIR, cred_path)
        if os.path.isfile(abs_path):
            return True
    return os.path.isfile(os.path.join(BASE_DIR, "firebase-service-account.json"))


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-change-me")
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "dev-jwt-change-me")
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=12)

    FIREBASE_PROJECT_ID = os.getenv("FIREBASE_PROJECT_ID", "hdrya-b4895").strip()
    FIREBASE_STORAGE_BUCKET = os.getenv(
        "FIREBASE_STORAGE_BUCKET", "hdrya-b4895.firebasestorage.app"
    ).strip()
    FIREBASE_CREDENTIALS_PATH = os.getenv("FIREBASE_CREDENTIALS_PATH", "").strip()
    FIREBASE_SERVICE_ACCOUNT_JSON = os.getenv("FIREBASE_SERVICE_ACCOUNT_JSON", "").strip()
    FIREBASE_CLIENT_EMAIL = os.getenv("FIREBASE_CLIENT_EMAIL", "").strip()
    FIREBASE_PRIVATE_KEY = os.getenv("FIREBASE_PRIVATE_KEY", "").strip()
    FIREBASE_CONFIGURED = _has_firebase_credentials()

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
