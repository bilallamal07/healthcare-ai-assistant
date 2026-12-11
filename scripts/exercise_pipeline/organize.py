"""Lays out downloaded media on disk and writes metadata.

Structure, per exercise:
  <out>/catalog/<category>/<body_part>/<equipment>/<id>/
      image_0.jpg, image_1.jpg, ...   (or gif_0.gif for a GIF-based provider)
      metadata.json                    (this one exercise, human-readable)

Plus one aggregate file at <out>/data/exercises.json — an array in the same
shape as backend/exercises-dataset/data/exercises.json, for direct comparison
(see schema.py:to_catalog_dict and the root README's "Integration" section
for what still needs a human decision before merging the two).
"""
import json
import re
from pathlib import Path

from .schema import NormalizedExercise

_SLUG_RE = re.compile(r"[^a-z0-9]+")


def slugify(value: str) -> str:
    s = _SLUG_RE.sub("-", value.strip().lower()).strip("-")
    return s or "unspecified"


def exercise_dir(out_dir: Path, record: NormalizedExercise) -> Path:
    return (
        out_dir
        / "catalog"
        / slugify(record.category)
        / slugify(record.body_part)
        / slugify(record.equipment)
        / slugify(record.id)
    )


def write_exercise(out_dir: Path, record: NormalizedExercise) -> dict:
    """Copies `record.media` (already-downloaded files) into its folder,
    writes that exercise's own metadata.json, and returns the catalog dict
    for the aggregate file. Assumes `record.media` is non-empty — build.py
    is responsible for skipping records whose media download failed."""
    dest = exercise_dir(out_dir, record)
    dest.mkdir(parents=True, exist_ok=True)

    media_rel: list[str] = []
    for i, src in enumerate(record.media):
        ext = src.suffix or (".gif" if record.media_kind == "gif" else ".jpg")
        prefix = "gif" if record.media_kind == "gif" and i == 0 else "image"
        dest_name = f"{prefix}_{i}{ext}"
        (dest / dest_name).write_bytes(src.read_bytes())
        media_rel.append(str((dest / dest_name).relative_to(out_dir)))

    catalog_dict = record.to_catalog_dict(media_rel)
    (dest / "metadata.json").write_text(
        json.dumps(catalog_dict, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return catalog_dict


def write_aggregate(out_dir: Path, catalog_dicts: list[dict]) -> Path:
    data_dir = out_dir / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    path = data_dir / "exercises.json"
    path.write_text(
        json.dumps(catalog_dicts, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return path
