import base64
import json
import os

import firebase_admin
from firebase_admin import auth as fb_auth
from firebase_admin import credentials, firestore, storage

_BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))


def _parse_service_account_json(raw_json: str) -> dict:
    """Parse a Firebase service-account JSON string, tolerating trailing junk, quotes, or base64."""
    s = raw_json.strip()
    if len(s) >= 2 and ((s[0] == '"' and s[-1] == '"') or (s[0] == "'" and s[-1] == "'")):
        s = s[1:-1].strip()
    if "{" not in s:
        s = base64.b64decode(s).decode("utf-8").strip()
    idx = s.find("{")
    if idx == -1:
        raise ValueError("FIREBASE_SERVICE_ACCOUNT_JSON does not contain a JSON object.")
    info, _ = json.JSONDecoder(strict=False).raw_decode(s[idx:])
    if isinstance(info, dict) and isinstance(info.get("private_key"), str):
        info["private_key"] = info["private_key"].replace("\\n", "\n")
    return info


def _load_credential_source(config=None):
    """Resolve Firebase Admin credentials from env vars or a local JSON file."""
    cfg = config or {}

    raw_json = (
        cfg.get("FIREBASE_SERVICE_ACCOUNT_JSON")
        or os.getenv("FIREBASE_SERVICE_ACCOUNT_JSON")
        or ""
    ).strip()
    if raw_json:
        return credentials.Certificate(_parse_service_account_json(raw_json)), None

    project_id = (cfg.get("FIREBASE_PROJECT_ID") or os.getenv("FIREBASE_PROJECT_ID") or "").strip()
    client_email = (cfg.get("FIREBASE_CLIENT_EMAIL") or os.getenv("FIREBASE_CLIENT_EMAIL") or "").strip()
    private_key = (cfg.get("FIREBASE_PRIVATE_KEY") or os.getenv("FIREBASE_PRIVATE_KEY") or "").strip()
    if project_id and client_email and private_key:
        info = {
            "type": "service_account",
            "project_id": project_id,
            "client_email": client_email,
            "private_key": private_key.replace("\\n", "\n"),
            "token_uri": "https://oauth2.googleapis.com/token",
        }
        return credentials.Certificate(info), None

    cred_path = (
        cfg.get("FIREBASE_CREDENTIALS_PATH")
        or os.getenv("FIREBASE_CREDENTIALS_PATH")
        or os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
        or ""
    ).strip()
    if cred_path:
        if not os.path.isabs(cred_path):
            cred_path = os.path.join(_BACKEND_DIR, cred_path)
        if os.path.isfile(cred_path):
            return credentials.Certificate(cred_path), None
        return None, f"Firebase credentials file not found: {cred_path}"

    default_local = os.path.join(_BACKEND_DIR, "firebase-service-account.json")
    if os.path.isfile(default_local):
        return credentials.Certificate(default_local), None

    return None, (
        "Firebase Admin credentials are not configured. Set FIREBASE_SERVICE_ACCOUNT_JSON "
        "in Vercel Environment Variables or FIREBASE_CREDENTIALS_PATH in backend/.env."
    )


def init_firebase(config=None):
    """Initialize the default Firebase Admin app if not already initialized."""
    if firebase_admin._apps:
        return firebase_admin.get_app(), None

    cred, err = _load_credential_source(config=config)
    if err or not cred:
        return None, err

    cfg = config or {}
    bucket_name = (
        cfg.get("FIREBASE_STORAGE_BUCKET")
        or os.getenv("FIREBASE_STORAGE_BUCKET")
        or ""
    ).strip()
    options = {"storageBucket": bucket_name} if bucket_name else {}
    app = firebase_admin.initialize_app(cred, options=options or None)
    return app, None


def get_firestore_client(config=None):
    """Return an initialized Firestore client, raising RuntimeError if unconfigured."""
    app, err = init_firebase(config=config)
    if err or not app:
        raise RuntimeError(err or "Firebase Admin is not configured.")
    return firestore.client(app=app)


def get_storage_bucket(config=None):
    """Return the configured Firebase Storage bucket, or None if unavailable."""
    cfg = config or {}
    bucket_name = (
        cfg.get("FIREBASE_STORAGE_BUCKET")
        or os.getenv("FIREBASE_STORAGE_BUCKET")
        or ""
    ).strip()
    if not bucket_name:
        return None
    app, err = init_firebase(config=config)
    if err or not app:
        return None
    return storage.bucket(name=bucket_name, app=app)


def verify_firebase_id_token(id_token: str, config=None):
    """Verify a Firebase Authentication ID token and return decoded claims."""
    app, err = init_firebase(config=config)
    if err or not app:
        raise RuntimeError(err or "Firebase Admin is not configured.")
    return fb_auth.verify_id_token(id_token, app=app)


def delete_firebase_user(uid: str, config=None):
    """Best-effort deletion of a Firebase Auth user by UID."""
    if not uid:
        return
    try:
        app, err = init_firebase(config=config)
        if not err and app:
            fb_auth.delete_user(uid, app=app)
    except Exception:
        pass
