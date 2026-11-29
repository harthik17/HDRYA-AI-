import json

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required

from ai_service import ask_ai
from extensions import db
from models import QuizAttempt, QuizQuestion
from services.helpers import current_user, fail, owned, parse_json_block

quizzes_bp = Blueprint("quizzes", __name__)


def _parse_quiz_questions(raw_text: str):
    try:
        parsed = parse_json_block(raw_text)
        items = parsed.get("questions", parsed) if isinstance(parsed, dict) else parsed
        if isinstance(items, list):
            out = []
            for item in items:
                if not isinstance(item, dict):
                    continue
                q_text = str(item.get("question") or "").strip()
                opts = item.get("options") or []
                if q_text and isinstance(opts, list) and len(opts) >= 2:
                    opts = [str(o).strip() for o in opts[:4]]
                    while len(opts) < 4:
                        opts.append("None of the above")
                    try:
                        ci = int(item.get("correct_index", 0))
                    except (TypeError, ValueError):
                        ci = 0
                    ci = max(0, min(3, ci))
                    out.append({"question": q_text, "options": opts, "correct_index": ci})
            if out:
                return out
    except (ValueError, TypeError):
        pass
    return []


def _format_quiz_text(questions):
    lines = []
    letters = ["A", "B", "C", "D"]
    for idx, q in enumerate(questions, 1):
        lines.append(f"{idx}. {q['question']}")
        for oi, opt in enumerate(q["options"]):
            lines.append(f"   {letters[oi]}) {opt}")
        lines.append(f"   Answer: {letters[q['correct_index']]}")
    return "\n".join(lines)


def serialize_question(q):
    try:
        opts = json.loads(q.options_json)
    except (ValueError, TypeError):
        opts = []
    return {
        "id": q.id,
        "topic": q.topic,
        "question": q.question,
        "options": opts,
        "correct_index": q.correct_index,
        "created_at": q.created_at.isoformat() if q.created_at else None,
    }


def _validate_question_payload(d):
    q_text = str(d.get("question") or "").strip()
    if not q_text:
        return None, "question is required."
    opts = d.get("options")
    if not isinstance(opts, list) or len(opts) != 4:
        return None, "options must be a list of 4 choices."
    cleaned_opts = [str(o or "").strip() for o in opts]
    if any(not o for o in cleaned_opts):
        return None, "All 4 options must be non-empty."
    ci = d.get("correct_index", 0)
    if isinstance(ci, bool) or not isinstance(ci, int) or ci < 0 or ci > 3:
        return None, "correct_index must be an integer between 0 and 3."
    topic = str(d.get("topic") or "General").strip()[:160] or "General"
    return {
        "topic": topic,
        "question": q_text,
        "options_json": json.dumps(cleaned_opts),
        "correct_index": ci,
    }, None


@quizzes_bp.get("/api/quizzes/questions")
@jwt_required()
def list_quiz_questions():
    u = current_user()
    if not u:
        return fail("User not found.", 401)
    rows = QuizQuestion.query.filter_by(user_id=u.id).order_by(QuizQuestion.id.desc()).all()
    return jsonify([serialize_question(q) for q in rows])


@quizzes_bp.post("/api/quizzes/questions")
@jwt_required()
def create_quiz_question():
    u = current_user()
    if not u:
        return fail("User not found.", 401)
    d = request.get_json(silent=True) or {}
    payload, err = _validate_question_payload(d)
    if err:
        return fail(err)
    q = QuizQuestion(user_id=u.id, **payload)
    db.session.add(q)
    db.session.commit()
    return jsonify(serialize_question(q)), 201


@quizzes_bp.post("/api/quizzes/import")
@jwt_required()
def import_quiz_questions():
    u = current_user()
    if not u:
        return fail("User not found.", 401)
    d = request.get_json(silent=True) or {}
    raw_items = d.get("questions")
    default_topic = str(d.get("topic") or "Imported").strip()[:160] or "Imported"
    if raw_items is None and isinstance(d.get("text"), str):
        raw_items = _parse_quiz_questions(d["text"])
    if not isinstance(raw_items, list) or not raw_items:
        return fail("Provide a non-empty list of questions to import.")
    created = []
    for item in raw_items:
        if not isinstance(item, dict):
            continue
        item_copy = dict(item)
        item_copy.setdefault("topic", default_topic)
        payload, err = _validate_question_payload(item_copy)
        if err:
            return fail(err)
        q = QuizQuestion(user_id=u.id, **payload)
        db.session.add(q)
        created.append(q)
    if not created:
        return fail("No valid questions found to import.")
    db.session.commit()
    return jsonify(imported=len(created), questions=[serialize_question(q) for q in created]), 201


@quizzes_bp.delete("/api/quizzes/questions/<int:item_id>")
@jwt_required()
def delete_quiz_question(item_id):
    q = owned(QuizQuestion, item_id)
    if not q:
        return fail("Record not found.", 404)
    db.session.delete(q)
    db.session.commit()
    return jsonify(message="Deleted")


@quizzes_bp.post("/api/quizzes/submit")
@jwt_required()
def submit_quiz():
    u = current_user()
    if not u:
        return fail("User not found.", 401)
    d = request.get_json(silent=True) or {}
    answers = d.get("answers")
    if not isinstance(answers, list) or not answers:
        return fail("answers must be a non-empty list.")
    results = []
    correct_count = 0
    for ans in answers:
        if not isinstance(ans, dict):
            continue
        qid = ans.get("question_id")
        sel = ans.get("selected_index")
        if not isinstance(qid, int) or isinstance(qid, bool):
            continue
        q = owned(QuizQuestion, qid)
        if not q:
            return fail(f"Question {qid} not found.", 404)
        is_correct = isinstance(sel, int) and not isinstance(sel, bool) and sel == q.correct_index
        if is_correct:
            correct_count += 1
        results.append(
            {
                "question_id": q.id,
                "selected_index": sel,
                "correct_index": q.correct_index,
                "is_correct": is_correct,
            }
        )
    if not results:
        return fail("No valid answers submitted.")
    total = len(results)
    score = round((correct_count * 100) / total)
    topic = str(d.get("topic") or "Mixed Quiz").strip()[:160] or "Mixed Quiz"
    attempt = QuizAttempt(
        user_id=u.id,
        topic=topic,
        total_questions=total,
        correct_count=correct_count,
        score_percent=score,
    )
    db.session.add(attempt)
    db.session.commit()
    return (
        jsonify(
            attempt={
                "id": attempt.id,
                "topic": attempt.topic,
                "total_questions": attempt.total_questions,
                "correct_count": attempt.correct_count,
                "score_percent": attempt.score_percent,
                "created_at": attempt.created_at.isoformat() if attempt.created_at else None,
            },
            results=results,
        ),
        201,
    )


@quizzes_bp.get("/api/quizzes/attempts")
@jwt_required()
def list_quiz_attempts():
    u = current_user()
    if not u:
        return fail("User not found.", 401)
    rows = QuizAttempt.query.filter_by(user_id=u.id).order_by(QuizAttempt.id.desc()).all()
    return jsonify(
        [
            {
                "id": a.id,
                "topic": a.topic,
                "total_questions": a.total_questions,
                "correct_count": a.correct_count,
                "score_percent": a.score_percent,
                "created_at": a.created_at.isoformat() if a.created_at else None,
            }
            for a in rows
        ]
    )


@quizzes_bp.post("/api/quiz/generate")
@jwt_required()
def generate_quiz():
    u = current_user()
    if not u:
        return fail("User not found.", 401)
    d = request.get_json(silent=True) or {}
    topic = (d.get("topic") or "").strip()
    if not topic:
        return fail("topic is required.")
    answer, error = ask_ai(
        [
            {
                "role": "user",
                "content": (
                    f"Create 5 multiple-choice questions about {topic}. "
                    "Return ONLY a JSON array where each object has: "
                    '{"question": string, "options": [4 strings], "correct_index": integer 0-3}.'
                ),
            }
        ]
    )
    if error:
        return jsonify(error=error), 503
    parsed = _parse_quiz_questions(answer)
    saved = []
    if d.get("save") and parsed:
        for item in parsed:
            q = QuizQuestion(
                user_id=u.id,
                topic=topic[:160],
                question=item["question"],
                options_json=json.dumps(item["options"]),
                correct_index=item["correct_index"],
            )
            db.session.add(q)
            saved.append(q)
        db.session.commit()
    formatted = _format_quiz_text(parsed) if parsed else answer
    return jsonify(
        topic=topic,
        quiz=formatted,
        questions=[serialize_question(q) for q in saved] if saved else parsed,
    )
