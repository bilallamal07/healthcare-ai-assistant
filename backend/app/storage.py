"""Local file storage + text extraction for uploaded documents.

Files are saved under STORAGE_ROOT/<case_id>/<doc_id><ext>. The stored name uses
the generated doc id (never the client filename) to avoid path traversal and
collisions; the original filename is kept only as metadata in the DB.
"""
import os
from pathlib import Path

STORAGE_ROOT = Path(os.environ.get("MEDASSIST_STORAGE", "storage"))

MAX_SIZE_BYTES = 50 * 1024 * 1024  # 50 MB per file

# extension -> category
DOCUMENT_EXTS = {".pdf", ".docx", ".txt"}
IMAGE_EXTS = {".dcm", ".jpg", ".jpeg", ".png"}
ALLOWED_EXTS = DOCUMENT_EXTS | IMAGE_EXTS


def category_for(ext: str) -> str | None:
    ext = ext.lower()
    if ext in DOCUMENT_EXTS:
        return "document"
    if ext in IMAGE_EXTS:
        return "image"
    return None


def save_file(case_id: str, doc_id: str, ext: str, data: bytes) -> str:
    """Write bytes to disk. Returns the path relative to STORAGE_ROOT."""
    case_dir = STORAGE_ROOT / case_id
    case_dir.mkdir(parents=True, exist_ok=True)
    dest = case_dir / f"{doc_id}{ext.lower()}"
    dest.write_bytes(data)
    return str(dest.relative_to(STORAGE_ROOT))


def extract_text(ext: str, data: bytes, path: Path) -> str | None:
    """Extract plain text from a document. Returns None on unsupported type or
    on any extraction failure (upload should never fail because parsing did)."""
    ext = ext.lower()
    try:
        if ext == ".txt":
            return data.decode("utf-8", errors="replace").strip() or None
        if ext == ".pdf":
            import fitz  # PyMuPDF

            with fitz.open(path) as doc:
                text = "\n".join(page.get_text() for page in doc)
            return text.strip() or None
        if ext == ".docx":
            from docx import Document

            doc = Document(str(path))
            text = "\n".join(p.text for p in doc.paragraphs)
            return text.strip() or None
    except Exception:
        return None
    return None
