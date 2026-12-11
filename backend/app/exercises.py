"""Exercise catalog (exercises-dataset) + deterministic home-plan selection.

MedGemma decides *what* to train and what to avoid (body parts / target
muscles, in the catalog's own vocabulary); this module turns that into concrete
exercises. The model never names an exercise, so it cannot invent one.

Catalog location is configurable via MEDASSIST_EXERCISES_DIR (default:
./exercises-dataset, relative to the backend working dir — same convention as
MEDASSIST_STORAGE). The dataset is not in git (third-party, educational use
only); images/ and videos/ (~187 MB) are served as static files when present.
"""
import json
import os
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

DATASET_DIR = Path(os.environ.get("MEDASSIST_EXERCISES_DIR", "exercises-dataset"))
CATALOG_PATH = DATASET_DIR / "data" / "exercises.json"
MEDIA_URL_PREFIX = "/exercise-media"

# "At home" = no equipment. The catalog tags 325 exercises "body weight", but
# that label hides two things a conservative home programme must not contain,
# found the hard way in the first live run (the model asked for "back" and
# "cardio" and catalog order served up archer pull-ups, back levers and
# astride jumps for a 47-year-old with low back pain):
#   1. fixed equipment mentioned only in the instructions (pull-up bar, dip
#      bars, rings, captain's chair, machines);
#   2. high-impact or advanced-skill moves (jumps, burpees, handstands, levers,
#      one-arm variants).
# Both are excluded by keyword over name + steps. 222 exercises remain and every
# body part is still represented. The dataset has no difficulty field, so this
# is a floor, not a grading — the clinician still reviews the plan.
HOME_EQUIPMENT = frozenset({"body weight"})
_NEEDS_FIXED_EQUIPMENT = re.compile(
    r"pull-?up bar|chin-?up bar|parallel bars?|dip bars?|\brings?\b|captain'?s chair|"
    r"machine|treadmill|ergometer|bike|sled|barbell|dumbbell|kettlebell|cable|smith|"
    r"bench press|\bbar\b",
    re.I,
)
_HIGH_IMPACT_OR_ADVANCED = re.compile(
    r"\bjump|explosive|sprint|slam|burpee|plyo|handstand|lever\b|planche|muscle-?up|"
    r"one-?arm|one arm|pistol|clap|hop\b|hopping|skip|bounding",
    re.I,
)


def home_suitable(exercise: dict[str, Any]) -> bool:
    """Body weight, nothing to hang from, nothing to jump off."""
    if exercise["equipment"] not in HOME_EQUIPMENT:
        return False
    text = exercise["name"] + " " + " ".join(exercise["steps"])
    return not (_NEEDS_FIXED_EQUIPMENT.search(text) or _HIGH_IMPACT_OR_ADVANCED.search(text))

PLAN_FIELDS = (
    "suitable", "summary", "target_areas", "avoid_areas", "count", "sets",
    "reps", "frequency_per_week", "precautions", "notes",
)


def _record(raw: dict[str, Any]) -> dict[str, Any]:
    """Keep only what the app needs; turn relative media paths into URL paths."""
    steps = (raw.get("instruction_steps") or {}).get("en") or []
    if not steps:
        steps = [raw.get("instructions", {}).get("en", "")]
    return {
        "id": str(raw["id"]),
        "name": str(raw["name"]),
        "body_part": str(raw.get("category") or raw.get("body_part") or "").lower(),
        "target": str(raw.get("target") or "").lower(),
        "secondary_muscles": [str(m).lower() for m in raw.get("secondary_muscles") or []],
        "equipment": str(raw.get("equipment") or "").lower(),
        "steps": [str(s) for s in steps if str(s).strip()],
        "gender": str(raw.get("gender") or "unisex").lower(),
        "image_url": f"{MEDIA_URL_PREFIX}/{raw['image']}",
        "gif_url": f"{MEDIA_URL_PREFIX}/{raw['gif_url']}" if raw.get("gif_url") else None,
    }


@lru_cache(maxsize=1)
def load_catalog() -> tuple[dict[str, Any], ...]:
    """Load once per process. Raises FileNotFoundError if the dataset is absent."""
    with open(CATALOG_PATH, encoding="utf-8") as f:
        return tuple(_record(r) for r in json.load(f))


@lru_cache(maxsize=1)
def catalog_by_id() -> dict[str, dict[str, Any]]:
    return {e["id"]: e for e in load_catalog()}


def vocabulary(catalog) -> dict[str, list[str]]:
    """The only area names the model is allowed to use."""
    return {
        "body_parts": sorted({e["body_part"] for e in catalog}),
        "targets": sorted({e["target"] for e in catalog}),
    }


def _clean_areas(values: Any) -> list[str]:
    """Lower-cased, stripped, de-duplicated (order kept). Non-lists -> []."""
    if not isinstance(values, list):
        return []
    out: list[str] = []
    for v in values:
        s = str(v).strip().lower()
        if s and s not in out:
            out.append(s)
    return out


def _clamp_int(value: Any, default: int, lo: int, hi: int) -> int:
    try:
        n = int(value)
    except (TypeError, ValueError):
        return default
    return max(lo, min(hi, n))


def normalize_plan(raw: dict[str, Any]) -> dict[str, Any]:
    """Coerce the model's JSON into a bounded, predictable plan dict."""
    precautions = raw.get("precautions") if isinstance(raw.get("precautions"), list) else []
    return {
        "suitable": bool(raw.get("suitable", True)),
        "summary": str(raw.get("summary", "")).strip(),
        "target_areas": _clean_areas(raw.get("target_areas")),
        "avoid_areas": _clean_areas(raw.get("avoid_areas")),
        "count": _clamp_int(raw.get("count"), 6, 1, 12),
        "sets": _clamp_int(raw.get("sets"), 2, 1, 6),
        "reps": str(raw.get("reps") or "8-12").strip(),
        "frequency_per_week": _clamp_int(raw.get("frequency_per_week"), 3, 1, 7),
        "precautions": [str(p).strip() for p in precautions if str(p).strip()],
        "notes": str(raw.get("notes", "")).strip(),
    }


def select_exercises(
    catalog,
    target_areas: list[str],
    avoid_areas: list[str],
    count: int,
    *,
    patient_gender: str | None = None,
) -> list[dict[str, Any]]:
    """Pure + deterministic: same inputs -> same exercises.

    - keeps only home-suitable exercises (see `home_suitable`)
    - drops any exercise touching an avoided area (body part, target, or
      secondary muscle — so free-text like "lower back" still excludes)
    - round-robins across target areas so a 6-exercise plan for
      ["abs", "glutes"] alternates rather than returning six ab exercises
    - no recognised target areas -> balanced whole-body (every body part)
    - when `patient_gender` is given and the catalog has gender-specific
      variants for a bucket, those matching the patient (or "unisex") are
      preferred; falls back to the full bucket if that leaves nothing. The
      current catalog tags every exercise "unisex", so this is a no-op today.
    """
    avoid = set(_clean_areas(avoid_areas))
    pool = [
        e for e in catalog
        if home_suitable(e)
        and not ({e["body_part"], e["target"], *e["secondary_muscles"]} & avoid)
    ]
    known = {e["body_part"] for e in pool} | {e["target"] for e in pool}
    targets = [t for t in _clean_areas(target_areas) if t in known]
    if not targets:
        targets = sorted({e["body_part"] for e in pool})

    def _bucket(t: str) -> list[dict[str, Any]]:
        matches = [e for e in pool if t in (e["body_part"], e["target"])]
        if patient_gender:
            preferred = [e for e in matches if e["gender"] in (patient_gender, "unisex")]
            if preferred:
                return preferred
        return matches

    buckets = [_bucket(t) for t in targets]
    chosen: list[dict[str, Any]] = []
    seen: set[str] = set()
    while len(chosen) < count and any(buckets):
        for bucket in buckets:
            while bucket:
                e = bucket.pop(0)
                if e["id"] not in seen:
                    seen.add(e["id"])
                    chosen.append(e)
                    break
            if len(chosen) >= count:
                break
    return chosen
