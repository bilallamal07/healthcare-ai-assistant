"""Gender classification and filtering.

There is no verified source with an actual gender field or reliably-paired
male/female variants (see README.md). The only real signal found anywhere —
including in `backend/exercises-dataset` itself — is a trailing "(male)" /
"(female)" tag on the exercise *name*, and it's sparse: in the dataset already
in this project, 29 of 1,324 names are tagged "(male)", 4 are tagged
"(female)", and the other 1,291 have no tag at all (verified 2026-09-15).
A name with no tag tells you nothing about who the demonstrator in the image
actually is — classifying it "neutral" is a statement of "unverified", not
"gender-neutral imagery".
"""
import re
from typing import Iterable

from .schema import Gender, NormalizedExercise

_TAG_RE = re.compile(r"\((male|female)\)\s*$", re.IGNORECASE)


def classify_by_name(name: str) -> Gender:
    """The only classifier implemented: a trailing "(male)"/"(female)" tag.
    Everything else is "neutral" (== unverified, not confirmed female)."""
    m = _TAG_RE.search(name.strip())
    return m.group(1).lower() if m else "neutral"  # type: ignore[return-value]


def filter_female(
    records: Iterable[NormalizedExercise], *, include_neutral: bool
) -> tuple[list[NormalizedExercise], dict[str, int]]:
    """Drops anything name-tagged "(male)". Keeps "(female)"-tagged records.
    Untagged ("neutral") records are kept only if `include_neutral` is set —
    on by default in the CLI's strict mode, since their imagery is unverified
    (see module docstring). Returns (kept, stats) so the caller can report
    exactly what was excluded and why, rather than silently shrinking the set."""
    kept: list[NormalizedExercise] = []
    stats = {"kept_female": 0, "dropped_male": 0, "kept_neutral": 0, "dropped_neutral": 0}
    for r in records:
        if r.gender == "male":
            stats["dropped_male"] += 1
            continue
        if r.gender == "neutral":
            if include_neutral:
                kept.append(r)
                stats["kept_neutral"] += 1
            else:
                stats["dropped_neutral"] += 1
            continue
        kept.append(r)
        stats["kept_female"] += 1
    return kept, stats
