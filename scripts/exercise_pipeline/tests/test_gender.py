from scripts.exercise_pipeline.gender import classify_by_name, filter_female
from scripts.exercise_pipeline.schema import NormalizedExercise


def _rec(name: str, gender: str) -> NormalizedExercise:
    return NormalizedExercise(
        id=name,
        name=name,
        category="c",
        body_part="b",
        equipment="none",
        target="b",
        muscle_group="b",
        gender=gender,  # type: ignore[arg-type]
        source="test",
        source_license="test",
    )


def test_classify_by_name_matches_real_dataset_convention():
    # These are real names from backend/exercises-dataset/data/exercises.json,
    # verified 2026-09-15 — not invented.
    assert classify_by_name("arms apart circular toe touch (male)") == "male"
    assert classify_by_name("barbell sitted alternate leg raise (female)") == "female"
    assert classify_by_name("3/4 sit-up") == "neutral"
    assert classify_by_name("astride jumps (MALE)") == "male"  # case-insensitive


def test_filter_female_strict_drops_male_and_neutral():
    records = [_rec("a (male)", "male"), _rec("b (female)", "female"), _rec("c", "neutral")]
    kept, stats = filter_female(records, include_neutral=False)
    assert [r.id for r in kept] == ["b (female)"]
    assert stats == {"kept_female": 1, "dropped_male": 1, "kept_neutral": 0, "dropped_neutral": 1}


def test_filter_female_include_neutral_keeps_untagged_too():
    records = [_rec("a (male)", "male"), _rec("b (female)", "female"), _rec("c", "neutral")]
    kept, stats = filter_female(records, include_neutral=True)
    assert {r.id for r in kept} == {"b (female)", "c"}
    assert stats["dropped_male"] == 1 and stats["kept_neutral"] == 1
