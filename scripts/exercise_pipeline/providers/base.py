"""The contract every provider implements. Kept deliberately small: three
functions, no shared base-class state, so a new provider is one new file
plus one line in `providers/__init__.py`'s REGISTRY — see free_exercise_db.py
for a complete, real example.
"""
from pathlib import Path
from typing import Any, Callable, NamedTuple

from ..schema import NormalizedExercise


class Provider(NamedTuple):
    name: str
    license: str
    license_note: str  # one sentence: what the license actually permits
    list_raw: Callable[[int | None], list[dict[str, Any]]]
    to_normalized: Callable[[dict[str, Any]], NormalizedExercise]
    fetch_media: Callable[[dict[str, Any], Path], list[Path]]
