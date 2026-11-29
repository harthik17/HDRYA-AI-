import json
import os
import secrets
from datetime import datetime, timedelta

from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import create_access_token, decode_token, get_jwt, jwt_required
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token as google_id_token

from extensions import db
from firebase_service import delete_firebase_user, verify_firebase_id_token
from models import (
    CareerPlan,
    ChatMessage,
    ChatSession,
    FocusSession,
    Goal,
    Note,
    PasswordResetCode,
    QuizAttempt,
    QuizQuestion,
    Resource,
    StudyTimetable,
    Subject,
    Task,
    TokenBlocklist,
    User,
    UserProfile,
    UserSession,
)
from services.file_service import delete_uploaded_file
from services.helpers import (
    current_user,
    fail,
    get_or_create_profile,
    user_payload,
    valid_email,
    valid_password,
)

auth_bp = Blueprint("auth", __name__)


def _issue_session_token(u: User) -> str:
    token = create_access_token(identity=str(u.id))
    decoded = decode_token(token)
    jti = decoded.get("jti", "")
    if jti:
        ua = (request.headers.get("User-Agent") or "Web Browser")[:250]
        ip = (request.remote_addr or "")[:60]
        db.session.add(UserSession(user_id=u.id, jti=jti, user_agent=ua, ip_address=ip))
        db.session.commit()
    return token


@auth_bp.get("/api/auth/config")
def auth_config():
    cid = current_app.config.get("GOOGLE_CLIENT_ID", "")
    fb_ok = bool(current_app.config.get("FIREBASE_CONFIGURED")) or bool(current_app.config.get("TESTING"))
    return jsonify(
        google_enabled=bool(cid),
        google_client_id=cid,
        firebase_enabled=fb_ok,
        firebase_project_id=current_app.config.get("FIREBASE_PROJECT_ID", ""),
    )


@auth_bp.post("/api/auth/register")
def register():
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    if len(name) < 2 or not valid_email(email) or not valid_password(password):
        return fail(
            "Provide a name, valid email, and password with 8+ characters including a letter and number."
        )
    if User.query.filter_by(email=email).first():
        return fail("An account with this email already exists.", 409)
    u = User(name=name, email=email, auth_provider="email")
    u.set_password(password)
    db.session.add(u)
    db.session.commit()
    get_or_create_profile(u.id)
    token = _issue_session_token(u)
    return jsonify(access_token=token, user=user_payload(u)), 201


@auth_bp.post("/api/auth/login")
def login():
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    u = User.query.filter_by(email=email).first()
    if not u:
        return fail("Email or password is incorrect.", 401)
    if not u.password_hash:
        return fail("This account uses Google Sign-In. Please sign in with Google.", 401)
    if not u.check_password(password):
        return fail("Email or password is incorrect.", 401)
    get_or_create_profile(u.id)
    token = _issue_session_token(u)
    return jsonify(access_token=token, user=user_payload(u))


@auth_bp.post("/api/auth/google")
def google_login():
    cid = current_app.config.get("GOOGLE_CLIENT_ID", "")
    if not cid:
        return fail("Google Sign-In is not configured. Set GOOGLE_CLIENT_ID in backend/.env.", 503)

    data = request.get_json(silent=True) or {}
    credential = (data.get("credential") or "").strip()
    if not credential:
        return fail("Google credential token is required.")

    try:
        info = google_id_token.verify_oauth2_token(
            credential, google_requests.Request(), cid
        )
    except Exception as exc:
        return fail(f"Invalid Google token: {exc}", 401)

    if not info.get("email_verified"):
        return fail("Google account email is not verified.", 401)

    google_sub = str(info.get("sub") or "").strip()
    email = str(info.get("email") or "").strip().lower()
    name = str(info.get("name") or email.split("@")[0]).strip()[:120]
    picture = str(info.get("picture") or "")[:500]
    if not google_sub or not valid_email(email):
        return fail("Google account did not return a valid email.", 401)

    u = User.query.filter_by(google_id=google_sub).first() or User.query.filter_by(email=email).first()
    if not u:
        u = User(
            name=name or "Student",
            email=email,
            google_id=google_sub,
            auth_provider="google",
            avatar_url=picture,
        )
        db.session.add(u)
        db.session.commit()
    else:
        if not u.google_id:
            u.google_id = google_sub
        if u.auth_provider == "email":
            u.auth_provider = "both"
        if picture and not u.avatar_url:
            u.avatar_url = picture
        db.session.commit()

    get_or_create_profile(u.id)
    token = _issue_session_token(u)
    return jsonify(access_token=token, user=user_payload(u))


@auth_bp.post("/api/auth/firebase")
def firebase_login():
    """Verify a Firebase ID token (Email/Password or Google Sign-In) and sync Firestore user."""
    data = request.get_json(silent=True) or {}
    id_token = (data.get("id_token") or data.get("credential") or "").strip()
    if not id_token:
        return fail("Firebase id_token is required.")

    try:
        claims = verify_firebase_id_token(id_token, config=current_app.config)
    except Exception as exc:
        return fail(f"Invalid Firebase token: {exc}", 401)

    uid = str(claims.get("uid") or claims.get("sub") or "").strip()
    email = str(claims.get("email") or "").strip().lower()
    if not uid or not valid_email(email):
        return fail("Firebase account did not return a valid email.", 401)

    fb_info = claims.get("firebase") or {}
    sign_in_provider = str(fb_info.get("sign_in_provider") or "").lower()
    is_google = "google" in sign_in_provider
    provider_label = "google" if is_google else "email"

    fallback_name = email.split("@")[0]
    req_name = str(data.get("name") or "").strip()
    name = (req_name or str(claims.get("name") or "").strip() or fallback_name)[:120]
    picture = str(claims.get("picture") or "")[:500]

    u = User.query.filter_by(firebase_uid=uid).first() or User.query.filter_by(email=email).first()
    if not u:
        u = User(
            id=uid,
            name=name or "Student",
            email=email,
            firebase_uid=uid,
            auth_provider=provider_label,
            avatar_url=picture,
        )
        db.session.add(u)
        db.session.commit()
    else:
        if not u.firebase_uid:
            u.firebase_uid = uid
        if req_name and len(req_name) >= 2:
            u.name = req_name[:120]
        if is_google and u.auth_provider == "email":
            u.auth_provider = "both"
        elif not is_google and u.auth_provider == "google":
            u.auth_provider = "both"
        if picture and not u.avatar_url:
            u.avatar_url = picture
        db.session.commit()

    get_or_create_profile(u.id)
    token = _issue_session_token(u)
    return jsonify(access_token=token, user=user_payload(u))


@auth_bp.post("/api/auth/logout")
@jwt_required()
def logout():
    jti = get_jwt().get("jti")
    if jti:
        if not TokenBlocklist.query.filter_by(jti=jti).first():
            db.session.add(TokenBlocklist(jti=jti))
        sess = UserSession.query.filter_by(jti=jti).first()
        if sess:
            sess.revoked = True
        db.session.commit()
    return jsonify(message="Logged out successfully.")


@auth_bp.get("/api/auth/me")
@jwt_required()
def me():
    u = current_user()
    if not u:
        return fail("User not found.", 401)
    jti = get_jwt().get("jti")
    if jti:
        sess = UserSession.query.filter_by(jti=jti, user_id=u.id).first()
        if sess:
            sess.last_active_at = datetime.utcnow()
            db.session.commit()
    return jsonify(user_payload(u))


@auth_bp.patch("/api/auth/me")
@jwt_required()
def update_me():
    u = current_user()
    if not u:
        return fail("User not found.", 401)
    d = request.get_json(silent=True) or {}
    if "name" in d:
        name = str(d.get("name") or "").strip()
        if len(name) < 2:
            return fail("Name must be at least 2 characters.")
        u.name = name[:120]
    if "email" in d:
        email = str(d.get("email") or "").strip().lower()
        if not valid_email(email):
            return fail("Enter a valid email address.")
        other = User.query.filter(User.email == email, User.id != u.id).first()
        if other:
            return fail("An account with this email already exists.", 409)
        u.email = email

    prof = get_or_create_profile(u.id)
    if "course" in d:
        prof.course = str(d.get("course") or "").strip()[:160]
    if "bio" in d:
        prof.bio = str(d.get("bio") or "").strip()
    if "notifications" in d and isinstance(d["notifications"], dict):
        prof.notifications = json.dumps(d["notifications"])
    if "theme" in d:
        t = str(d.get("theme") or "dark").strip().lower()
        if t in ("dark", "light"):
            prof.theme = t
    if "theme_accent" in d:
        acc = str(d.get("theme_accent") or "indigo").strip().lower()
        if acc in ("indigo", "teal", "emerald", "rose", "amber"):
            prof.theme_accent = acc

    int_bounds = {
        "daily_study_goal_mins": (15, 720),
        "focus_mins": (1, 180),
        "short_break_mins": (1, 60),
        "long_break_mins": (1, 90),
        "long_break_interval": (2, 10),
    }
    for field, (lo, hi) in int_bounds.items():
        if field in d:
            try:
                val = int(d[field])
            except (TypeError, ValueError):
                return fail(f"{field} must be an integer.")
            if val < lo or val > hi:
                return fail(f"{field} must be between {lo} and {hi}.")
            setattr(prof, field, val)

    db.session.commit()
    return jsonify(user_payload(u))


@auth_bp.post("/api/auth/forgot-password")
def forgot_password():
    d = request.get_json(silent=True) or {}
    email = (d.get("email") or "").strip().lower()
    if not valid_email(email):
        return fail("Enter a valid email address.")
    u = User.query.filter_by(email=email).first()
    if not u:
        return jsonify(
            message="If an account exists for that email, a 6-digit reset code has been generated."
        )
    PasswordResetCode.query.filter_by(user_id=u.id, used=False).update({"used": True})
    code = f"{secrets.randbelow(900000) + 100000}"
    rec = PasswordResetCode(
        user_id=u.id,
        email=email,
        code=code,
        expires_at=datetime.utcnow() + timedelta(minutes=15),
    )
    db.session.add(rec)
    db.session.commit()
    payload = {
        "message": "A 6-digit reset code has been generated (valid for 15 minutes)."
    }
    if current_app.config.get("TESTING") or os.getenv("FLASK_ENV", "development") == "development":
        payload["dev_reset_code"] = code
    return jsonify(payload)


@auth_bp.post("/api/auth/reset-password")
def reset_password():
    d = request.get_json(silent=True) or {}
    email = (d.get("email") or "").strip().lower()
    code = (d.get("code") or "").strip()
    new_pw = d.get("new_password") or ""
    if not valid_email(email) or not code:
        return fail("Email and 6-digit reset code are required.")
    if not valid_password(new_pw):
        return fail("New password must be 8+ characters and include a letter and number.")

    u = User.query.filter_by(email=email).first()
    if not u:
        return fail("Invalid or expired reset code.", 400)
    rec = (
        PasswordResetCode.query.filter_by(user_id=u.id, email=email, code=code, used=False)
        .order_by(PasswordResetCode.id.desc())
        .first()
    )
    if not rec or rec.expires_at < datetime.utcnow():
        return fail("Invalid or expired reset code.", 400)

    u.set_password(new_pw)
    if u.auth_provider == "google":
        u.auth_provider = "both"
    rec.used = True
    db.session.commit()
    return jsonify(message="Password has been reset. You can now log in.")


@auth_bp.post("/api/auth/change-password")
@jwt_required()
def change_password():
    u = current_user()
    if not u:
        return fail("User not found.", 401)
    d = request.get_json(silent=True) or {}
    current_pw = d.get("current_password") or ""
    new_pw = d.get("new_password") or ""
    if u.password_hash and not u.check_password(current_pw):
        return fail("Current password is incorrect.", 401)
    if not valid_password(new_pw):
        return fail("New password must be 8+ characters and include a letter and number.")
    u.set_password(new_pw)
    if u.auth_provider == "google":
        u.auth_provider = "both"
    db.session.commit()
    return jsonify(message="Password updated successfully.")


@auth_bp.get("/api/auth/sessions")
@jwt_required()
def list_sessions():
    u = current_user()
    if not u:
        return fail("User not found.", 401)
    current_jti = get_jwt().get("jti")
    rows = (
        UserSession.query.filter_by(user_id=u.id, revoked=False)
        .order_by(UserSession.last_active_at.desc())
        .all()
    )
    return jsonify(
        [
            {
                "id": s.id,
                "user_agent": s.user_agent or "Web Browser",
                "ip_address": s.ip_address or "Local",
                "is_current": s.jti == current_jti,
                "created_at": s.created_at.isoformat() if s.created_at else None,
                "last_active_at": s.last_active_at.isoformat() if s.last_active_at else None,
            }
            for s in rows
        ]
    )


@auth_bp.delete("/api/auth/sessions/<int:session_id>")
@jwt_required()
def revoke_session(session_id):
    u = current_user()
    if not u:
        return fail("User not found.", 401)
    s = UserSession.query.filter_by(id=session_id, user_id=u.id).first()
    if not s:
        return fail("Session not found.", 404)
    s.revoked = True
    if not TokenBlocklist.query.filter_by(jti=s.jti).first():
        db.session.add(TokenBlocklist(jti=s.jti))
    db.session.commit()
    return jsonify(message="Session revoked.")


@auth_bp.delete("/api/auth/account")
@jwt_required()
def delete_account():
    u = current_user()
    if not u:
        return fail("User not found.", 401)
    d = request.get_json(silent=True) or {}
    if u.password_hash:
        pw = d.get("password") or ""
        if not u.check_password(pw):
            return fail("Password confirmation is incorrect.", 401)
    elif (d.get("confirm") or "").strip().upper() != "DELETE":
        return fail("Type DELETE to confirm account deletion.")

    upload_folder = current_app.config["UPLOAD_FOLDER"]
    for res in Resource.query.filter_by(user_id=u.id).all():
        if res.stored_path:
            delete_uploaded_file(upload_folder, res.stored_path)

    for sess in UserSession.query.filter_by(user_id=u.id).all():
        if not TokenBlocklist.query.filter_by(jti=sess.jti).first():
            db.session.add(TokenBlocklist(jti=sess.jti))

    current_jti = get_jwt().get("jti")
    if current_jti and not TokenBlocklist.query.filter_by(jti=current_jti).first():
        db.session.add(TokenBlocklist(jti=current_jti))

    chat_ids = [c.id for c in ChatSession.query.filter_by(user_id=u.id).all()]
    if chat_ids:
        ChatMessage.query.filter(ChatMessage.session_id.in_(chat_ids)).delete(synchronize_session=False)
    ChatSession.query.filter_by(user_id=u.id).delete()
    FocusSession.query.filter_by(user_id=u.id).delete()
    Resource.query.filter_by(user_id=u.id).delete()
    Note.query.filter_by(user_id=u.id).delete()
    Task.query.filter_by(user_id=u.id).delete()
    StudyTimetable.query.filter_by(user_id=u.id).delete()
    Goal.query.filter_by(user_id=u.id).delete()
    QuizAttempt.query.filter_by(user_id=u.id).delete()
    QuizQuestion.query.filter_by(user_id=u.id).delete()
    CareerPlan.query.filter_by(user_id=u.id).delete()
    Subject.query.filter_by(user_id=u.id).delete()
    PasswordResetCode.query.filter_by(user_id=u.id).delete()
    UserSession.query.filter_by(user_id=u.id).delete()
    firebase_uid = u.firebase_uid
    UserProfile.query.filter_by(user_id=u.id).delete()
    db.session.delete(u)
    db.session.commit()
    if firebase_uid:
        delete_firebase_user(firebase_uid, config=current_app.config)
    return jsonify(message="Account and all personal data deleted.")
