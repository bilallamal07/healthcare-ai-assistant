from pathlib import Path

from scripts.exercise_pipeline.schema import NormalizedExercise


def _rec(**overrides) -> NormalizedExercise:
    base = dict(
        id="x1",
        name="Test Exercise",
        category="waist",
        body_part="waist",
        equipment="none",
        target="abs",
        muscle_group="abs",
        secondary_muscles=["obliques"],
        instruction_steps_en=["Step one.", "Step two."],
        gender="female",
        source="unit-test:x1",
        source_license="Unlicense",
    )
    base.update(overrides)
    return NormalizedExercise(**base)


def test_instructions_en_matches_dataset_invariant():
    # backend/exercises-dataset guarantees instructions.en == steps joined by
    # spaces (verified for all 1,324 records earlier this project) — this
    # pipeline must produce the same invariant for anything meant to merge in.
    r = _rec()
    assert r.instructions_en() == "Step one. Step two."


def test_to_catalog_dict_image_media_has_no_fake_gif():
    r = _rec(media_kind="image")
    d = r.to_catalog_dict(["catalog/waist/waist/none/x1/image_0.jpg"])
    assert d["image"] == "catalog/waist/waist/none/x1/image_0.jpg"
    assert d["gif_url"] is None  # never fabricate a gif that doesn't exist
    assert d["_media_kind"] == "image"


def test_to_catalog_dict_gif_media_sets_gif_url():
    r = _rec(media_kind="gif")
    d = r.to_catalog_dict(["catalog/waist/waist/none/x1/gif_0.gif"])
    assert d["gif_url"] == "catalog/waist/waist/none/x1/gif_0.gif"
    assert d["image"] == "catalog/waist/waist/none/x1/gif_0.gif"


def test_to_catalog_dict_no_media_is_null_not_missing_key():
    r = _rec()
    d = r.to_catalog_dict([])
    assert d["image"] is None and d["gif_url"] is None


def test_media_field_accepts_paths():
    r = _rec()
    r.media = [Path("/tmp/a.jpg")]
    assert r.media[0].name == "a.jpg"
