"""AI analysis endpoints (Step 3): document/image -> structured findings."""
import os
import uuid

import aiosqlite
from fastapi import APIRouter, Depends, HTTPException

from .. import ai
from ..database import get_case_or_404, get_db, utc_now_iso
from ..imaging import dicom_to_png
from ..models import AnalysisResult, FindingOut
from ..storage import STORAGE_ROOT

router = APIRouter(prefix="/cases/{case_id}", tags=["analysis"])


def _finding_row(r: aiosqlite.Row) -> FindingOut:
    d = dict(r)
    return FindingOut(
        id=d["id"],
        case_id=d["case_id"],
        document_id=d["document_id"],
        title=d["title"],
        detail=d["detail"],
        confidence=d["confidence"],
        is_critical=bool(d["is_critical"]),
        created_at=d["created_at"],
    )


def _patient_context(case: aiosqlite.Row) -> str:
    c = dict(case)
    parts = []
    if c.get("age") is not None:
        parts.append(f"age {c['age']}")
    if c.get("gender") and c["gender"] != "unspecified":
        parts.append(c["gender"])
    if c.get("brief_history"):
        parts.append(f"history: {c['brief_history']}")
    return ", ".join(parts)


@router.post("/documents/{doc_id}/analyze", response_model=AnalysisResult)
async def analyze_document(
    case_id: str, doc_id: str, db: aiosqlite.Connection = Depends(get_db)
) -> AnalysisResult:
    case = await get_case_or_404(db, case_id)

    doc = await (
        await db.execute(
            "SELECT * FROM documents WHERE id = ? AND case_id = ?", (doc_id, case_id)
        )
    ).fetchone()
    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found")

    doc = dict(doc)
    ctx = _patient_context(case)

    try:
        if doc["category"] == "document":
            if not doc["extracted_text"]:
                raise HTTPException(
                    status_code=400,
                    detail="No extracted text to analyze for this document.",
                )
            result = ai.analyze_text(doc["extracted_text"], ctx)
        else:  # image
            abs_path = os.path.abspath(os.path.join(STORAGE_ROOT, doc["stored_path"]))
            if abs_path.lower().endswith(".dcm"):
                png_path = abs_path + ".png"
                dicom_to_png(abs_path, png_path)
                abs_path = png_path
            result = ai.analyze_image(abs_path, ctx)
    except HTTPException:
        raise
    except Exception as e:  # model unreachable / parse failure — no stack trace out
        raise HTTPException(
            status_code=502, detail=f"AI analysis failed: {type(e).__name__}"
        ) from e

    # Re-analysis is idempotent: replace this document's prior findings.
    await db.execute("DELETE FROM findings WHERE document_id = ?", (doc_id,))
    now = utc_now_iso()
    out: list[FindingOut] = []
    for f in result["findings"]:
        fid = str(uuid.uuid4())
        await db.execute(
            "INSERT INTO findings (id, case_id, document_id, title, detail, "
            "confidence, is_critical, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (fid, case_id, doc_id, f["title"], f["detail"], f["confidence"],
             1 if f["critical"] else 0, now),
        )
        out.append(
            FindingOut(
                id=fid, case_id=case_id, document_id=doc_id, title=f["title"],
                detail=f["detail"], confidence=f["confidence"],
                is_critical=f["critical"], created_at=now,
            )
        )
    await db.commit()
    return AnalysisResult(document_id=doc_id, summary=result["summary"], findings=out)


@router.get("/findings", response_model=list[FindingOut])
async def list_findings(
    case_id: str, db: aiosqlite.Connection = Depends(get_db)
) -> list[FindingOut]:
    await get_case_or_404(db, case_id)
    rows = await (
        await db.execute(
            "SELECT * FROM findings WHERE case_id = ? "
            "ORDER BY is_critical DESC, created_at DESC",
            (case_id,),
        )
    ).fetchall()
    return [_finding_row(r) for r in rows]
