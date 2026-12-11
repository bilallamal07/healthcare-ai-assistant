"""yuhonas/free-exercise-db — verified 2026-09-15: Unlicense (public domain),
i.e. actually redistributable, unlike every GIF-based "exercises-dataset"
fork on GitHub (see root README.md). Trade-off: 2 static JPGs per exercise,
not an animated GIF, and no gender field or male/female naming at all — every
record classifies as gender "neutral" (unverified) via gender.py. There is
nothing to fix here; this is what the only clearly-licensed source actually
contains.
"""
import json
from pathlib import Path
from typing import Any
from urllib.request import urlopen

from ..gender import classify_by_name
from ..schema import NormalizedExercise, utc_now_iso
from .base import Provider

_BASE = "https://raw.githubusercontent.com/yuhonas/free-exercise-db/main"
_INDEX_URL = f"{_BASE}/dist/exercises.json"
_LICENSE = "Unlicense (public domain)"
_LICENSE_NOTE = (
    "Unlicense dedicates the work to the public domain — verified via the "
    "repository's LICENSE.md; unlike ExerciseDB.io-derived GIF sets, redistribution "
    "as a downloadable dataset is explicitly fine, not just \"use in your app\"."
)
_TIMEOUT = 30


def list_raw(limit: int | None = None) -> list[dict[str, Any]]:
    with urlopen(_INDEX_URL, timeout=_TIMEOUT) as resp:
        data = json.load(resp)
    if not isinstance(data, list):
        raise ValueError(f"expected a JSON array from {_INDEX_URL}, got {type(data).__name__}")
    return data[:limit] if limit else data


def to_normalized(raw: dict[str, Any]) -> NormalizedExercise:
    body_part = (raw.get("primaryMuscles") or ["unspecified"])[0]
    name = str(raw.get("name", "")).strip()
    return NormalizedExercise(
        id=f"fedb-{raw['id']}",
        name=name,
        category=str(raw.get("category") or "uncategorized"),
        body_part=body_part,
        equipment=str(raw.get("equipment") or "none"),
        target=body_part,
        muscle_group=body_part,
        secondary_muscles=[str(m) for m in (raw.get("secondaryMuscles") or [])],
        instruction_steps_en=[str(s) for s in (raw.get("instructions") or [])],
        gender=classify_by_name(name),  # always "neutral" for this source — see module docstring
        source=f"free-exercise-db:{raw['id']}",
        source_license=_LICENSE,
        created_at=utc_now_iso(),
    )


def fetch_media(raw: dict[str, Any], dest_dir: Path) -> list[Path]:
    """Downloads this exercise's images into dest_dir. Skips (and reports,
    doesn't raise) any single image that fails, so one bad URL doesn't lose
    the rest of an otherwise-good record."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    saved: list[Path] = []
    for i, rel in enumerate(raw.get("images") or []):
        url = f"{_BASE}/exercises/{rel}"
        try:
            with urlopen(url, timeout=_TIMEOUT) as resp:
                data = resp.read()
        except Exception as exc:  # noqa: BLE001 — reported by caller, not fatal
            print(f"  [free-exercise-db] {raw.get('id')}: image {i} failed ({exc}): {url}")
            continue
        ext = Path(rel).suffix or ".jpg"
        out = dest_dir / f"image_{i}{ext}"
        out.write_bytes(data)
        saved.append(out)
    return saved


PROVIDER = Provider(
    name="free-exercise-db",
    license=_LICENSE,
    license_note=_LICENSE_NOTE,
    list_raw=list_raw,
    to_normalized=to_normalized,
    fetch_media=fetch_media,
)
