# Exercise dataset acquisition pipeline

A Python pipeline that fetches exercise records from an external source,
classifies them by name-tagged gender, and organizes the result into
`category/body_part/equipment/<id>/` folders plus a combined
`data/exercises.json` shaped like `backend/exercises-dataset`'s own file.

**Read this whole file before running it or trusting its output** — three
things about the original request turned out not to be possible as asked,
and the design below reflects what's actually real instead of pretending
otherwise.

## What was asked for, and what's actually true

### 1. LottieFiles is the wrong kind of source

LottieFiles hosts **Lottie** animations — stylized vector/cartoon UI motion
graphics (icon packs, illustrated mascots). Searching it for "exercise" turns
up things like a cartoon trainer doing jumping jacks, not the photographic,
muscle-highlighted demonstration GIFs `backend/exercises-dataset` uses. Mixing
the two styles into one catalog would look broken, not merged. **No
LottieFiles provider is implemented.** If what's actually wanted is cartoon
icons for a different part of the UI (not exercise demonstrations), that's a
different, much simpler task — ask for that specifically.

### 2. Most GitHub "exercise GIF dataset" repos carry a redistribution-restricted license

Searched and checked (2026-09-15): `hasaneyldrm/exercises-dataset` (this is
where `backend/exercises-dataset` already comes from), `azilRababe/Exercises_Dataset`,
`mohamedatef90/exercise-library`, and the `ExerciseDB/exercisedb-api` project
all ultimately trace to **ExerciseDB.io** media (some via Gym Visual).
ExerciseDB.io's own FAQ states its license is for **using the data/GIFs inside
your own app** — it explicitly does **not** permit reselling, sublicensing, or
**republishing the raw files as a downloadable dataset**. An automated scraper
whose entire job is "download these and repackage as a new downloadable
dataset" would be doing precisely what that license prohibits. This is very
likely already a soft spot for the dataset already in this repo (whose own
README hedges with "License: Educational Only") — building tooling to scale
that up is not something to do quietly. **No generic "scrape any GitHub repo"
downloader is implemented**, and none of the GIF-based repos above are used
as a source here.

### 3. "Female only" has no real signal to filter on in any dataset checked

Checked both the dataset already in this repo and the one clearly-licensed
external source below:

| Source | Gender field? | Male/female pairs? | Result |
|---|---|---|---|
| `backend/exercises-dataset` (1,324 records) | No field — only some names end in `(male)`/`(female)` | 29 tagged `(male)`, 4 tagged `(female)`, **1,291 untagged**, **zero exercises have both a male and female version** | Filtering by tag alone leaves 1,295 records, of which 1,291 have *unverified* demonstrator gender — an untagged name is not evidence the image shows a woman |
| `yuhonas/free-exercise-db` (876 records, verified live 2026-09-15) | None at all | None | Every record classifies as "neutral" — strict female-only filtering correctly returns **zero** |

There is no dataset found anywhere that reliably supports "download only the
female-demonstrated version of each exercise." Doing this properly needs
either (a) a human tagging pass, or (b) a vision-classification model looking
at the actual images/GIFs — both bigger, separate projects. This pipeline
implements the **honest, limited version**: a name-tag classifier
(`gender.py`) that returns `"female"` / `"male"` / `"neutral"`, where
`"neutral"` means *unverified*, not *confirmed non-male*. It reports its own
counts every run rather than silently shrinking the dataset. See
`--gender female` vs `--gender include-neutral` below.

## What this pipeline actually does

One real, working, license-clear provider is implemented:
**[`yuhonas/free-exercise-db`](https://github.com/yuhonas/free-exercise-db)**
— 876 exercises, **Unlicense** (genuine public domain, verified against its
`LICENSE.md`), 2 static JPGs per exercise (not an animated GIF — this source
doesn't have any). It is the only source found in this search that is
actually redistributable, as opposed to merely "usable inside an app."

```
scripts/exercise_pipeline/
├── schema.py             # NormalizedExercise — the shape every provider must produce
├── gender.py             # name-tag classifier + filter (see limitation above)
├── organize.py           # category/body_part/equipment/<id>/ layout + metadata.json
├── build.py              # CLI: fetch → normalize → filter → download → organize
├── providers/
│   ├── base.py           # the 3-function contract a new provider implements
│   └── free_exercise_db.py
└── tests/                # 15 tests, no network access — a fake in-memory provider
                           # stands in for the real one (see test_build.py)
```

Adding a second provider means one new file under `providers/` implementing
`list_raw` / `to_normalized` / `fetch_media`, plus one line in
`providers/__init__.py`'s `REGISTRY` — **only after checking its license
actually permits redistribution**, not just in-app use (see finding #2 above).

## Usage

```bash
source .venv/bin/activate      # needs pydantic, already in backend/requirements.txt

# See what you'd get without downloading anything:
python -m scripts.exercise_pipeline.build --dry-run --gender include-neutral

# Strict — only name-tagged "(female)" records (0 for free-exercise-db; see finding #3):
python -m scripts.exercise_pipeline.build --out ./out --gender female

# Looser — also keeps untagged (unverified-gender) records:
python -m scripts.exercise_pipeline.build --out ./out --gender include-neutral --limit 20
```

`--gender all` skips gender filtering entirely. `--limit N` caps how many
source records are processed — always test with a small `--limit` before a
full run (876 records × 2 images is ~1,750 downloads).

## Verifying it actually works

Run 2026-09-15 against the real network, `--limit 5 --gender include-neutral`:
5/5 records downloaded (0 media failures), real JPEGs (verified with `file`),
correct `category/body_part/equipment/id/` folders, each with a matching
`metadata.json`, plus the aggregate `data/exercises.json`. The
`instructions.en == instruction_steps.en joined by spaces` invariant (the same
one `backend/exercises-dataset` guarantees) held on every record. Dry-run
against the full live source confirmed 876/876 records classify "neutral" and
strict `--gender female` correctly returns 0, not a silently-wrong non-zero
number.

Offline: `python -m pytest scripts/exercise_pipeline/tests` (15 tests, no
network — not wired into `scripts/check.sh` since that suite must stay
network-independent; run this one manually after touching the pipeline).

## Integration — what still needs a human decision

This pipeline's output is **not** auto-merged into
`backend/exercises-dataset/data/exercises.json`, on purpose:

1. **No GIFs.** `backend/app/exercises.py` expects every record to have a
   working `gif_url`; this source only ever produces `gif_url: null`
   (`_media_kind: "image"`). Either skip image-only records when merging, or
   extend the loader to fall back to `image` when there's no GIF — that's an
   app-behavior decision, not something to make silently from a data script.
2. **Provenance fields.** Every record carries `_source`, `_source_license`,
   `_media_kind` — not part of the existing schema. Review and decide whether
   to keep them (useful for future audits) or strip them before merging.
3. **No French.** `instructions`/`instruction_steps` only have `"en"`. The
   existing dataset's `"fr"` was hand-translated (see
   `scripts/translate_exercises_fr.py`) — new records need the same treatment
   before they'd match.
