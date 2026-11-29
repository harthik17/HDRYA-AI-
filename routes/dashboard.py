from datetime import date, datetime, timedelta

from flask import Blueprint, jsonify
from flask_jwt_extended import jwt_required
from sqlalchemy import func

from ai_service import ask_ai
from extensions import db
from models import (
    FocusSession,
    Goal,
    Note,
    QuizAttempt,
    Resource,
    Subject,
    Task,
)
from services.helpers import (
    current_user,
    fail,
    get_or_create_profile,
    subject_map_for,
    weekly_focus_breakdown,
)

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.get("/api/dashboard")
@jwt_required()
def dashboard():
    u = current_user()
    if not u:
        return fail("User not found.", 401)
    uid = u.id
    prof = get_or_create_profile(uid)
    today = date.today()
    horizon = today + timedelta(days=14)
    subj_map = subject_map_for(uid)

    all_tasks = Task.query.filter_by(user_id=uid).order_by(Task.id.desc()).all()
    tasks_total = len(all_tasks)
    tasks_done = sum(1 for t in all_tasks if t.completed)
    tasks_pending = tasks_total - tasks_done

    today_tasks = [
        {
            "id": t.id,
            "title": t.title,
            "task_type": t.task_type or "study",
            "priority": t.priority or "Medium",
            "subject_name": subj_map.get(t.subject_id, ""),
            "due_date": t.due_date.isoformat() if t.due_date else None,
            "scheduled_date": t.scheduled_date.isoformat() if t.scheduled_date else None,
            "start_time": t.start_time or "",
            "completed": bool(t.completed),
        }
        for t in all_tasks
        if (t.scheduled_date == today or t.due_date == today)
    ]
    if not today_tasks:
        today_tasks = [
            {
                "id": t.id,
                "title": t.title,
                "task_type": t.task_type or "study",
                "priority": t.priority or "Medium",
                "subject_name": subj_map.get(t.subject_id, ""),
                "due_date": t.due_date.isoformat() if t.due_date else None,
                "scheduled_date": t.scheduled_date.isoformat() if t.scheduled_date else None,
                "start_time": t.start_time or "",
                "completed": bool(t.completed),
            }
            for t in all_tasks
            if not t.completed
        ][:5]

    upcoming_deadlines = sorted(
        [
            {
                "id": t.id,
                "title": t.title,
                "task_type": t.task_type or "study",
                "priority": t.priority or "Medium",
                "subject_name": subj_map.get(t.subject_id, ""),
                "due_date": t.due_date.isoformat(),
                "days_left": (t.due_date - today).days,
            }
            for t in all_tasks
            if not t.completed and t.due_date and today <= t.due_date <= horizon
        ],
        key=lambda item: item["due_date"],
    )[:8]

    recent_notes = (
        Note.query.filter_by(user_id=uid).order_by(Note.updated_at.desc()).limit(4).all()
    )
    recent_focus = (
        FocusSession.query.filter_by(user_id=uid)
        .order_by(FocusSession.created_at.desc())
        .limit(4)
        .all()
    )

    recent_activity = []
    for n in recent_notes:
        ts = n.updated_at or n.created_at
        recent_activity.append(
            {
                "kind": "note",
                "title": f"Updated note: {n.title}",
                "meta": subj_map.get(n.subject_id, "General"),
                "timestamp": ts.isoformat() if ts else "",
            }
        )
    for f in recent_focus:
        recent_activity.append(
            {
                "kind": "focus",
                "title": f"Completed {f.minutes} min {(f.session_type or 'focus').replace('_', ' ')} session",
                "meta": subj_map.get(f.subject_id, "Focus Timer"),
                "timestamp": f.created_at.isoformat() if f.created_at else "",
            }
        )
    recent_activity.sort(key=lambda x: x["timestamp"], reverse=True)

    today_start = datetime.combine(today, datetime.min.time())
    today_focus_minutes = int(
        db.session.query(func.coalesce(func.sum(FocusSession.minutes), 0))
        .filter(
            FocusSession.user_id == uid,
            FocusSession.session_type == "focus",
            FocusSession.created_at >= today_start,
        )
        .scalar()
        or 0
    )

    total_focus_minutes = int(
        db.session.query(func.coalesce(func.sum(FocusSession.minutes), 0))
        .filter(
            FocusSession.user_id == uid,
            FocusSession.session_type == "focus",
        )
        .scalar()
        or 0
    )

    attempts = QuizAttempt.query.filter_by(user_id=uid).all()
    avg_score = (
        round(sum(a.score_percent for a in attempts) / len(attempts))
        if attempts
        else None
    )

    return jsonify(
        user={"name": u.name, "email": u.email, "course": prof.course},
        subjects=Subject.query.filter_by(user_id=uid).count(),
        notes=Note.query.filter_by(user_id=uid).count(),
        resources=Resource.query.filter_by(user_id=uid).count(),
        tasks_total=tasks_total,
        tasks_done=tasks_done,
        tasks_pending=tasks_pending,
        goals=Goal.query.filter_by(user_id=uid).count(),
        focus_minutes=total_focus_minutes,
        today_focus_minutes=today_focus_minutes,
        daily_study_goal_mins=prof.daily_study_goal_mins or 120,
        quiz_attempts=len(attempts),
        avg_quiz_score=avg_score,
        weekly_focus=weekly_focus_breakdown(uid),
        today_tasks=today_tasks,
        upcoming_deadlines=upcoming_deadlines,
        recent_activity=recent_activity[:6],
    )


@dashboard_bp.post("/api/dashboard/recommendations")
@jwt_required()
def dashboard_recommendations():
    u = current_user()
    if not u:
        return fail("User not found.", 401)
    prof = get_or_create_profile(u.id)
    subj_map = subject_map_for(u.id)
    pending = (
        Task.query.filter_by(user_id=u.id, completed=False)
        .order_by(Task.due_date.asc())
        .limit(6)
        .all()
    )
    task_lines = [
        f"- {t.title} ({subj_map.get(t.subject_id, 'General')}, priority {t.priority or 'Medium'}"
        + (f", due {t.due_date.isoformat()}" if t.due_date else "")
        + ")"
        for t in pending
    ]
    focus_mins = int(
        db.session.query(func.coalesce(func.sum(FocusSession.minutes), 0))
        .filter(
            FocusSession.user_id == u.id,
            FocusSession.session_type == "focus",
            FocusSession.created_at >= datetime.combine(date.today(), datetime.min.time()),
        )
        .scalar()
        or 0
    )
    prompt = (
        f"Student: {u.name} | Course: {prof.course or 'General Studies'}\n"
        f"Today's focus: {focus_mins} / {prof.daily_study_goal_mins or 120} mins\n"
        f"Pending tasks:\n" + ("\n".join(task_lines) if task_lines else "- No pending tasks recorded yet")
        + "\n\nGive 3 short, practical daily study recommendations (concise bullet points)."
    )
    text, err = ask_ai([{"role": "user", "content": prompt}])
    if err:
        return fail(err, 503)
    return jsonify(recommendations=text)
