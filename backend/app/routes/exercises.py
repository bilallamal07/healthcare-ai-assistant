"""Home exercise plan: MedGemma prescribes areas/dose, the catalog supplies exercises."""
import json

import aiosqlite
from fastapi import APIRouter, Depends, HTTPException

from .. import ai, exercises
from ..context import build_case_context
from ..database import get_case_or_404, get_db, utc_now_iso
from ..models import ExerciseOut, ExercisePlanOut

router = APIRouter(prefix="/cases/{case_id}/exercise-plan", tags=["exercises"])


async def _plan_context(db: aiosqlite.Connection, case: aiosqlite.Row) -> str:
    """Case context plus the saved report — the report carries the diagnosis
    the plan should be built around."""
    context = await build_case_context(db, case)
    row = await (
        await db.execute("SELECT content FROM reports WHERE case_id = ?", (case["id"],))
    ).fetchone()
    if row is not None:
        context += f"\n\nCLINICAL REPORT:\n{row['content']}"
    return context


def _to_out(case_id: str, stored: dict, updated_at: str) -> ExercisePlanOut:
    by_id = exercises.catalog_by_id()
    chosen = [by_id[i] for i in stored.get("exercise_ids", []) if i in by_id]
    return ExercisePlanOut(
        case_id=case_id,
        exercises=[ExerciseOut(**e) for e in chosen],
        updated_at=updated_at,
        **{k: stored[k] for k in exercises.PLAN_FIELDS},
    )


@router.get("", response_model=ExercisePlanOut)
async def get_plan(
    case_id: str, db: aiosqlite.Connection = Depends(get_db)
) -> ExercisePlanOut:
    await get_case_or_404(db, case_id)
    row = await (
        await db.execute("SELECT * FROM exercise_plans WHERE case_id = ?", (case_id,))
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="No exercise plan yet")
    return _to_out(case_id, json.loads(row["content"]), row["updated_at"])


@router.post("/generate", response_model=ExercisePlanOut)
async def generate_plan(
    case_id: str, db: aiosqlite.Connection = Depends(get_db)
) -> ExercisePlanOut:
    case = await get_case_or_404(db, case_id)
    try:
        catalog = exercises.load_catalog()
    except FileNotFoundError:
        raise HTTPException(
            status_code=503,
            detail="Exercise catalog not found (backend/exercises-dataset/data/exercises.json).",
        )
    vocab = exercises.vocabulary(catalog)
    context = await _plan_context(db, case)
    try:
        plan = ai.plan_exercises(context, vocab["body_parts"], vocab["targets"])
    except Exception as e:  # model unreachable / bad JSON — no stack trace to client
        raise HTTPException(
            status_code=502, detail=f"Exercise plan generation failed: {type(e).__name__}"
        ) from e

    chosen = (
        exercises.select_exercises(
            catalog,
            plan["target_areas"],
            plan["avoid_areas"],
            plan["count"],
            patient_gender=case["gender"],
        )
        if plan["suitable"]
        else []
    )
    stored = {**plan, "exercise_ids": [e["id"] for e in chosen]}
    now = utc_now_iso()
    await db.execute(
        "INSERT INTO exercise_plans (case_id, content, updated_at) VALUES (?, ?, ?) "
        "ON CONFLICT(case_id) DO UPDATE SET content = excluded.content, "
        "updated_at = excluded.updated_at",
        (case_id, json.dumps(stored), now),
    )
    await db.commit()
    return _to_out(case_id, stored, now)
