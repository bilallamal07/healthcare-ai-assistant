"""End-to-end test of main() with a fake in-memory provider — no network
access, so this runs offline and in CI. The real network path (against the
actual free-exercise-db) is exercised manually; see README.md "Verifying
it actually works" for the live-run transcript."""
import json
from pathlib import Path

from scripts.exercise_pipeline import build
from scripts.exercise_pipeline.providers.base import Provider
from scripts.exercise_pipeline.schema import NormalizedExercise

_RAW = [
    {"id": "1", "name": "Neutral Squat"},
    {"id": "2", "name": "Female Lunge (female)"},
    {"id": "3", "name": "Male Curl (male)"},
]


def _to_normalized(raw: dict) -> NormalizedExercise:
    from scripts.exercise_pipeline.gender import classify_by_name

    return NormalizedExercise(
        id=f"fake-{raw['id']}",
        name=raw["name"],
        category="strength",
        body_part="abs",
        equipment="none",
        target="abs",
        muscle_group="abs",
        instruction_steps_en=["Step."],
        gender=classify_by_name(raw["name"]),
        source=f"fake:{raw['id']}",
        source_license="Fake-License-For-Tests",
    )


def _fetch_media(raw: dict, dest_dir: Path) -> list[Path]:
    dest_dir.mkdir(parents=True, exist_ok=True)
    p = dest_dir / "image_0.jpg"
    p.write_bytes(b"fake")
    return [p]


FAKE_PROVIDER = Provider(
    name="fake",
    license="Fake-License-For-Tests",
    license_note="in-memory fixture, not a real source",
    list_raw=lambda limit: _RAW[:limit] if limit else _RAW,
    to_normalized=_to_normalized,
    fetch_media=_fetch_media,
)


def test_main_strict_female_keeps_only_female_tagged(tmp_path, monkeypatch):
    monkeypatch.setitem(build.REGISTRY, "fake", FAKE_PROVIDER)
    out = tmp_path / "out"

    rc = build.main(["--source", "fake", "--out", str(out), "--gender", "female"])

    assert rc == 0
    agg = json.loads((out / "data" / "exercises.json").read_text())
    assert [e["name"] for e in agg] == ["Female Lunge (female)"]
    assert (out / "catalog" / "strength" / "abs" / "none" / "fake-2" / "image_0.jpg").exists()
    # the male-tagged and neutral ones must not have been written at all
    assert not (out / "catalog" / "strength" / "abs" / "none" / "fake-1").exists()
    assert not (out / "catalog" / "strength" / "abs" / "none" / "fake-3").exists()


def test_main_include_neutral_keeps_female_and_untagged(tmp_path, monkeypatch):
    monkeypatch.setitem(build.REGISTRY, "fake", FAKE_PROVIDER)
    out = tmp_path / "out"

    build.main(["--source", "fake", "--out", str(out), "--gender", "include-neutral"])

    agg = json.loads((out / "data" / "exercises.json").read_text())
    assert {e["name"] for e in agg} == {"Neutral Squat", "Female Lunge (female)"}


def test_main_dry_run_writes_nothing(tmp_path, monkeypatch):
    monkeypatch.setitem(build.REGISTRY, "fake", FAKE_PROVIDER)
    out = tmp_path / "out"

    rc = build.main(["--source", "fake", "--out", str(out), "--dry-run"])

    assert rc == 0
    assert not out.exists()
