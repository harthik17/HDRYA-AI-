import json

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required

from ai_service import ask_ai
from extensions import db
from models import CareerPlan, Subject, UserProfile
from services.helpers import (
    current_user,
    fail,
    parse_json_block,
    pdf_response,
    safe_json_loads,
)
from services.pdf_service import build_career_pdf

career_bp = Blueprint("career", __name__)


def _get_or_create_plan(user_id):
    plan = CareerPlan.query.filter_by(user_id=user_id).first()
    if not plan:
        plan = CareerPlan(user_id=user_id)
        db.session.add(plan)
        db.session.commit()
    return plan


def _serialize_plan(plan):
    return {
        "target_role": plan.target_role or "",
        "interests": plan.interests or "",
        "skills": plan.skills or "",
        "career_paths": safe_json_loads(plan.career_paths_json, []),
        "roadmap": safe_json_loads(plan.roadmap_json, []),
        "skill_gaps": safe_json_loads(plan.skill_gaps_json, []),
        "projects": safe_json_loads(plan.projects_json, []),
        "certifications": safe_json_loads(plan.certifications_json, []),
        "interview_qa": safe_json_loads(plan.interview_qa_json, []),
        "recommendations": plan.recommendations or "",
        "resume_feedback": plan.resume_feedback or "",
        "updated_at": plan.updated_at.isoformat() if plan.updated_at else None,
    }


@career_bp.get("/api/career/plan")
@jwt_required()
def get_career_plan():
    u = current_user()
    if not u:
        return fail("User not found.", 401)
    plan = _get_or_create_plan(u.id)
    return jsonify(_serialize_plan(plan))


@career_bp.post("/api/career/recommend")
@jwt_required()
def career_recommend():
    u = current_user()
    if not u:
        return fail("User not found.", 401)
    d = request.get_json(silent=True) or {}
    prof = UserProfile.query.filter_by(user_id=u.id).first()
    subjects = Subject.query.filter_by(user_id=u.id).all()
    subj_list = ", ".join(s.name for s in subjects) or "General studies"
    course = (d.get("course") or (prof.course if prof else "") or "Undergraduate student").strip()
    goal = (d.get("goal") or "").strip()
    interests = (d.get("interests") or "").strip()
    skills = (d.get("skills") or "").strip()

    prompt = (
        f"Student course: {course}. Current subjects: {subj_list}. "
        f"Career goal / target role: {goal or 'Explore suitable tech and analytical roles'}. "
        f"Interests: {interests or 'Not specified'}. Current skills: {skills or 'Not specified'}.\n"
        "Return ONLY JSON with keys:\n"
        '- "career_paths": array of 3 objects {"role": string, "fit": string, "reason": string}\n'
        '- "roadmap": array of 4-5 objects {"title": string, "detail": string}\n'
        '- "skill_gaps": array of 3-4 objects {"skill": string, "readiness": integer 0-100, "action": string}\n'
        '- "projects": array of 3 objects {"title": string, "description": string}\n'
        '- "certifications": array of 3 objects {"name": string, "provider": string}\n'
        '- "recommendations": string with concise actionable next steps.'
    )
    answer, error = ask_ai(
        [{"role": "user", "content": prompt}],
        system="You are an academic and career advisor for university students. Return valid JSON only.",
    )
    if error:
        return jsonify(error=error), 503

    plan = _get_or_create_plan(u.id)
    plan.target_role = goal[:200]
    plan.interests = interests
    plan.skills = skills

    try:
        parsed = parse_json_block(answer)
        if isinstance(parsed, dict):
            plan.career_paths_json = json.dumps(parsed.get("career_paths") or [])
            plan.roadmap_json = json.dumps(parsed.get("roadmap") or [])
            plan.skill_gaps_json = json.dumps(parsed.get("skill_gaps") or [])
            plan.projects_json = json.dumps(parsed.get("projects") or [])
            plan.certifications_json = json.dumps(parsed.get("certifications") or [])
            plan.recommendations = str(parsed.get("recommendations") or answer)
            db.session.commit()
            return jsonify(_serialize_plan(plan))
    except (ValueError, TypeError):
        pass

    plan.recommendations = answer
    db.session.commit()
    return jsonify(_serialize_plan(plan))


@career_bp.post("/api/career/resume-review")
@jwt_required()
def resume_review():
    u = current_user()
    if not u:
        return fail("User not found.", 401)
    d = request.get_json(silent=True) or {}
    resume_text = (d.get("resume_text") or "").strip()
    target_role = (d.get("target_role") or "").strip()
    if not resume_text:
        return fail("resume_text is required.")
    answer, error = ask_ai(
        [
            {
                "role": "user",
                "content": (
                    f"Review this student resume for target role '{target_role or 'Software/Tech Intern'}' "
                    f"and give 4-5 specific improvements:\n\n{resume_text}"
                ),
            }
        ],
        system="You are a concise technical career coach reviewing student resumes.",
    )
    if error:
        return jsonify(error=error), 503

    plan = _get_or_create_plan(u.id)
    if target_role:
        plan.target_role = target_role[:200]
    plan.resume_feedback = answer
    db.session.commit()
    return jsonify(feedback=answer)


@career_bp.post("/api/career/interview-prep")
@jwt_required()
def interview_prep():
    u = current_user()
    if not u:
        return fail("User not found.", 401)
    d = request.get_json(silent=True) or {}
    plan = _get_or_create_plan(u.id)
    target_role = (d.get("target_role") or plan.target_role or "Software / IT Graduate").strip()
    skills = (d.get("skills") or plan.skills or "").strip()

    prompt = (
        f"Generate 6 interview preparation questions (4 Technical and 2 HR) for a student applying as '{target_role}'. "
        f"Student skills: {skills or 'General CS/IT'}.\n"
        'Return ONLY a JSON array of objects: {"category": "Technical"|"HR", "question": string, "tip": string}.'
    )
    answer, error = ask_ai(
        [{"role": "user", "content": prompt}],
        system="You are a technical interviewer and HR coach. Output valid JSON only.",
    )
    if error:
        return jsonify(error=error), 503

    qas = []
    try:
        parsed = parse_json_block(answer)
        if isinstance(parsed, dict) and isinstance(parsed.get("questions"), list):
            parsed = parsed["questions"]
        if isinstance(parsed, list):
            qas = [
                {
                    "category": str(item.get("category") or "Technical"),
                    "question": str(item.get("question") or "").strip(),
                    "tip": str(item.get("tip") or "").strip(),
                }
                for item in parsed
                if isinstance(item, dict) and item.get("question")
            ]
    except (ValueError, TypeError):
        qas = [{"category": "General", "question": f"Interview prep for {target_role}", "tip": answer[:600]}]

    plan.target_role = target_role[:200]
    plan.interview_qa_json = json.dumps(qas)
    db.session.commit()
    return jsonify(interview_qa=qas)


@career_bp.get("/api/career/pdf")
@jwt_required()
def download_career_pdf():
    u = current_user()
    if not u:
        return fail("User not found.", 401)
    plan = _get_or_create_plan(u.id)
    pdf_bytes = build_career_pdf(u, plan)
    return pdf_response(pdf_bytes, "career_guidance_plan.pdf")
