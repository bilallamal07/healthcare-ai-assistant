"""Home exercise plan: catalog selection (pure) + routes (AI mocked)."""
import json
import os

import aiosqlite
import pytest

from app import ai, exercises

pytestmark = pytest.mark.skipif(
    not exercises.CATALOG_PATH.is_file(), reason="exercise catalog not present (not redistributed)"
)

FAKE_PLAN = {
    "suitable": True,
    "summary": "Gentle core and hip strengthening to support the suspected lumbar strain.",
    "target_areas": ["abs", "glutes"],
    "avoid_areas": ["lower back"],
    "count": 4,
    "sets": 2,
    "reps": "8-12",
    "frequency_per_week": 3,
    "precautions": ["Stop if pain radiates down the leg."],
    "notes": "Seek care for new numbness or weakness.",
}


async def _case(client) -> str:
    r = await client.post("/cases", json={"title": "Exercise Case", "age": 45})
    return r.json()["id"]


@pytest.fixture
def mock_plan(monkeypatch):
    calls: list[str] = []

    def fake(context, body_parts, targets):
        calls.append(context)
        return exercises.normalize_plan(FAKE_PLAN)

    monkeypatch.setattr(ai, "plan_exercises", fake)
    return calls


# ---------- catalog + selection (no AI) ----------

def test_catalog_loads_and_is_shaped():
    cat = exercises.load_catalog()
    assert len(cat) == 1324
    e = exercises.catalog_by_id()["0001"]
    assert e["name"] == "3/4 sit-up"
    assert e["equipment"] == "body weight"
    assert e["steps"] and all(isinstance(s, str) for s in e["steps"])
    assert e["image_url"].startswith("/exercise-media/images/")
    assert e["gif_url"].startswith("/exercise-media/videos/")


def test_record_gif_url_none_for_image_only_source():
    raw = {
        "id": "9001",
        "name": "Image Only Move",
        "category": "chest",
        "equipment": "body weight",
        "instructions": {"en": "Do the move."},
        "target": "pectorals",
        "image": "images/9001-x.jpg",
        "gif_url": None,
    }
    record = exercises._record(raw)
    assert record["image_url"] == "/exercise-media/images/9001-x.jpg"
    assert record["gif_url"] is None


def test_record_gif_url_built_when_present():
    raw = {
        "id": "9002",
        "name": "Animated Move",
        "category": "chest",
        "equipment": "body weight",
        "instructions": {"en": "Do the move."},
        "target": "pectorals",
        "image": "images/9002-x.jpg",
        "gif_url": "videos/9002-x.gif",
    }
    record = exercises._record(raw)
    assert record["gif_url"] == "/exercise-media/videos/9002-x.gif"


def test_vocabulary_has_body_parts_and_targets():
    v = exercises.vocabulary(exercises.load_catalog())
    assert "waist" in v["body_parts"] and "chest" in v["body_parts"]
    assert "abs" in v["targets"] and "glutes" in v["targets"]


def test_select_home_equipment_only():
    chosen = exercises.select_exercises(exercises.load_catalog(), ["chest"], [], 10)
    assert len(chosen) == 10
    assert all(e["equipment"] == "body weight" for e in chosen)
    assert all(e["body_part"] == "chest" or e["target"] == "chest" for e in chosen)


def test_select_round_robins_across_targets():
    chosen = exercises.select_exercises(exercises.load_catalog(), ["abs", "glutes"], [], 4)
    assert [e["target"] for e in chosen] == ["abs", "glutes", "abs", "glutes"]
    assert len({e["id"] for e in chosen}) == 4


def test_select_avoid_excludes_body_part_target_and_secondary():
    cat = exercises.load_catalog()
    chosen = exercises.select_exercises(cat, ["abs", "back"], ["lower back", "waist"], 8)
    assert chosen  # "back" still has options
    for e in chosen:
        assert e["body_part"] != "waist" and e["target"] != "abs"
        assert "lower back" not in e["secondary_muscles"]


def test_home_suitable_excludes_hidden_equipment_and_high_impact():
    by_id = exercises.catalog_by_id()
    # "body weight" in the catalog, but need a bar / are plyometric or advanced
    for eid, name in [("3293", "archer pull up"), ("3297", "back lever"), ("3220", "astride jumps (male)")]:
        assert by_id[eid]["name"] == name and by_id[eid]["equipment"] == "body weight"
        assert not exercises.home_suitable(by_id[eid])
    assert exercises.home_suitable(by_id["0001"])  # 3/4 sit-up
    assert exercises.home_suitable(by_id["0002"])  # 45° side bend
    assert not exercises.home_suitable(next(e for e in exercises.load_catalog() if e["equipment"] == "dumbbell"))


def test_home_pool_still_covers_every_body_part():
    pool = [e for e in exercises.load_catalog() if exercises.home_suitable(e)]
    assert 200 <= len(pool) <= 260
    assert {e["body_part"] for e in pool} == {e["body_part"] for e in exercises.load_catalog()}


def test_live_regression_back_and_cardio_never_yield_bar_or_jump_moves():
    # Exact areas MedGemma returned in the first live run (2026-09-13).
    chosen = exercises.select_exercises(
        exercises.load_catalog(), ["back", "abs", "glutes", "lower legs", "cardio"], ["lower back", "neck"], 6
    )
    assert len(chosen) == 6
    names = " | ".join(e["name"] for e in chosen).lower()
    for bad in ("pull up", "pull-up", "lever", "jump", "burpee", "handstand"):
        assert bad not in names, names
    assert all(exercises.home_suitable(e) for e in chosen)


def test_select_unknown_targets_fall_back_to_whole_body():
    chosen = exercises.select_exercises(exercises.load_catalog(), ["unicorn"], [], 6)
    assert len(chosen) == 6
    assert len({e["body_part"] for e in chosen}) > 1  # spread, not one muscle


def test_select_is_deterministic():
    cat = exercises.load_catalog()
    a = exercises.select_exercises(cat, ["quads", "calves"], ["neck"], 5)
    b = exercises.select_exercises(cat, ["quads", "calves"], ["neck"], 5)
    assert [e["id"] for e in a] == [e["id"] for e in b]


def test_normalize_plan_defaults_and_clamps():
    p = exercises.normalize_plan({})
    assert p["suitable"] is True and p["count"] == 6 and p["sets"] == 2
    assert p["reps"] == "8-12" and p["frequency_per_week"] == 3
    assert p["target_areas"] == [] and p["precautions"] == []
    p = exercises.normalize_plan(
        {"count": 99, "sets": 0, "frequency_per_week": "x",
         "target_areas": [" Abs ", "abs", 7], "precautions": "not a list"}
    )
    assert p["count"] == 12 and p["sets"] == 1 and p["frequency_per_week"] == 3
    assert p["target_areas"] == ["abs", "7"] and p["precautions"] == []


# ---------- routes ----------

async def test_get_plan_404_before_generate(client):
    cid = await _case(client)
    r = await client.get(f"/cases/{cid}/exercise-plan")
    assert r.status_code == 404


async def test_generate_plan_selects_exercises(client, mock_plan):
    cid = await _case(client)
    r = await client.post(f"/cases/{cid}/exercise-plan/generate")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["case_id"] == cid and body["suitable"] is True
    assert body["target_areas"] == ["abs", "glutes"]
    assert len(body["exercises"]) == 4
    ex = body["exercises"][0]
    assert ex["equipment"] == "body weight"
    assert ex["image_url"].startswith("/exercise-media/images/")
    assert ex["steps"]
    assert body["precautions"] == FAKE_PLAN["precautions"]


async def test_generate_uses_case_context_and_report(client, mock_plan):
    cid = await _case(client)
    await client.patch(f"/cases/{cid}", json={"brief_history": "Low back pain 3 weeks"})
    async with aiosqlite.connect(os.environ["MEDASSIST_DB"]) as db:
        await db.execute(
            "INSERT INTO reports (case_id, content, updated_at) VALUES (?, ?, ?)",
            (cid, "## Possible Diagnoses\n- Possible lumbar strain", "now"),
        )
        await db.commit()
    await client.post(f"/cases/{cid}/exercise-plan/generate")
    ctx = mock_plan[-1]
    assert "Low back pain 3 weeks" in ctx
    assert "CLINICAL REPORT" in ctx and "lumbar strain" in ctx


async def test_get_after_generate_and_upsert(client, mock_plan):
    cid = await _case(client)
    await client.post(f"/cases/{cid}/exercise-plan/generate")
    await client.post(f"/cases/{cid}/exercise-plan/generate")
    r = await client.get(f"/cases/{cid}/exercise-plan")
    assert r.status_code == 200
    assert len(r.json()["exercises"]) == 4
    async with aiosqlite.connect(os.environ["MEDASSIST_DB"]) as db:
        (n,) = await (
            await db.execute("SELECT COUNT(*) FROM exercise_plans WHERE case_id = ?", (cid,))
        ).fetchone()
    assert n == 1


async def test_unsuitable_plan_has_no_exercises(client, monkeypatch):
    monkeypatch.setattr(
        ai, "plan_exercises",
        lambda ctx, bp, tg: exercises.normalize_plan(
            {"suitable": False, "notes": "Acute chest pain under investigation."}
        ),
    )
    cid = await _case(client)
    r = await client.post(f"/cases/{cid}/exercise-plan/generate")
    assert r.status_code == 200
    assert r.json()["suitable"] is False
    assert r.json()["exercises"] == []
    assert "Acute chest pain" in r.json()["notes"]


async def test_generate_model_failure_is_502_without_trace(client, monkeypatch):
    def boom(ctx, bp, tg):
        raise ConnectionError("model down")

    monkeypatch.setattr(ai, "plan_exercises", boom)
    cid = await _case(client)
    r = await client.post(f"/cases/{cid}/exercise-plan/generate")
    assert r.status_code == 502
    assert r.json()["detail"] == "Exercise plan generation failed: ConnectionError"


async def test_generate_missing_case_404(client, mock_plan):
    r = await client.post("/cases/nope/exercise-plan/generate")
    assert r.status_code == 404


async def test_plan_cascade_on_case_delete(client, mock_plan):
    cid = await _case(client)
    await client.post(f"/cases/{cid}/exercise-plan/generate")
    r = await client.delete(f"/cases/{cid}")
    assert r.status_code == 204
    async with aiosqlite.connect(os.environ["MEDASSIST_DB"]) as db:
        (n,) = await (
            await db.execute("SELECT COUNT(*) FROM exercise_plans WHERE case_id = ?", (cid,))
        ).fetchone()
    assert n == 0


async def test_stored_plan_survives_unknown_exercise_ids(client, mock_plan):
    cid = await _case(client)
    await client.post(f"/cases/{cid}/exercise-plan/generate")
    async with aiosqlite.connect(os.environ["MEDASSIST_DB"]) as db:
        row = await (
            await db.execute("SELECT content FROM exercise_plans WHERE case_id = ?", (cid,))
        ).fetchone()
        stored = json.loads(row[0])
        stored["exercise_ids"].append("9999")  # id no longer in the catalog
        await db.execute(
            "UPDATE exercise_plans SET content = ? WHERE case_id = ?", (json.dumps(stored), cid)
        )
        await db.commit()
    r = await client.get(f"/cases/{cid}/exercise-plan")
    assert r.status_code == 200
    assert len(r.json()["exercises"]) == 4  # unknown id silently dropped


@pytest.mark.skipif(
    not (exercises.DATASET_DIR / "images").is_dir(), reason="media not present (gitignored)"
)
async def test_media_is_served(client):
    ex = exercises.catalog_by_id()["0001"]
    r = await client.get(ex["image_url"])
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("image/")


async def test_missing_media_is_404_not_500(client):
    r = await client.get("/exercise-media/images/does-not-exist.jpg")
    assert r.status_code == 404
