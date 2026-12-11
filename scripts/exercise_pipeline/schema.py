"""The normalized record every provider must produce, and the on-disk
export shape used for `data/exercises.json` (kept close to
`backend/exercises-dataset/data/exercises.json`'s existing field names so a
reviewer can compare the two directly — see README.md "Integration" section
for exactly what still needs a human decision before merging).
"""
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

Gender = Literal["female", "male", "neutral"]
MediaKind = Literal["image", "gif"]


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class NormalizedExercise(BaseModel):
    """One exercise, after a provider has translated its own raw shape into
    this common one. `media` is filled in by `fetch_media()` after
    `to_normalized()` — a record with `media == []` failed to download and
    should not be written to the catalog (see build.py)."""

    id: str = Field(..., min_length=1)
    name: str = Field(..., min_length=1)
    category: str
    body_part: str
    equipment: str
    target: str
    muscle_group: str
    secondary_muscles: list[str] = Field(default_factory=list)
    instruction_steps_en: list[str] = Field(default_factory=list)
    gender: Gender
    source: str  # e.g. "free-exercise-db:3_4_Sit-Up" — provenance, kept in output
    source_license: str
    created_at: str = Field(default_factory=utc_now_iso)

    # Populated after download; not knowable at normalization time.
    media: list[Path] = Field(default_factory=list)
    media_kind: MediaKind = "image"

    def instructions_en(self) -> str:
        """Joined paragraph, matching the invariant already verified in
        backend/exercises-dataset (instructions.en == steps joined by spaces)."""
        return " ".join(self.instruction_steps_en)

    def to_catalog_dict(self, media_rel_paths: list[str]) -> dict:
        """One record in the aggregate `data/exercises.json`. Field names match
        backend/exercises-dataset's schema; `_source`/`_source_license`/
        `_media_kind` are prefixed with an underscore because they are NOT
        part of that schema — a human should review and decide whether to
        keep or strip them before merging (see README.md)."""
        first = media_rel_paths[0] if media_rel_paths else None
        return {
            "id": self.id,
            "name": self.name,
            "category": self.category,
            "body_part": self.body_part,
            "equipment": self.equipment,
            "instructions": {"en": self.instructions_en()},
            "instruction_steps": {"en": self.instruction_steps_en},
            "muscle_group": self.muscle_group,
            "secondary_muscles": self.secondary_muscles,
            "target": self.target,
            "image": first,
            "gif_url": first if self.media_kind == "gif" else None,
            "created_at": self.created_at,
            "_source": self.source,
            "_source_license": self.source_license,
            "_media_kind": self.media_kind,
        }
