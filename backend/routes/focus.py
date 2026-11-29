from datetime import date, datetime, timedelta

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required

from ai_service import ask_ai
from extensions import db
from models import FocusSession, Goal, Subject, Task
from services.helpers import (
    current_user,
    fail,
    get_or_create_profile,
    owned,
    pdf_response,
    subject_map_for,
    weekly_focus_breakdown,
)
from services.pdf_service import build_focus_pdf

focus_bp = Blueprint("focus", __name__)

VALID_SESSION_TYPES = {"focus", "short_break", "long_break"}


@focus_bp.get("/api/focus/sessions")
@jwt_required()
def list_focus_sessions():
    u = current_user()
    if not u:
        return fail("User not found.", 401)
    prof = get_or_create_profile(u.id)
    rows = (
        FocusSession.query.filter_by(user_id=u.id)
        .order_by(FocusSession.id.desc())
        .all()
    )
    subj_map = subject_map_for(u.id)
    task_map = {t.id: t.title for t in Task.query.filter_by(user_id=u.id).all()}

    today_str = datetime.utcnow().date().isoformat()
    focus_rows = [r for r in rows if (r.session_type or "focus") == "focus"]
    total_minutes = sum(int(r.minutes or 0) for r in focus_rows)
    today_minutes = sum(
        int(r.minutes or 0)
        for r in focus_rows
        if r.created_at and r.created_at.date().isoformat() == today_str
    )
    return jsonify(
        sessions=[
            {
                "id": r.id,
                "session_type": r.session_type or "focus",
                "minutes": r.minutes,
                "completed": r.completed,
                "subject_id": r.subject_id,
                "subject_name": subj_map.get(r.subject_id, ""),
                "task_id": r.task_id,
                "task_title": task_map.get(r.task_id, ""),
                "note": r.note or "",
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rows
        ],
        total_minutes=total_minutes,
        today_minutes=today_minutes,
        completed_focus_count=len(focus_rows),
        daily_goal_mins=prof.daily_study_goal_mins or 120,
        weekly_focus=weekly_focus_breakdown(u.id),
    )


@focus_bp.post("/api/focus/sessions")
@jwt_required()
def create_focus_session():
    u = current_user()
    if not u:
        return fail("User not found.", 401)
    d = request.get_json(silent=True) or {}
    minutes = d.get("minutes")
    if (
        isinstance(minutes, bool)
        or not isinstance(minutes, int)
        or minutes < 1
        or minutes > 1440
    ):
        return fail("minutes must be between 1 and 1440.")
    stype = str(d.get("session_type") or "focus").strip().lower()
    if stype not in VALID_SESSION_TYPES:
        return fail("session_type must be focus, short_break, or long_break.")

    subject_id = d.get("subject_id")
    if subject_id in ("", None):
        subject_id = None
    else:
        subject_id = int(subject_id)
        if not owned(Subject, subject_id):
            return fail("Subject not found.", 404)

    task_id = d.get("task_id")
    if task_id in ("", None):
        task_id = None
    else:
        task_id = int(task_id)
        if not owned(Task, task_id):
            return fail("Task not found.", 404)

    x = FocusSession(
        user_id=u.id,
        session_type=stype,
        minutes=minutes,
        completed=bool(d.get("completed", True)),
        subject_id=subject_id,
        task_id=task_id,
        note=str(d.get("note") or "").strip()[:240],
    )
    db.session.add(x)
    db.session.commit()
    return (
        jsonify(
            id=x.id,
            session_type=x.session_type,
            minutes=x.minutes,
            completed=x.completed,
        ),
        201,
    )


@focus_bp.post("/api/focus/suggestions")
@jwt_required()
def focus_suggestions():
    u = current_user()
    if not u:
        return fail("User not found.", 401)
    prof = get_or_create_profile(u.id)
    rows = FocusSession.query.filter_by(user_id=u.id, session_type="focus").order_by(FocusSession.id.desc()).limit(10).all()
    today_str = datetime.utcnow().date().isoformat()
    today_mins = sum(
        int(r.minutes or 0)
        for r in rows
        if r.created_at and r.created_at.date().isoformat() == today_str
    )
    total_recent = sum(int(r.minutes or 0) for r in rows)
    weekly = weekly_focus_breakdown(u.id)
    trend = ", ".join(f"{d['day']}: {d['minutes']}m" for d in weekly)
    prompt = (
        f"Student focus summary: today {today_mins} mins out of {prof.daily_study_goal_mins or 120} min goal, "
        f"{len(rows)} recent sessions ({total_recent} mins total). 7-day trend: {trend}.\n"
        "Give 3 brief, personalized study performance and Pomodoro pacing tips."
    )
    text, err = ask_ai([{"role": "user", "content": prompt}])
    if err:
        return fail(err, 503)
    return jsonify(suggestions=text)


@focus_bp.get("/api/focus/report/pdf")
@jwt_required()
def download_focus_pdf():
    u = current_user()
    if not u:
        return fail("User not found.", 401)
    prof = get_or_create_profile(u.id)
    rng = (request.args.get("range") or "all").strip().lower()
    if rng not in ("week", "month", "all"):
        rng = "all"

    q = FocusSession.query.filter_by(user_id=u.id)
    if rng == "week":
        q = q.filter(FocusSession.created_at >= datetime.utcnow() - timedelta(days=7))
    elif rng == "month":
        q = q.filter(FocusSession.created_at >= datetime.utcnow() - timedelta(days=30))
    sessions = q.order_by(FocusSession.id.desc()).all()

    subj_map = subject_map_for(u.id)
    task_map = {t.id: t.title for t in Task.query.filter_by(user_id=u.id).all()}
    pdf_bytes = build_focus_pdf(
        u, prof, sessions, weekly_focus_breakdown(u.id), rng, subj_map, task_map
    )
    return pdf_response(pdf_bytes, f"focus_report_{rng}.pdf")


# ---------- Goals (kept for API compatibility) ----------
def _serialize_goal(g):
    return {"id": g.id, "title": g.title, "target": g.target, "progress": g.progress}


@focus_bp.get("/api/goals")
@jwt_required()
def list_goals():
    u = current_user()
    if not u:
        return fail("User not found.", 401)
    rows = Goal.query.filter_by(user_id=u.id).order_by(Goal.id.desc()).all()
    return jsonify([_serialize_goal(g) for g in rows])


@focus_bp.post("/api/goals")
@jwt_required()
def create_goal():
    u = current_user()
    if not u:
        return fail("User not found.", 401)
    d = request.get_json(silent=True) or {}
    title = str(d.get("title") or "").strip()
    if not title:
        return fail("title is required.")
    try:
        target = int(d.get("target", 100))
        progress = int(d.get("progress", 0))
    except (TypeError, ValueError):
        return fail("target and progress must be integers.")
    if target < 1:
        return fail("target must be at least 1.")
    if progress < 0:
        return fail("progress cannot be negative.")
    g = Goal(user_id=u.id, title=title[:240], target=target, progress=progress)
    db.session.add(g)
    db.session.commit()
    return jsonify(_serialize_goal(g)), 201


@focus_bp.patch("/api/goals/<int:item_id>")
@jwt_required()
def update_goal(item_id):
    g = owned(Goal, item_id)
    if not g:
        return fail("Record not found.", 404)
    d = request.get_json(silent=True) or {}
    if "title" in d:
        title = str(d.get("title") or "").strip()
        if not title:
            return fail("title cannot be empty.")
        g.title = title[:240]
    if "target" in d:
        try:
            target = int(d["target"])
        except (TypeError, ValueError):
            return fail("target must be an integer.")
        if target < 1:
            return fail("target must be at least 1.")
        g.target = target
    if "progress" in d:
        try:
            progress = int(d["progress"])
        except (TypeError, ValueError):
            return fail("progress must be an integer.")
        if progress < 0:
            return fail("progress cannot be negative.")
        g.progress = progress
    db.session.commit()
    return jsonify(_serialize_goal(g))


@focus_bp.delete("/api/goals/<int:item_id>")
@jwt_required()
def delete_goal(item_id):
    g = owned(Goal, item_id)
    if not g:
        return fail("Record not found.", 404)
    db.session.delete(g)
    db.session.commit()
    return jsonify(message="Deleted")
