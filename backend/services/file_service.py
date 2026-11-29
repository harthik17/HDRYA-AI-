import io
import os
import uuid
import xml.etree.ElementTree as ET
import zipfile

from flask import current_app, has_app_context
from pypdf import PdfReader
from werkzeug.utils import secure_filename

from firebase_service import get_storage_bucket

ALLOWED_EXTENSIONS = {"pdf", "txt", "md", "csv", "json", "docx"}
FB_PREFIX = "fb://"


def is_allowed_file(filename: str) -> bool:
    if not filename or "." not in filename:
        return False
    ext = filename.rsplit(".", 1)[1].lower()
    return ext in ALLOWED_EXTENSIONS


def _active_storage_bucket():
    if has_app_context() and not current_app.config.get("TESTING"):
        return get_storage_bucket(current_app.config)
    return None


def save_uploaded_file(file_storage, upload_folder: str, user_id: int):
    """Save an uploaded document to Firebase Storage (if configured) or local disk."""
    original_name = secure_filename(file_storage.filename or "") or "document"
    ext = original_name.rsplit(".", 1)[1].lower() if "." in original_name else ""
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError(
            "Unsupported file type. Allowed formats: PDF, TXT, MD, CSV, JSON, DOCX."
        )

    stored_name = f"{uuid.uuid4().hex}.{ext}"
    mime_type = file_storage.mimetype or (
        "application/pdf" if ext == "pdf" else "application/octet-stream"
    )
    raw_bytes = file_storage.read()
    size_bytes = len(raw_bytes)

    bucket = _active_storage_bucket()
    if bucket is not None:
        blob_path = f"uploads/user_{user_id}/{stored_name}"
        try:
            blob = bucket.blob(blob_path)
            blob.upload_from_string(raw_bytes, content_type=mime_type)
            return original_name, f"{FB_PREFIX}{blob_path}", mime_type, size_bytes
        except Exception:
            # Fall back cleanly to local/tmp storage if Firebase Storage bucket is not provisioned yet.
            pass

    user_dir = os.path.join(upload_folder, f"user_{user_id}")
    os.makedirs(user_dir, exist_ok=True)
    abs_path = os.path.join(user_dir, stored_name)
    with open(abs_path, "wb") as f:
        f.write(raw_bytes)
    rel_path = os.path.join(f"user_{user_id}", stored_name)
    return original_name, rel_path, mime_type, size_bytes


def resolve_upload_path(upload_folder: str, stored_rel_path: str):
    """Resolve stored relative local path safely within upload_folder."""
    if not stored_rel_path or stored_rel_path.startswith(FB_PREFIX):
        return None
    root = os.path.abspath(upload_folder)
    target = os.path.abspath(os.path.join(root, stored_rel_path))
    if not target.startswith(root + os.sep):
        return None
    return target if os.path.isfile(target) else None


def read_uploaded_bytes(upload_folder: str, stored_rel_path: str):
    """Read uploaded bytes from Firebase Storage or local disk."""
    if not stored_rel_path:
        return None
    if stored_rel_path.startswith(FB_PREFIX):
        bucket = _active_storage_bucket()
        if bucket is None:
            return None
        blob_path = stored_rel_path[len(FB_PREFIX) :]
        blob = bucket.blob(blob_path)
        if not blob.exists():
            return None
        return blob.download_as_bytes()

    abs_path = resolve_upload_path(upload_folder, stored_rel_path)
    if not abs_path:
        return None
    with open(abs_path, "rb") as f:
        return f.read()


def delete_uploaded_file(upload_folder: str, stored_rel_path: str):
    if not stored_rel_path:
        return
    if stored_rel_path.startswith(FB_PREFIX):
        bucket = _active_storage_bucket()
        if bucket is not None:
            try:
                bucket.blob(stored_rel_path[len(FB_PREFIX) :]).delete()
            except Exception:
                pass
        return
    target = resolve_upload_path(upload_folder, stored_rel_path)
    if target:
        try:
            os.remove(target)
        except OSError:
            pass


def extract_text_from_bytes(raw_bytes: bytes, file_name: str, max_chars: int = 18000) -> str:
    """Extract readable text from uploaded study document bytes."""
    ext = file_name.rsplit(".", 1)[1].lower() if "." in file_name else ""
    if ext == "pdf":
        reader = PdfReader(io.BytesIO(raw_bytes))
        chunks = []
        for page in reader.pages[:25]:
            txt = page.extract_text() or ""
            if txt.strip():
                chunks.append(txt.strip())
            if sum(len(c) for c in chunks) >= max_chars:
                break
        return "\n\n".join(chunks)[:max_chars]

    if ext in {"txt", "md", "csv", "json"}:
        return raw_bytes.decode("utf-8", errors="ignore")[:max_chars]

    if ext == "docx":
        with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
            if "word/document.xml" not in zf.namelist():
                return ""
            xml_bytes = zf.read("word/document.xml")
        root = ET.fromstring(xml_bytes)
        texts = [elem.text for elem in root.iter() if elem.tag.endswith("}t") and elem.text]
        return " ".join(texts)[:max_chars]

    return ""


def extract_text_from_file(abs_path: str, file_name: str, max_chars: int = 18000) -> str:
    """Extract readable text from a local file path."""
    with open(abs_path, "rb") as f:
        return extract_text_from_bytes(f.read(), file_name, max_chars=max_chars)
