"""Document/image upload endpoints (Step 2: Document & Image Upload)."""
import os
import uuid

import aiosqlite
from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile

from ..database import get_case_or_404, get_db, utc_now_iso
from ..models import DocumentOut
from ..storage import (
    ALLOWED_EXTS,
    MAX_SIZE_BYTES,
    STORAGE_ROOT,
    category_for,
    extract_text,
    save_file,
)

router = APIRouter(prefix="/cases/{case_id}/documents", tags=["documents"])


def _row_to_doc(row: aiosqlite.Row) -> DocumentOut:
    d = dict(row)
    return DocumentOut(
        id=d["id"],
        case_id=d["case_id"],
        filename=d["filename"],
        content_type=d["content_type"],
        size_bytes=d["size_bytes"],
        category=d["category"],
        has_text=bool(d["extracted_text"]),
        created_at=d["created_at"],
    )


@router.post("", response_model=DocumentOut, status_code=201)
async def upload_document(
    case_id: str,
    file: UploadFile = File(...),
    db: aiosqlite.Connection = Depends(get_db),
) -> DocumentOut:
    await get_case_or_404(db, case_id)

    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in ALLOWED_EXTS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext or file.filename}'. "
            "Allowed: PDF, DOCX, TXT, DICOM (.dcm), JPG, PNG.",
        )

    data = await file.read()
    if len(data) == 0:
        raise HTTPException(status_code=400, detail="Empty file.")
    if len(data) > MAX_SIZE_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"File too large (max {MAX_SIZE_BYTES // (1024 * 1024)} MB).",
        )

    category = category_for(ext)
    assert category is not None  # guaranteed by ALLOWED_EXTS check above

    doc_id = str(uuid.uuid4())
    rel_path = save_file(case_id, doc_id, ext, data)

    text = None
    if category == "document":
        text = extract_text(ext, data, STORAGE_ROOT / rel_path)

    now = utc_now_iso()
    await db.execute(
        "INSERT INTO documents (id, case_id, filename, stored_path, content_type, "
        "size_bytes, category, extracted_text, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (doc_id, case_id, file.filename, rel_path, file.content_type,
         len(data), category, text, now),
    )
    await db.commit()

    cur = await db.execute("SELECT * FROM documents WHERE id = ?", (doc_id,))
    return _row_to_doc(await cur.fetchone())


@router.get("", response_model=list[DocumentOut])
async def list_documents(
    case_id: str, db: aiosqlite.Connection = Depends(get_db)
) -> list[DocumentOut]:
    await get_case_or_404(db, case_id)
    cur = await db.execute(
        "SELECT * FROM documents WHERE case_id = ? ORDER BY created_at DESC",
        (case_id,),
    )
    rows = await cur.fetchall()
    return [_row_to_doc(r) for r in rows]


@router.delete("/{doc_id}", status_code=204)
async def delete_document(
    case_id: str, doc_id: str, db: aiosqlite.Connection = Depends(get_db)
) -> Response:
    await get_case_or_404(db, case_id)

    cur = await db.execute(
        "SELECT stored_path FROM documents WHERE id = ? AND case_id = ?",
        (doc_id, case_id),
    )
    row = await cur.fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Document not found")

    # Remove the DB row; FK cascade (foreign_keys=ON) removes this document's findings.
    await db.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
    await db.commit()

    # Remove the file from disk, plus any derived DICOM->PNG render.
    file_path = STORAGE_ROOT / row["stored_path"]
    file_path.unlink(missing_ok=True)
    file_path.with_name(file_path.name + ".png").unlink(missing_ok=True)

    return Response(status_code=204)
