"""Report generation & persistence (Step 5)."""
import aiosqlite
from fastapi import APIRouter, Depends, HTTPException

from .. import ai
from ..context import build_case_context
from ..database import get_case_or_404, get_db, utc_now_iso
from ..models import ReportOut, ReportUpdate

router = APIRouter(prefix="/cases/{case_id}/report", tags=["reports"])


async def _upsert(db: aiosqlite.Connection, case_id: str, content: str) -> ReportOut:
    now = utc_now_iso()
    await db.execute(
        "INSERT INTO reports (case_id, content, updated_at) VALUES (?, ?, ?) "
        "ON CONFLICT(case_id) DO UPDATE SET content = excluded.content, "
        "updated_at = excluded.updated_at",
        (case_id, content, now),
    )
    await db.commit()
    return ReportOut(case_id=case_id, content=content, updated_at=now)


@router.get("", response_model=ReportOut)
async def get_report(
    case_id: str, db: aiosqlite.Connection = Depends(get_db)
) -> ReportOut:
    await get_case_or_404(db, case_id)
    row = await (
        await db.execute("SELECT * FROM reports WHERE case_id = ?", (case_id,))
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="No report yet")
    return ReportOut(**dict(row))


@router.post("/generate", response_model=ReportOut)
async def generate_report(
    case_id: str, db: aiosqlite.Connection = Depends(get_db)
) -> ReportOut:
    case = await get_case_or_404(db, case_id)
    context = await build_case_context(db, case)
    try:
        content = ai.generate_report(context)
    except Exception as e:  # model unreachable — no stack trace to client
        raise HTTPException(
            status_code=502, detail=f"Report generation failed: {type(e).__name__}"
        ) from e
    if not content.strip():
        raise HTTPException(status_code=502, detail="Model returned an empty report.")
    return await _upsert(db, case_id, content)


@router.put("", response_model=ReportOut)
async def save_report(
    case_id: str, payload: ReportUpdate, db: aiosqlite.Connection = Depends(get_db)
) -> ReportOut:
    await get_case_or_404(db, case_id)
    return await _upsert(db, case_id, payload.content)
