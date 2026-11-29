from datetime import datetime

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required

from ai_service import ask_ai
from extensions import db
from models import ChatMessage, ChatSession, Subject
from services.helpers import current_user, fail, owned, pdf_response, subject_map_for
from services.pdf_service import build_assistant_pdf

assistant_bp = Blueprint("assistant", __name__)

MODE_INSTRUCTIONS = {
    "general": "Explain clearly with accurate definitions, steps, and helpful examples.",
    "concept": "Explain the concept in simple, student-friendly language with clear structure and analogies.",
    "step_by_step": "Provide a numbered, step-by-step solution showing every intermediate step clearly.",
    "programming": "Explain the programming concept clearly, provide clean code examples, and point out common bugs or fixes.",
    "examples": "Teach using concrete, practical real-world examples and worked scenarios.",
}


def _serialize_session(s, subj_map):
    count = ChatMessage.query.filter_by(session_id=s.id).count()
    return {
        "id": s.id,
        "title": s.title,
        "subject_id": s.subject_id,
        "subject_name": subj_map.get(s.subject_id, ""),
        "message_count": count,
        "created_at": s.created_at.isoformat() if s.created_at else None,
        "updated_at": s.updated_at.isoformat() if s.updated_at else None,
    }


def _serialize_msg(m):
    return {
        "id": m.id,
        "role": m.role,
        "mode": m.mode or "general",
        "content": m.content,
        "created_at": m.created_at.isoformat() if m.created_at else None,
    }


@assistant_bp.get("/api/assistant/sessions")
@jwt_required()
def list_sessions():
    u = current_user()
    if not u:
        return fail("User not found.", 401)
    subj_map = subject_map_for(u.id)
    rows = (
        ChatSession.query.filter_by(user_id=u.id)
        .order_by(ChatSession.updated_at.desc(), ChatSession.id.desc())
        .all()
    )
    return jsonify([_serialize_session(s, subj_map) for s in rows])


@assistant_bp.post("/api/assistant/sessions")
@jwt_required()
def create_session():
    u = current_user()
    if not u:
        return fail("User not found.", 401)
    d = request.get_json(silent=True) or {}
    title = str(d.get("title") or "New Study Chat").strip()[:200] or "New Study Chat"
    subject_id = d.get("subject_id")
    if subject_id is not None:
        if not owned(Subject, subject_id):
            return fail("Subject not found.", 404)
    s = ChatSession(user_id=u.id, title=title, subject_id=subject_id)
    db.session.add(s)
    db.session.commit()
    return jsonify(_serialize_session(s, subject_map_for(u.id))), 201


@assistant_bp.get("/api/assistant/sessions/<int:session_id>")
@jwt_required()
def get_session(session_id):
    u = current_user()
    if not u:
        return fail("User not found.", 401)
    s = owned(ChatSession, session_id)
    if not s:
        return fail("Chat session not found.", 404)
    msgs = ChatMessage.query.filter_by(session_id=s.id).order_by(ChatMessage.id.asc()).all()
    out = _serialize_session(s, subject_map_for(u.id))
    out["messages"] = [_serialize_msg(m) for m in msgs]
    return jsonify(out)


@assistant_bp.delete("/api/assistant/sessions/<int:session_id>")
@jwt_required()
def delete_session(session_id):
    s = owned(ChatSession, session_id)
    if not s:
        return fail("Chat session not found.", 404)
    ChatMessage.query.filter_by(session_id=s.id).delete()
    db.session.delete(s)
    db.session.commit()
    return jsonify(message="Deleted")


@assistant_bp.post("/api/assistant/ask")
@jwt_required()
def ask():
    u = current_user()
    if not u:
        return fail("User not found.", 401)
    d = request.get_json(silent=True) or {}
    q = (d.get("question") or "").strip()
    if not q:
        return fail("question is required.")

    mode = str(d.get("mode") or "general").strip().lower()
    if mode not in MODE_INSTRUCTIONS:
        mode = "general"

    session_id = d.get("session_id")
    subject_id = d.get("subject_id")
    subject_name = ""
    if subject_id is not None and subject_id != "":
        subj = owned(Subject, int(subject_id))
        if not subj:
            return fail("Subject not found.", 404)
        subject_name = subj.name
        subject_id = subj.id
    else:
        subject_id = None

    sess = None
    if session_id:
        sess = owned(ChatSession, int(session_id))
        if not sess:
            return fail("Chat session not found.", 404)
        if not subject_name and sess.subject_id:
            subj = owned(Subject, sess.subject_id)
            subject_name = subj.name if subj else ""

    history_msgs = []
    if sess:
        prior = (
            ChatMessage.query.filter_by(session_id=sess.id)
            .order_by(ChatMessage.id.desc())
            .limit(10)
            .all()
        )
        for m in reversed(prior):
            history_msgs.append({"role": m.role, "content": m.content})

    system_prompt = (
        "You are HṚDAYA AI, a warm, supportive human-like academic mentor. "
        "Avoid robotic phrasing, speak conversationally, and explain clearly. "
        + MODE_INSTRUCTIONS[mode]
    )
    if subject_name:
        system_prompt += f" Focus context on the subject: {subject_name}."

    answer, error = ask_ai(history_msgs + [{"role": "user", "content": q}], system=system_prompt)
    if error:
        return jsonify(error=error), 503

    if not sess:
        auto_title = (q[:72] + "...") if len(q) > 72 else q
        sess = ChatSession(user_id=u.id, title=auto_title, subject_id=subject_id)
        db.session.add(sess)
        db.session.flush()
    elif sess.title == "New Study Chat":
        sess.title = (q[:72] + "...") if len(q) > 72 else q

    user_msg = ChatMessage(session_id=sess.id, role="user", mode=mode, content=q)
    ai_msg = ChatMessage(session_id=sess.id, role="assistant", mode=mode, content=answer)
    sess.updated_at = datetime.utcnow()
    db.session.add_all([user_msg, ai_msg])
    db.session.commit()

    return jsonify(
        session_id=sess.id,
        session_title=sess.title,
        answer=answer,
        messages=[_serialize_msg(user_msg), _serialize_msg(ai_msg)],
    )


@assistant_bp.get("/api/assistant/sessions/<int:session_id>/pdf")
@jwt_required()
def download_session_pdf(session_id):
    u = current_user()
    if not u:
        return fail("User not found.", 401)
    s = owned(ChatSession, session_id)
    if not s:
        return fail("Chat session not found.", 404)
    msgs = ChatMessage.query.filter_by(session_id=s.id).order_by(ChatMessage.id.asc()).all()
    subj_name = subject_map_for(u.id).get(s.subject_id, "")
    pdf_bytes = build_assistant_pdf(u, s, msgs, subject_name=subj_name)
    return pdf_response(pdf_bytes, f"ai_study_chat_{s.id}.pdf")
