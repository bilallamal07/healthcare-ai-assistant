# MedAssist Backend (FastAPI)

Local-first API for the Healthcare AI Assistant. **Full core workflow (Steps
1–5):** case intake, document/image upload + parsing, AI analysis → findings,
streaming clinical chat, and report generation/export — plus a **home exercise
plan** (Step 6) built from the `exercises-dataset/` catalog.

## Run

```bash
# 1) model server + frontend — from repo root:
./start_server.sh                       # mlx_vlm.server :8081, frontend :3000

# 2) API — from repo root, in a second terminal:
./start_backend.sh                      # uvicorn --reload, :8000
```

Both scripts check their port first and tell you if it's already taken
(override with `PORT=<free-port>`). See the root [README](../README.md#running-it-each-session)
for the full startup walkthrough and troubleshooting table.

- Docs: http://localhost:8000/docs
- DB: `backend/medassist.db` (override `MEDASSIST_DB`)
- Uploads: `backend/storage/` (override `MEDASSIST_STORAGE`)
- Model endpoint: `MEDASSIST_AI_BASE_URL` (default `http://127.0.0.1:8081/v1`)
- Exercise catalog: `backend/exercises-dataset/` (override `MEDASSIST_EXERCISES_DIR`).
  Not in git (third-party, see the root README); `images/` + `videos/` are served
  as static files at `/exercise-media/{images,videos}/…` when present.

## Endpoints

| Method | Path                                        | Purpose                          |
|--------|---------------------------------------------|----------------------------------|
| GET    | `/health`                                   | liveness                         |
| POST   | `/cases`                                    | create case (intake)             |
| GET    | `/cases` · `/cases/{id}`                    | list / fetch                     |
| PATCH  | `/cases/{id}`                               | partial update                   |
| DELETE | `/cases/{id}`                               | delete case (cascades docs/findings/chat/report + files) |
| POST   | `/cases/{id}/documents`                     | upload (multipart)               |
| GET    | `/cases/{id}/documents`                     | list documents                   |
| POST   | `/cases/{id}/documents/{doc}/analyze`       | AI analysis → findings           |
| GET    | `/cases/{id}/findings`                      | list findings (critical first)   |
| POST   | `/cases/{id}/chat`                          | streaming chat (text/plain)      |
| GET    | `/cases/{id}/messages`                      | conversation history             |
| POST   | `/cases/{id}/report/generate`               | AI-generate report (Markdown)    |
| GET    | `/cases/{id}/report`                        | fetch saved report               |
| PUT    | `/cases/{id}/report`                        | save edited report               |
| POST   | `/cases/{id}/exercise-plan/generate`        | AI prescribes areas/dose → backend picks body-weight exercises |
| GET    | `/cases/{id}/exercise-plan`                 | fetch saved plan (404 if none)   |
| GET    | `/exercise-media/images/…` · `/videos/…`    | exercise thumbnails / GIFs (static) |

Case fields: `title` (required), `age` (0–120), `gender`, `brief_history`.
Uploads: PDF/DOCX/TXT (text extracted) and DICOM/JPG/PNG (DICOM→PNG for vision).

Exercise plan: `ai.plan_exercises` asks MedGemma for JSON (`suitable`, `summary`,
`target_areas`, `avoid_areas`, `count`, `sets`, `reps`, `frequency_per_week`,
`precautions`, `notes`) using only the catalog's body-part/muscle vocabulary; the
context is the case context plus the saved report. `exercises.select_exercises` then
deterministically filters to home-suitable exercises (`home_suitable`: body weight, and no
fixed equipment or high-impact/advanced moves hidden in the instructions — 222 of 325),
excludes avoided areas (body part, target or secondary muscle) and round-robins across
targets. One plan per case (`exercise_plans`,
cascades on case delete); exercise ids are stored and resolved against the catalog on read.

## Test

```bash
cd backend
../.venv/bin/pytest        # 75 tests; AI is mocked (no model server needed)
```
