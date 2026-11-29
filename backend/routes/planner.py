import json
from datetime import date, datetime, timedelta

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required

from ai_service import ask_ai
from extensions import db
from models import StudyTimetable, Subject, Task
from services.helpers import (
    current_user,
    fail,
    owned,
    parse_json_block,
    pdf_response,
    safe_json_loads,
    subject_map_for,
)
from services.pdf_service import build_planner_pdf

planner_bp = Blueprint("planner", __name__)

VALID_TASK_TYPES = {"study", "assignment", "exam"}
VALID_PRIORITIES = {"High", "Medium", "Low"}


def _serialize_subject(s):
    return {
        "id": s.id,
        "name": s.name,
        "code": s.code or "",
        "grade": s.grade or "",
    }


def _serialize_task(t, subj_map):
    return {
        "id": t.id,
        "title": t.title,
        "subject_id": t.subject_id,
        "subject_name": subj_map.get(t.subject_id, ""),
        "task_type": t.task_type or "study",
        "priority": t.priority or "Medium",
        "due_date": t.due_date.isoformat() if t.due_date else None,
        "scheduled_date": t.scheduled_date.isoformat() if t.scheduled_date else None,
        "start_time": t.start_time or "",
        "end_time": t.end_time or "",
        "reminder_at": t.reminder_at.isoformat() if t.reminder_at else None,
        "notes": t.notes or "",
        "completed": bool(t.completed),
    }


def _parse_date(val, field_name):
    if val is None or (isinstance(val, str) and not val.strip()):
        return None, None
    if isinstance(val, date) and not isinstance(val, datetime):
        return val, None
    if isinstance(val, str):
        try:
            return date.fromisoformat(val.strip()), None
        except ValueError:
            return None, f"{field_name} must be YYYY-MM-DD."
    return None, f"{field_name} must be YYYY-MM-DD."


def _parse_datetime(val):
    if val is None or (isinstance(val, str) and not val.strip()):
        return None, None
    if isinstance(val, str):
        try:
            return datetime.fromisoformat(val.strip().replace("Z", "")), None
        except ValueError:
            return None, "reminder_at must be ISO datetime (YYYY-MM-DDTHH:MM)."
    return None, "reminder_at must be ISO datetime."


# ---------- Subjects ----------
@planner_bp.get("/api/subjects")
@jwt_required()
def list_subjects():
    u = current_user()
    if not u:
        return fail("User not found.", 401)
    rows = Subject.query.filter_by(user_id=u.id).order_by(Subject.id.desc()).all()
    return jsonify([_serialize_subject(s) for s in rows])


@planner_bp.post("/api/subjects")
@jwt_required()
def create_subject():
    u = current_user()
    if not u:
        return fail("User not found.", 401)
    d = request.get_json(silent=True) or {}
    name = str(d.get("name") or "").strip()
    if not name:
        return fail("name is required.")
    s = Subject(
        user_id=u.id,
        name=name[:160],
        code=str(d.get("code") or "").strip()[:40],
        grade=str(d.get("grade") or "").strip()[:20],
    )
    db.session.add(s)
    db.session.commit()
    return jsonify(_serialize_subject(s)), 201


@planner_bp.patch("/api/subjects/<int:item_id>")
@jwt_required()
def update_subject(item_id):
    s = owned(Subject, item_id)
    if not s:
        return fail("Record not found.", 404)
    d = request.get_json(silent=True) or {}
    if "name" in d:
        name = str(d.get("name") or "").strip()
        if not name:
            return fail("name cannot be empty.")
        s.name = name[:160]
    if "code" in d:
        s.code = str(d.get("code") or "").strip()[:40]
    if "grade" in d:
        s.grade = str(d.get("grade") or "").strip()[:20]
    db.session.commit()
    return jsonify(_serialize_subject(s))


@planner_bp.delete("/api/subjects/<int:item_id>")
@jwt_required()
def delete_subject(item_id):
    s = owned(Subject, item_id)
    if not s:
        return fail("Record not found.", 404)
    Task.query.filter_by(subject_id=s.id).update({"subject_id": None})
    db.session.delete(s)
    db.session.commit()
    return jsonify(message="Deleted")


# ---------- Tasks ----------
def _clean_task_payload(u, d):
    cleaned = {}
    if "title" in d:
        title = str(d.get("title") or "").strip()
        if not title:
            return None, "title cannot be empty."
        cleaned["title"] = title[:240]
    if "subject_id" in d:
        sid = d.get("subject_id")
        if sid in (None, ""):
            cleaned["subject_id"] = None
        else:
            try:
                sid_int = int(sid)
            except (TypeError, ValueError):
                return None, "subject_id must be an integer."
            if not owned(Subject, sid_int):
                return None, "Subject not found."
            cleaned["subject_id"] = sid_int
    if "task_type" in d:
        tt = str(d.get("task_type") or "study").strip().lower()
        if tt not in VALID_TASK_TYPES:
            return None, "task_type must be study, assignment, or exam."
        cleaned["task_type"] = tt
    if "priority" in d:
        pr = str(d.get("priority") or "Medium").strip().title()
        if pr not in VALID_PRIORITIES:
            return None, "priority must be High, Medium, or Low."
        cleaned["priority"] = pr
    for df in ("due_date", "scheduled_date"):
        if df in d:
            parsed, err = _parse_date(d.get(df), df)
            if err:
                return None, err
            cleaned[df] = parsed
    if "reminder_at" in d:
        rem, err = _parse_datetime(d.get("reminder_at"))
        if err:
            return None, err
        cleaned["reminder_at"] = rem
    if "start_time" in d:
        cleaned["start_time"] = str(d.get("start_time") or "").strip()[:10]
    if "end_time" in d:
        cleaned["end_time"] = str(d.get("end_time") or "").strip()[:10]
    if "notes" in d:
        cleaned["notes"] = str(d.get("notes") or "").strip()
    if "completed" in d:
        cleaned["completed"] = bool(d.get("completed"))
    return cleaned, None


@planner_bp.get("/api/tasks")
@jwt_required()
def list_tasks():
    u = current_user()
    if not u:
        return fail("User not found.", 401)
    q = Task.query.filter_by(user_id=u.id)
    tt = request.args.get("task_type")
    pr = request.args.get("priority")
    sid = request.args.get("subject_id")
    if tt in VALID_TASK_TYPES:
        q = q.filter_by(task_type=tt)
    if pr and pr.title() in VALID_PRIORITIES:
        q = q.filter_by(priority=pr.title())
    if sid and sid.isdigit():
        q = q.filter_by(subject_id=int(sid))
    rows = q.order_by(Task.id.desc()).all()
    subj_map = subject_map_for(u.id)
    return jsonify([_serialize_task(t, subj_map) for t in rows])


@planner_bp.post("/api/tasks")
@jwt_required()
def create_task():
    u = current_user()
    if not u:
        return fail("User not found.", 401)
    d = request.get_json(silent=True) or {}
    if not str(d.get("title") or "").strip():
        return fail("title is required.")
    cleaned, err = _clean_task_payload(u, d)
    if err:
        return fail(err)
    t = Task(user_id=u.id, **cleaned)
    db.session.add(t)
    db.session.commit()
    return jsonify(_serialize_task(t, subject_map_for(u.id))), 201


@planner_bp.patch("/api/tasks/<int:item_id>")
@jwt_required()
def update_task(item_id):
    u = current_user()
    if not u:
        return fail("User not found.", 401)
    t = owned(Task, item_id)
    if not t:
        return fail("Record not found.", 404)
    d = request.get_json(silent=True) or {}
    cleaned, err = _clean_task_payload(u, d)
    if err:
        return fail(err)
    for k, v in cleaned.items():
        setattr(t, k, v)
    db.session.commit()
    return jsonify(_serialize_task(t, subject_map_for(u.id)))


@planner_bp.delete("/api/tasks/<int:item_id>")
@jwt_required()
def delete_task(item_id):
    t = owned(Task, item_id)
    if not t:
        return fail("Record not found.", 404)
    db.session.delete(t)
    db.session.commit()
    return jsonify(message="Deleted")


# ---------- AI Timetable & PDF ----------
def _serialize_timetable(tt):
    return {
        "id": tt.id,
        "title": tt.title,
        "plan_type": tt.plan_type,
        "start_date": tt.start_date.isoformat() if tt.start_date else None,
        "end_date": tt.end_date.isoformat() if tt.end_date else None,
        "slots": safe_json_loads(tt.slots_json, []),
        "created_at": tt.created_at.isoformat() if tt.created_at else None,
    }


@planner_bp.get("/api/planner/timetables")
@jwt_required()
def list_timetables():
    u = current_user()
    if not u:
        return fail("User not found.", 401)
    rows = (
        StudyTimetable.query.filter_by(user_id=u.id)
        .order_by(StudyTimetable.id.desc())
        .limit(10)
        .all()
    )
    return jsonify([_serialize_timetable(r) for r in rows])


@planner_bp.post("/api/planner/timetables")
@jwt_required()
def save_timetable():
    u = current_user()
    if not u:
        return fail("User not found.", 401)
    d = request.get_json(silent=True) or {}
    plan_type = str(d.get("plan_type") or "weekly").strip().lower()
    if plan_type not in ("daily", "weekly"):
        plan_type = "weekly"
    start_date_obj, err = _parse_date(d.get("start_date"), "start_date")
    if err:
        return fail(err)
    start_dt = start_date_obj or date.today()
    end_dt = start_dt if plan_type == "daily" else start_dt + timedelta(days=6)
    slots = d.get("slots")
    if not isinstance(slots, list) or not slots:
        return fail("slots must be a non-empty list.")
    title = str(d.get("title") or f"{plan_type.title()} Study Plan ({start_dt.isoformat()})").strip()[:200]
    tt = StudyTimetable(
        user_id=u.id,
        title=title,
        plan_type=plan_type,
        start_date=start_dt,
        end_date=end_dt,
        slots_json=json.dumps(slots),
    )
    db.session.add(tt)
    db.session.commit()
    return jsonify(_serialize_timetable(tt)), 201


@planner_bp.post("/api/planner/timetables/<int:tt_id>/apply")
@jwt_required()
def apply_timetable_to_tasks(tt_id):
    u = current_user()
    if not u:
        return fail("User not found.", 401)
    tt = owned(StudyTimetable, tt_id)
    if not tt:
        return fail("Timetable not found.", 404)
    slots = safe_json_loads(tt.slots_json, [])
    if not slots:
        return fail("Timetable has no slots to apply.")

    subj_by_name = {
        s.name.strip().lower(): s.id
        for s in Subject.query.filter_by(user_id=u.id).all()
    }
    created = []
    for slot in slots:
        if not isinstance(slot, dict):
            continue
        subj_name = str(slot.get("subject") or "").strip()
        topic = str(slot.get("topic") or slot.get("activity") or "Study Session").strip()
        title = f"{subj_name}: {topic}" if subj_name and subj_name.lower() not in topic.lower() else topic
        sched_date, _ = _parse_date(slot.get("date"), "date")
        time_str = str(slot.get("time") or "").strip()
        start_time, end_time = "", ""
        if "-" in time_str:
            parts = [p.strip() for p in time_str.split("-", 1)]
            start_time = parts[0][:10]
            end_time = parts[1][:10]
        prio = str(slot.get("priority") or "Medium").strip().title()
        if prio not in VALID_PRIORITIES:
            prio = "Medium"
        task = Task(
            user_id=u.id,
            subject_id=subj_by_name.get(subj_name.lower()),
            title=title[:240],
            task_type="study",
            priority=prio,
            scheduled_date=sched_date or tt.start_date or date.today(),
            due_date=sched_date or tt.start_date or date.today(),
            start_time=start_time,
            end_time=end_time,
            notes=f"Scheduled from {tt.title}",
        )
        db.session.add(task)
        created.append(task)
    db.session.commit()
    subj_map = subject_map_for(u.id)
    return jsonify(created=[_serialize_task(t, subj_map) for t in created]), 201


@planner_bp.delete("/api/planner/timetables/<int:tt_id>")
@jwt_required()
def delete_timetable(tt_id):
    tt = owned(StudyTimetable, tt_id)
    if not tt:
        return fail("Timetable not found.", 404)
    db.session.delete(tt)
    db.session.commit()
    return jsonify(message="Deleted")


@planner_bp.post("/api/planner/ai-timetable")
@jwt_required()
def generate_ai_timetable():
    u = current_user()
    if not u:
        return fail("User not found.", 401)
    d = request.get_json(silent=True) or {}
    plan_type = str(d.get("plan_type") or "weekly").strip().lower()
    if plan_type not in ("daily", "weekly"):
        plan_type = "weekly"
    start_date_obj, err = _parse_date(d.get("start_date"), "start_date")
    if err:
        return fail(err)
    start_dt = start_date_obj or date.today()
    end_dt = start_dt if plan_type == "daily" else start_dt + timedelta(days=6)

    hours_per_day = d.get("hours_per_day", 3)
    subjects_input = str(d.get("subjects") or "").strip()
    exam_notes = str(d.get("exam_notes") or "").strip()

    user_subjects = [s.name for s in Subject.query.filter_by(user_id=u.id).all()]
    subj_str = subjects_input or ", ".join(user_subjects) or "General Studies"

    open_tasks = Task.query.filter_by(user_id=u.id, completed=False).all()
    task_summary = "; ".join(
        f"{t.title} ({t.priority}, due {t.due_date.isoformat() if t.due_date else 'none'})"
        for t in open_tasks[:12]
    )

    prompt = (
        f"Create a {plan_type} study timetable starting {start_dt.isoformat()} to {end_dt.isoformat()}. "
        f"Subjects: {subj_str}. Daily available study hours: {hours_per_day}. "
        f"Exam/focus notes: {exam_notes or 'None'}. Pending tasks: {task_summary or 'None'}.\n"
        "Return ONLY JSON with keys: "
        '"title" (short timetable title), '
        '"slots" (array of 5-14 objects with keys: '
        '"day" (e.g. "Mon" or date), "date" (YYYY-MM-DD), "time" (e.g. "09:00-10:30"), '
        '"subject" (string), "topic" (specific study activity), "priority" ("High"|"Medium"|"Low")).'
    )
    answer, ai_err = ask_ai(
        [{"role": "user", "content": prompt}],
        system="You are an expert academic study planner. Output valid JSON only.",
    )
    if ai_err:
        return jsonify(error=ai_err), 503

    title = f"{plan_type.title()} Study Plan ({start_dt.isoformat()})"
    slots = []
    try:
        parsed = parse_json_block(answer)
        if isinstance(parsed, dict):
            title = str(parsed.get("title") or title)[:200]
            if isinstance(parsed.get("slots"), list):
                slots = parsed["slots"]
        elif isinstance(parsed, list):
            slots = parsed
    except (ValueError, TypeError):
        slots = [
            {
                "day": start_dt.strftime("%a"),
                "date": start_dt.isoformat(),
                "time": "09:00-11:00",
                "subject": subj_str.split(",")[0].strip(),
                "topic": answer[:400],
                "priority": "High",
            }
        ]

    tt = StudyTimetable(
        user_id=u.id,
        title=title,
        plan_type=plan_type,
        start_date=start_dt,
        end_date=end_dt,
        slots_json=json.dumps(slots),
    )
    db.session.add(tt)
    db.session.commit()
    return jsonify(_serialize_timetable(tt)), 201


@planner_bp.get("/api/planner/pdf")
@jwt_required()
def download_planner_pdf():
    u = current_user()
    if not u:
        return fail("User not found.", 401)
    view = (request.args.get("view") or "weekly").strip().lower()
    if view not in ("daily", "weekly"):
        view = "weekly"
    date_param, err = _parse_date(request.args.get("date"), "date")
    if err:
        return fail(err)
    target = date_param or date.today()
    subj_map = subject_map_for(u.id)

    all_tasks = Task.query.filter_by(user_id=u.id).order_by(Task.due_date.asc(), Task.id.desc()).all()
    if view == "daily":
        filtered_tasks = [
            t for t in all_tasks if (t.scheduled_date == target or t.due_date == target)
        ] or [t for t in all_tasks if not t.completed][:10]
    else:
        monday = target - timedelta(days=target.weekday())
        sunday = monday + timedelta(days=6)
        filtered_tasks = [
            t
            for t in all_tasks
            if ((t.scheduled_date and monday <= t.scheduled_date <= sunday) or (t.due_date and monday <= t.due_date <= sunday))
        ] or all_tasks[:20]

    tt_id = request.args.get("timetable_id")
    tt_obj = None
    if tt_id and tt_id.isdigit():
        tt_obj = owned(StudyTimetable, int(tt_id))
    else:
        tt_obj = (
            StudyTimetable.query.filter_by(user_id=u.id, plan_type=view)
            .order_by(StudyTimetable.id.desc())
            .first()
        )
    tt_data = _serialize_timetable(tt_obj) if tt_obj else None

    pdf_bytes = build_planner_pdf(u, view, target.isoformat(), filtered_tasks, tt_data, subj_map)
    return pdf_response(pdf_bytes, f"study_planner_{view}_{target.isoformat()}.pdf")
