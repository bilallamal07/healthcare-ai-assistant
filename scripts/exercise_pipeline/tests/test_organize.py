import json

from scripts.exercise_pipeline.organize import exercise_dir, slugify, write_aggregate, write_exercise
from scripts.exercise_pipeline.schema import NormalizedExercise


def test_slugify():
    assert slugify("Upper Legs") == "upper-legs"
    assert slugify("body weight / none") == "body-weight-none"
    assert slugify("") == "unspecified"


def test_exercise_dir_layout_is_category_bodypart_equipment_id(tmp_path):
    r = NormalizedExercise(
        id="fedb-1", name="n", category="Strength", body_part="Abdominals",
        equipment="Body Only", target="abs", muscle_group="abs",
        gender="female", source="s", source_license="l",
    )
    d = exercise_dir(tmp_path, r)
    assert d == tmp_path / "catalog" / "strength" / "abdominals" / "body-only" / "fedb-1"


def test_write_exercise_copies_media_and_writes_metadata(tmp_path):
    src_media = tmp_path / "staging"
    src_media.mkdir()
    img = src_media / "image_0.jpg"
    img.write_bytes(b"fake-jpeg-bytes")

    out_dir = tmp_path / "out"
    r = NormalizedExercise(
        id="fedb-1", name="Test", category="strength", body_part="abs",
        equipment="none", target="abs", muscle_group="abs",
        instruction_steps_en=["Do the thing."],
        gender="female", source="s", source_license="l",
        media=[img], media_kind="image",
    )
    catalog_dict = write_exercise(out_dir, r)

    dest = out_dir / "catalog" / "strength" / "abs" / "none" / "fedb-1"
    assert (dest / "image_0.jpg").read_bytes() == b"fake-jpeg-bytes"
    meta = json.loads((dest / "metadata.json").read_text())
    assert meta["id"] == "fedb-1"
    assert meta["image"] == str((dest / "image_0.jpg").relative_to(out_dir))
    assert catalog_dict == meta


def test_write_aggregate(tmp_path):
    path = write_aggregate(tmp_path, [{"id": "a"}, {"id": "b"}])
    assert path == tmp_path / "data" / "exercises.json"
    assert json.loads(path.read_text()) == [{"id": "a"}, {"id": "b"}]
