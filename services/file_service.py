import os
import uuid
import xml.etree.ElementTree as ET
import zipfile

from pypdf import PdfReader
from werkzeug.utils import secure_filename

ALLOWED_EXTENSIONS = {"pdf", "txt", "md", "csv", "json", "docx"}


def is_allowed_file(filename: str) -> bool:
    if not filename or "." not in filename:
        return False
    ext = filename.rsplit(".", 1)[1].lower()
    return ext in ALLOWED_EXTENSIONS


def save_uploaded_file(file_storage, upload_folder: str, user_id: int):
    """Save an uploaded document safely and return (original_name, rel_path, mime_type, size_bytes)."""
    original_name = secure_filename(file_storage.filename or "") or "document"
    ext = original_name.rsplit(".", 1)[1].lower() if "." in original_name else ""
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError(
            "Unsupported file type. Allowed formats: PDF, TXT, MD, CSV, JSON, DOCX."
        )

    user_dir = os.path.join(upload_folder, f"user_{user_id}")
    os.makedirs(user_dir, exist_ok=True)
    stored_name = f"{uuid.uuid4().hex}.{ext}"
    abs_path = os.path.join(user_dir, stored_name)
    file_storage.save(abs_path)
    size_bytes = os.path.getsize(abs_path)
    rel_path = os.path.join(f"user_{user_id}", stored_name)
    mime_type = file_storage.mimetype or (
        "application/pdf" if ext == "pdf" else "application/octet-stream"
    )
    return original_name, rel_path, mime_type, size_bytes


def resolve_upload_path(upload_folder: str, stored_rel_path: str):
    """Resolve stored relative path safely within upload_folder."""
    if not stored_rel_path:
        return None
    root = os.path.abspath(upload_folder)
    target = os.path.abspath(os.path.join(root, stored_rel_path))
    if not target.startswith(root + os.sep):
        return None
    return target if os.path.isfile(target) else None


def delete_uploaded_file(upload_folder: str, stored_rel_path: str):
    target = resolve_upload_path(upload_folder, stored_rel_path)
    if target:
        try:
            os.remove(target)
        except OSError:
            pass


def extract_text_from_file(abs_path: str, file_name: str, max_chars: int = 18000) -> str:
    """Extract readable text from supported uploaded study documents."""
    ext = file_name.rsplit(".", 1)[1].lower() if "." in file_name else ""
    if ext == "pdf":
        reader = PdfReader(abs_path)
        chunks = []
        for page in reader.pages[:25]:
            txt = page.extract_text() or ""
            if txt.strip():
                chunks.append(txt.strip())
            if sum(len(c) for c in chunks) >= max_chars:
                break
        return "\n\n".join(chunks)[:max_chars]

    if ext in {"txt", "md", "csv", "json"}:
        with open(abs_path, "r", encoding="utf-8", errors="ignore") as f:
            return f.read(max_chars)

    if ext == "docx":
        with zipfile.ZipFile(abs_path) as zf:
            if "word/document.xml" not in zf.namelist():
                return ""
            xml_bytes = zf.read("word/document.xml")
        root = ET.fromstring(xml_bytes)
        texts = [elem.text for elem in root.iter() if elem.tag.endswith("}t") and elem.text]
        return " ".join(texts)[:max_chars]

    return ""
