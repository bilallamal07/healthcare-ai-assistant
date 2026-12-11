#!/usr/bin/env python3
"""CLI entry point. Read scripts/exercise_pipeline/README.md first — it
covers why this only ships one real provider, and what "female only" means
given the data that actually exists.

Usage (from the repo root):
    python3 -m scripts.exercise_pipeline.build --out /tmp/exercise-catalog --limit 20
    python3 -m scripts.exercise_pipeline.build --out ./out --gender include-neutral
    python3 -m scripts.exercise_pipeline.build --dry-run          # counts only, no downloads
"""
import argparse
import sys
import tempfile
from pathlib import Path

from .gender import filter_female
from .organize import write_aggregate, write_exercise
from .providers import REGISTRY


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--source", default="free-exercise-db", choices=sorted(REGISTRY))
    p.add_argument("--out", type=Path, default=Path("exercise_pipeline_output"))
    p.add_argument("--limit", type=int, default=None, help="cap on how many source records to process")
    p.add_argument(
        "--gender",
        choices=["female", "include-neutral", "all"],
        default="female",
        help=(
            "'female': keep only name-tagged \"(female)\" records (strict — see README). "
            "'include-neutral': also keep untagged records, whose imagery is unverified. "
            "'all': no gender filtering at all."
        ),
    )
    p.add_argument("--dry-run", action="store_true", help="classify and count only; downloads nothing")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    provider = REGISTRY[args.source]

    print(f"Source: {provider.name}")
    print(f"License: {provider.license} — {provider.license_note}")

    raw_list = provider.list_raw(args.limit)
    print(f"Fetched {len(raw_list)} raw records from {provider.name}.")

    normalized = [provider.to_normalized(r) for r in raw_list]

    if args.gender == "all":
        selected, gender_stats = normalized, {}
    else:
        selected, gender_stats = filter_female(
            normalized, include_neutral=(args.gender == "include-neutral")
        )
    print(f"Gender filter ({args.gender}): {gender_stats or 'skipped'}")
    print(f"{len(selected)} of {len(normalized)} records selected.")

    if args.dry_run:
        print("--dry-run: stopping before any download or file write.")
        return 0

    if not selected:
        print("Nothing selected — nothing to download. Try --gender include-neutral or --gender all.")
        return 0

    catalog_dicts: list[dict] = []
    media_failed = 0
    with tempfile.TemporaryDirectory(prefix="exercise-pipeline-") as tmp:
        raw_by_id = {provider.to_normalized(r).id: r for r in raw_list}
        for i, record in enumerate(selected, start=1):
            raw = raw_by_id[record.id]
            media = provider.fetch_media(raw, Path(tmp) / record.id)
            if not media:
                media_failed += 1
                print(f"  [{i}/{len(selected)}] {record.id}: no media downloaded, skipping")
                continue
            record.media = media
            catalog_dicts.append(write_exercise(args.out, record))
            if i % 50 == 0 or i == len(selected):
                print(f"  [{i}/{len(selected)}] processed")

    agg_path = write_aggregate(args.out, catalog_dicts)

    print()
    print(f"Wrote {len(catalog_dicts)} exercises to {args.out}/catalog/ (media_failed={media_failed}).")
    print(f"Aggregate catalog: {agg_path}")
    print(
        "Every record's provenance and license are in its own metadata.json "
        "(_source / _source_license) and in the aggregate file — check both "
        "before merging anything into backend/exercises-dataset."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
