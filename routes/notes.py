import json
from datetime import datetime

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required

from ai_service import ask_ai
from extensions import db
from models import Note, Subject
from services.helpers import (
    current_user,
    fail,
    owned,
    parse_json_block,
    pdf_response,
    safe_json_loads,
    subject_map_for,
)
from services.pdf_service import build_note_pdf

notes_bp = Blueprint("notes", __name__)


def _serialize_note(n, subj_map):
    return {
        "id": n.id,
        "title": n.title,
        "content": n.content or "",
        "subject_id": n.subject_id,
        "subject_name": subj_map.get(n.subject_id, ""),
        "is_pinned": bool(n.is_pinned),
        "ai_summary": n.ai_summary or "",
        "ai_explanation": n.ai_explanation or "",
        "key_points": n.key_points or "",
        "revision_points": n.revision_points or "",
        "flashcards": safe_json_loads(n.flashcards_json, []),
        "created_at": n.created_at.isoformat() if n.created_at else None,
        "updated_at": n.updated_at.isoformat() if n.updated_at else None,
    }


@notes_bp.get("/api/notes")
@jwt_required()
def list_notes():
    u = current_user()
    if not u:
        return fail("User not found.", 401)
    q = Note.query.filter_by(user_id=u.id)
    sid = request.args.get("subject_id")
    if sid and sid.isdigit():
        q = q.filter_by(subject_id=int(sid))
    if request.args.get("pinned") == "true":
        q = q.filter_by(is_pinned=True)
    search = (request.args.get("q") or "").strip().lower()
    rows = q.order_by(Note.is_pinned.desc(), Note.updated_at.desc(), Note.id.desc()).all()
    if search:
        rows = [
            r
            for r in rows
            if search in (r.title or "").lower()
            or search in (r.content or "").lower()
            or search in (r.ai_summary or "").lower()
        ]
    subj_map = subject_map_for(u.id)
    return jsonify([_serialize_note(n, subj_map) for n in rows])


@notes_bp.post("/api/notes")
@jwt_required()
def create_note():
    u = current_user()
    if not u:
        return fail("User not found.", 401)
    d = request.get_json(silent=True) or {}
    title = str(d.get("title") or "").strip()
    if not title:
        return fail("title is required.")
    sid = d.get("subject_id")
    if sid in ("", None):
        sid = None
    else:
        try:
            sid = int(sid)
        except (TypeError, ValueError):
            return fail("subject_id must be an integer.")
        if not owned(Subject, sid):
            return fail("Subject not found.", 404)

    n = Note(
        user_id=u.id,
        title=title[:240],
        content=str(d.get("content") or ""),
        subject_id=sid,
        is_pinned=bool(d.get("is_pinned", False)),
    )
    db.session.add(n)
    db.session.commit()
    return jsonify(_serialize_note(n, subject_map_for(u.id))), 201


@notes_bp.patch("/api/notes/<int:item_id>")
@jwt_required()
def update_note(item_id):
    u = current_user()
    if not u:
        return fail("User not found.", 401)
    n = owned(Note, item_id)
    if not n:
        return fail("Record not found.", 404)
    d = request.get_json(silent=True) or {}
    if "title" in d:
        title = str(d.get("title") or "").strip()
        if not title:
            return fail("title cannot be empty.")
        n.title = title[:240]
    if "content" in d:
        n.content = str(d.get("content") or "")
    if "is_pinned" in d:
        n.is_pinned = bool(d.get("is_pinned"))
    if "subject_id" in d:
        sid = d.get("subject_id")
        if sid in ("", None):
            n.subject_id = None
        else:
            try:
                sid_int = int(sid)
            except (TypeError, ValueError):
                return fail("subject_id must be an integer.")
            if not owned(Subject, sid_int):
                return fail("Subject not found.", 404)
            n.subject_id = sid_int
    n.updated_at = datetime.utcnow()
    db.session.commit()
    return jsonify(_serialize_note(n, subject_map_for(u.id)))


@notes_bp.delete("/api/notes/<int:item_id>")
@jwt_required()
def delete_note(item_id):
    n = owned(Note, item_id)
    if not n:
        return fail("Record not found.", 404)
    db.session.delete(n)
    db.session.commit()
    return jsonify(message="Deleted")


@notes_bp.post("/api/notes/generate")
@jwt_required()
def generate_notes():
    d = request.get_json(silent=True) or {}
    topic = (d.get("topic") or "").strip()
    if not topic:
        return fail("topic is required.")
    answer, error = ask_ai(
        [
            {
                "role": "user",
                "content": (
                    f"Create clear structured study notes on: {topic}. "
                    "Include definition, key points, examples, and a short summary."
                ),
            }
        ]
    )
    if error:
        return jsonify(error=error), 503
    return jsonify(title=topic, content=answer)


@notes_bp.post("/api/notes/<int:item_id>/ai-process")
@jwt_required()
def ai_process_note(item_id):
    u = current_user()
    if not u:
        return fail("User not found.", 401)
    n = owned(Note, item_id)
    if not n:
        return fail("Record not found.", 404)
    d = request.get_json(silent=True) or {}
    action = str(d.get("action") or "all").strip().lower()
    source_text = (d.get("content") or n.content or "").strip()
    if not source_text:
        return fail("Add note content before running AI tools.")

    valid_actions = {"summarize", "explain", "key_points", "revision", "flashcards", "all"}
    if action not in valid_actions:
        return fail("Invalid action.")

    if action == "all":
        prompt = (
            f"Analyze these study notes titled '{n.title}':\n\n{source_text[:12000]}\n\n"
            "Return ONLY valid JSON with keys:\n"
            '- "ai_summary": concise summary (3-5 sentences)\n'
            '- "ai_explanation": simple beginner-friendly explanation\n'
            '- "key_points": bulleted important definitions and key points as a single string\n'
            '- "revision_points": bulleted quick exam revision points as a single string\n'
            '- "flashcards": array of 5 objects {"question": string, "answer": string}'
        )
        ans, err = ask_ai([{"role": "user", "content": prompt}])
        if err:
            return jsonify(error=err), 503
        try:
            parsed = parse_json_block(ans)
            if isinstance(parsed, dict):
                n.ai_summary = str(parsed.get("ai_summary") or "")
                n.ai_explanation = str(parsed.get("ai_explanation") or "")
                kp = parsed.get("key_points")
                n.key_points = "\n".join(f"- {x}" for x in kp) if isinstance(kp, list) else str(kp or "")
                rp = parsed.get("revision_points")
                n.revision_points = "\n".join(f"- {x}" for x in rp) if isinstance(rp, list) else str(rp or "")
                cards = parsed.get("flashcards")
                if isinstance(cards, list):
                    n.flashcards_json = json.dumps(cards[:10])
        except (ValueError, TypeError):
            n.ai_summary = ans
    elif action == "summarize":
        ans, err = ask_ai([{"role": "user", "content": f"Summarize these study notes concisely in 4-6 bullet points:\n\n{source_text[:12000]}"}])
        if err:
            return jsonify(error=err), 503
        n.ai_summary = ans
    elif action == "explain":
        ans, err = ask_ai([{"role": "user", "content": f"Explain the concepts in these notes in simple language with easy analogies:\n\n{source_text[:12000]}"}])
        if err:
            return jsonify(error=err), 503
        n.ai_explanation = ans
    elif action == "key_points":
        ans, err = ask_ai([{"role": "user", "content": f"Extract the most important definitions, formulas, and key points from these notes:\n\n{source_text[:12000]}"}])
        if err:
            return jsonify(error=err), 503
        n.key_points = ans
    elif action == "revision":
        ans, err = ask_ai([{"role": "user", "content": f"Create quick exam revision points from these notes:\n\n{source_text[:12000]}"}])
        if err:
            return jsonify(error=err), 503
        n.revision_points = ans
    elif action == "flashcards":
        ans, err = ask_ai(
            [
                {
                    "role": "user",
                    "content": (
                        f"Create 6 Q&A flashcards for memorization from these notes:\n\n{source_text[:12000]}\n\n"
                        'Return ONLY a JSON array of objects: [{"question": string, "answer": string}].'
                    ),
                }
            ]
        )
        if err:
            return jsonify(error=err), 503
        try:
            parsed = parse_json_block(ans)
            if isinstance(parsed, dict) and isinstance(parsed.get("flashcards"), list):
                parsed = parsed["flashcards"]
            if isinstance(parsed, list):
                cleaned = [
                    {"question": str(c.get("question", "")).strip(), "answer": str(c.get("answer", "")).strip()}
                    for c in parsed
                    if isinstance(c, dict) and c.get("question") and c.get("answer")
                ]
                n.flashcards_json = json.dumps(cleaned)
        except (ValueError, TypeError):
            n.flashcards_json = json.dumps([{"question": f"Key takeaway from {n.title}", "answer": ans[:500]}])

    n.updated_at = datetime.utcnow()
    db.session.commit()
    return jsonify(_serialize_note(n, subject_map_for(u.id)))


@notes_bp.get("/api/notes/<int:item_id>/pdf")
@jwt_required()
def download_note_pdf(item_id):
    u = current_user()
    if not u:
        return fail("User not found.", 401)
    n = owned(Note, item_id)
    if not n:
        return fail("Record not found.", 404)
    section = (request.args.get("section") or "all").strip().lower()
    if section not in ("all", "original", "summary", "revision", "flashcards"):
        section = "all"
    subj_name = subject_map_for(u.id).get(n.subject_id, "")
    pdf_bytes = build_note_pdf(u, n, subject_name=subj_name, section=section)
    return pdf_response(pdf_bytes, f"note_{n.id}_{section}.pdf")
