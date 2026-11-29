import json
import re
from datetime import date, datetime, timedelta

from flask import Response, jsonify
from flask_jwt_extended import get_jwt_identity

from extensions import db
from models import FocusSession, Subject, User, UserProfile


def valid_password(password: str) -> bool:
    return (
        isinstance(password, str)
        and len(password) >= 8
        and any(c.isalpha() for c in password)
        and any(c.isdigit() for c in password)
    )


def valid_email(email: str) -> bool:
    return bool(re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email))


def parse_json_block(text: str):
    cleaned = str(text or "").strip()
    fence = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned)
    if fence:
        cleaned = fence.group(1).strip()
    return json.loads(cleaned)


def safe_json_loads(raw, default):
    try:
        val = json.loads(raw) if raw else default
        return val if isinstance(val, type(default)) else default
    except (ValueError, TypeError):
        return default


def current_user():
    ident = get_jwt_identity()
    if ident is None:
        return None
    u = db.session.get(User, ident)
    if u is None and isinstance(ident, str):
        u = User.query.filter_by(firebase_uid=ident).first()
    return u


def fail(message, status=400):
    return jsonify(error=message), status


def owned(model, item_id):
    u = current_user()
    if not u:
        return None
    return model.query.filter_by(id=item_id, user_id=u.id).first()


def get_or_create_profile(user_id):
    prof = UserProfile.query.filter_by(user_id=user_id).first()
    if not prof:
        prof = UserProfile(
            user_id=user_id,
            course="",
            bio="",
            notifications=json.dumps(
                {
                    "Study Reminders": True,
                    "Deadline Alerts": True,
                    "Focus Session End": True,
                    "Weekly Progress Summary": False,
                }
            ),
            theme="light",
            theme_accent="indigo",
            daily_study_goal_mins=120,
            focus_mins=25,
            short_break_mins=5,
            long_break_mins=15,
            long_break_interval=4,
        )
        db.session.add(prof)
        db.session.commit()
    return prof


def user_payload(u):
    prof = UserProfile.query.filter_by(user_id=u.id).first()
    notif = safe_json_loads(prof.notifications if prof else "{}", {})
    return {
        "id": u.id,
        "name": u.name,
        "email": u.email,
        "auth_provider": u.auth_provider or "email",
        "has_password": bool(u.password_hash),
        "avatar_url": u.avatar_url or "",
        "course": prof.course if prof else "",
        "bio": prof.bio if prof else "",
        "notifications": notif,
        "theme": (prof.theme if prof and prof.theme else "light"),
        "theme_accent": (prof.theme_accent if prof and prof.theme_accent else "indigo"),
        "daily_study_goal_mins": (prof.daily_study_goal_mins if prof and prof.daily_study_goal_mins else 120),
        "focus_mins": (prof.focus_mins if prof and prof.focus_mins else 25),
        "short_break_mins": (prof.short_break_mins if prof and prof.short_break_mins else 5),
        "long_break_mins": (prof.long_break_mins if prof and prof.long_break_mins else 15),
        "long_break_interval": (prof.long_break_interval if prof and prof.long_break_interval else 4),
    }


def weekly_focus_breakdown(user_id):
    today = date.today()
    monday = today - timedelta(days=today.weekday())
    day_names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    buckets = {monday + timedelta(days=i): 0 for i in range(7)}
    start_dt = datetime.combine(monday, datetime.min.time())
    rows = FocusSession.query.filter(
        FocusSession.user_id == user_id,
        FocusSession.created_at >= start_dt,
    ).all()
    for r in rows:
        if (r.session_type or "focus") != "focus":
            continue
        d = r.created_at.date()
        if d in buckets:
            buckets[d] += int(r.minutes or 0)
    return [
        {
            "day": day_names[i],
            "date": (monday + timedelta(days=i)).isoformat(),
            "minutes": buckets[monday + timedelta(days=i)],
        }
        for i in range(7)
    ]


def subject_map_for(user_id):
    return {s.id: s.name for s in Subject.query.filter_by(user_id=user_id).all()}


def pdf_response(pdf_bytes: bytes, filename: str):
    safe_name = re.sub(r"[^A-Za-z0-9._-]+", "_", filename).strip("_") or "study_buddy.pdf"
    if not safe_name.lower().endswith(".pdf"):
        safe_name += ".pdf"
    return Response(
        pdf_bytes,
        mimetype="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{safe_name}"',
            "Cache-Control": "no-store",
        },
    )
