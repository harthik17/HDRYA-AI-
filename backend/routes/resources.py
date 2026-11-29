import io

from flask import Blueprint, current_app, jsonify, request, send_file
from flask_jwt_extended import jwt_required

from ai_service import ask_ai
from extensions import db
from models import Resource, Subject
from services.file_service import (
    delete_uploaded_file,
    extract_text_from_bytes,
    read_uploaded_bytes,
    save_uploaded_file,
)
from services.helpers import current_user, fail, owned, pdf_response, subject_map_for
from services.pdf_service import build_resource_summary_pdf

resources_bp = Blueprint("resources", __name__)


def _serialize_resource(r, subj_map):
    return {
        "id": r.id,
        "title": r.title,
        "subject_id": r.subject_id,
        "subject_name": subj_map.get(r.subject_id, ""),
        "category": r.category or "General",
        "url": r.url or "",
        "kind": r.kind or "Link",
        "file_name": r.file_name or "",
        "mime_type": r.mime_type or "",
        "file_size": r.file_size or 0,
        "has_file": bool(r.stored_path),
        "ai_summary": r.ai_summary or "",
        "created_at": r.created_at.isoformat() if r.created_at else None,
    }


@resources_bp.get("/api/resources")
@jwt_required()
def list_resources():
    u = current_user()
    if not u:
        return fail("User not found.", 401)
    q = Resource.query.filter_by(user_id=u.id)
    sid = request.args.get("subject_id")
    if sid and sid.isdigit():
        q = q.filter_by(subject_id=int(sid))
    search = (request.args.get("q") or "").strip().lower()
    rows = q.order_by(Resource.id.desc()).all()
    if search:
        rows = [
            r
            for r in rows
            if search in (r.title or "").lower()
            or search in (r.category or "").lower()
            or search in (r.kind or "").lower()
            or search in (r.file_name or "").lower()
        ]
    subj_map = subject_map_for(u.id)
    return jsonify([_serialize_resource(r, subj_map) for r in rows])


@resources_bp.post("/api/resources")
@jwt_required()
def create_resource():
    u = current_user()
    if not u:
        return fail("User not found.", 401)

    if request.content_type and "multipart/form-data" in request.content_type:
        uploaded = request.files.get("file")
        if not uploaded or not uploaded.filename:
            return fail("Select a file to upload.")
        title = (request.form.get("title") or uploaded.filename).strip()[:240]
        category = (request.form.get("category") or "General").strip()[:100] or "General"
        sid_raw = request.form.get("subject_id")
        sid = None
        if sid_raw and sid_raw.isdigit():
            sid = int(sid_raw)
            if not owned(Subject, sid):
                return fail("Subject not found.", 404)
            subj = owned(Subject, sid)
            if category == "General" and subj:
                category = subj.name[:100]
        try:
            orig_name, rel_path, mime_type, size_bytes = save_uploaded_file(
                uploaded, current_app.config["UPLOAD_FOLDER"], u.id
            )
        except ValueError as exc:
            return fail(str(exc))

        ext = orig_name.rsplit(".", 1)[1].upper() if "." in orig_name else "FILE"
        kind = "PDF" if ext == "PDF" else "Document"
        r = Resource(
            user_id=u.id,
            subject_id=sid,
            title=title,
            category=category,
            kind=kind,
            url="",
            file_name=orig_name,
            stored_path=rel_path,
            mime_type=mime_type,
            file_size=size_bytes,
        )
        db.session.add(r)
        db.session.commit()
        return jsonify(_serialize_resource(r, subject_map_for(u.id))), 201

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

    r = Resource(
        user_id=u.id,
        subject_id=sid,
        title=title[:240],
        category=str(d.get("category") or "General").strip()[:100] or "General",
        url=str(d.get("url") or "").strip()[:1000],
        kind=str(d.get("kind") or "Link").strip()[:40] or "Link",
    )
    db.session.add(r)
    db.session.commit()
    return jsonify(_serialize_resource(r, subject_map_for(u.id))), 201


@resources_bp.patch("/api/resources/<int:item_id>")
@jwt_required()
def update_resource(item_id):
    u = current_user()
    if not u:
        return fail("User not found.", 401)
    r = owned(Resource, item_id)
    if not r:
        return fail("Record not found.", 404)
    d = request.get_json(silent=True) or {}
    if "title" in d:
        title = str(d.get("title") or "").strip()
        if not title:
            return fail("title cannot be empty.")
        r.title = title[:240]
    if "category" in d:
        r.category = str(d.get("category") or "General").strip()[:100] or "General"
    if "url" in d:
        r.url = str(d.get("url") or "").strip()[:1000]
    if "kind" in d:
        r.kind = str(d.get("kind") or "Link").strip()[:40] or "Link"
    if "subject_id" in d:
        sid = d.get("subject_id")
        if sid in ("", None):
            r.subject_id = None
        else:
            try:
                sid_int = int(sid)
            except (TypeError, ValueError):
                return fail("subject_id must be an integer.")
            if not owned(Subject, sid_int):
                return fail("Subject not found.", 404)
            r.subject_id = sid_int
    db.session.commit()
    return jsonify(_serialize_resource(r, subject_map_for(u.id)))


@resources_bp.delete("/api/resources/<int:item_id>")
@jwt_required()
def delete_resource(item_id):
    r = owned(Resource, item_id)
    if not r:
        return fail("Record not found.", 404)
    if r.stored_path:
        delete_uploaded_file(current_app.config["UPLOAD_FOLDER"], r.stored_path)
    db.session.delete(r)
    db.session.commit()
    return jsonify(message="Deleted")


@resources_bp.get("/api/resources/<int:item_id>/file")
@jwt_required()
def serve_resource_file(item_id):
    r = owned(Resource, item_id)
    if not r:
        return fail("Record not found.", 404)
    if not r.stored_path:
        return fail("No uploaded file attached to this resource.", 404)
    raw_bytes = read_uploaded_bytes(current_app.config["UPLOAD_FOLDER"], r.stored_path)
    if raw_bytes is None:
        return fail("Uploaded file not found in storage.", 404)
    as_attachment = request.args.get("download") == "1"
    return send_file(
        io.BytesIO(raw_bytes),
        mimetype=r.mime_type or "application/octet-stream",
        as_attachment=as_attachment,
        download_name=r.file_name or f"resource_{r.id}",
    )


@resources_bp.post("/api/resources/<int:item_id>/summarize")
@jwt_required()
def summarize_resource(item_id):
    u = current_user()
    if not u:
        return fail("User not found.", 401)
    r = owned(Resource, item_id)
    if not r:
        return fail("Record not found.", 404)

    extracted = ""
    if r.stored_path:
        raw_bytes = read_uploaded_bytes(current_app.config["UPLOAD_FOLDER"], r.stored_path)
        if raw_bytes is not None:
            try:
                extracted = extract_text_from_bytes(raw_bytes, r.file_name or "")
            except Exception:
                extracted = ""

    if extracted.strip():
        prompt = (
            f"Summarize the following uploaded study document titled '{r.title}'. "
            "Provide an overview, key concepts, and main takeaways for exam revision:\n\n"
            f"{extracted[:14000]}"
        )
    else:
        prompt = (
            f"Create a concise study guide and overview for the learning resource titled '{r.title}' "
            f"(Category: {r.category}, Kind: {r.kind}, URL: {r.url or 'N/A'}). "
            "Highlight what key concepts a student should focus on."
        )

    ans, err = ask_ai([{"role": "user", "content": prompt}])
    if err:
        return jsonify(error=err), 503

    r.ai_summary = ans
    db.session.commit()
    return jsonify(_serialize_resource(r, subject_map_for(u.id)))


@resources_bp.get("/api/resources/<int:item_id>/summary/pdf")
@jwt_required()
def download_resource_summary_pdf(item_id):
    u = current_user()
    if not u:
        return fail("User not found.", 401)
    r = owned(Resource, item_id)
    if not r:
        return fail("Record not found.", 404)
    subj_name = subject_map_for(u.id).get(r.subject_id, "")
    pdf_bytes = build_resource_summary_pdf(u, r, subject_name=subj_name)
    return pdf_response(pdf_bytes, f"resource_summary_{r.id}.pdf")
