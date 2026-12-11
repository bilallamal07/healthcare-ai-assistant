"""Case CRUD endpoints (Step 1: Case Creation & Patient Intake)."""
import shutil
import uuid

import aiosqlite
from fastapi import APIRouter, Depends, Response

from ..database import get_case_or_404, get_db, utc_now_iso
from ..models import CaseCreate, CaseOut, CaseUpdate
from ..storage import STORAGE_ROOT

router = APIRouter(prefix="/cases", tags=["cases"])


def _row_to_case(row: aiosqlite.Row) -> CaseOut:
    return CaseOut(**dict(row))


@router.post("", response_model=CaseOut, status_code=201)
async def create_case(
    payload: CaseCreate, db: aiosqlite.Connection = Depends(get_db)
) -> CaseOut:
    case_id = str(uuid.uuid4())
    now = utc_now_iso()
    await db.execute(
        "INSERT INTO cases (id, title, age, gender, brief_history, created_at, updated_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (case_id, payload.title, payload.age, payload.gender.value,
         payload.brief_history, now, now),
    )
    await db.commit()
    return _row_to_case(await get_case_or_404(db, case_id))


@router.get("", response_model=list[CaseOut])
async def list_cases(db: aiosqlite.Connection = Depends(get_db)) -> list[CaseOut]:
    cur = await db.execute("SELECT * FROM cases ORDER BY created_at DESC")
    rows = await cur.fetchall()
    return [_row_to_case(r) for r in rows]


@router.get("/{case_id}", response_model=CaseOut)
async def get_case(
    case_id: str, db: aiosqlite.Connection = Depends(get_db)
) -> CaseOut:
    return _row_to_case(await get_case_or_404(db, case_id))


@router.patch("/{case_id}", response_model=CaseOut)
async def update_case(
    case_id: str, payload: CaseUpdate, db: aiosqlite.Connection = Depends(get_db)
) -> CaseOut:
    await get_case_or_404(db, case_id)

    # Only fields the client actually sent; mode="json" turns the Gender enum
    # into its string value for storage.
    updates = payload.model_dump(exclude_unset=True, mode="json")
    if updates:
        updates["updated_at"] = utc_now_iso()
        # Column names come from our own fixed schema (not user input), values
        # are parameterized — no injection surface.
        set_clause = ", ".join(f"{col} = ?" for col in updates)
        values = list(updates.values()) + [case_id]
        await db.execute(f"UPDATE cases SET {set_clause} WHERE id = ?", values)
        await db.commit()

    return _row_to_case(await get_case_or_404(db, case_id))


@router.delete("/{case_id}", status_code=204)
async def delete_case(
    case_id: str, db: aiosqlite.Connection = Depends(get_db)
) -> Response:
    await get_case_or_404(db, case_id)
    # FK cascade (foreign_keys=ON in get_db) removes documents, findings,
    # messages, and the report row for this case.
    await db.execute("DELETE FROM cases WHERE id = ?", (case_id,))
    await db.commit()
    # Remove the case's uploaded files from disk.
    case_dir = STORAGE_ROOT / case_id
    if case_dir.exists():
        shutil.rmtree(case_dir, ignore_errors=True)
    return Response(status_code=204)
