# Healthcare AI Assistant (MedAssist)

A **local-first** medical AI workspace running Google's **MedGemma 27B (multimodal)**
on Apple Silicon via MLX, behind a custom **Next.js + FastAPI** app. Create a patient
case, upload documents and medical images, get AI-extracted findings, chat with the
model about the case, and export a structured report — all on one machine, no cloud.

> **Status:** Core workflow (Steps 1–5) built and verified end-to-end against the real
> model, plus a home exercise plan (Step 6, verified with a mocked model only so far).
> Backend: 75 passing tests. `scripts/check.sh` + CI cover backend tests, frontend
> typecheck/lint, and a case-creation E2E smoke test.

## Architecture (three-tier, local-only)

```
Next.js 16 (UI, :3000/3001)
      │  HTTP + streaming
FastAPI (backend, :8000)  ── SQLite (medassist.db) + ./storage (files)
      │  OpenAI SDK  →  http://127.0.0.1:8081/v1
mlx-vlm server (:8081)  ──  MedGemma 27B multimodal (4-bit, ~16GB)
```

- **AI engine** — `mlx-community/medgemma-27b-it-4bit` served by **`mlx_vlm.server`**
  (Apple MLX; handles **text and images**). Bound to **loopback only** — nothing is
  exposed to the network.
- **Backend** — FastAPI + async SQLite (`aiosqlite`), document parsing (PyMuPDF /
  python-docx), DICOM→PNG (pydicom), and the OpenAI SDK pointed at the local model.
- **Frontend** — Next.js 16 (App Router) + Tailwind v4 + TanStack Query: a 3-panel
  workspace (Sidebar · Workspace tabs · Patient Context panel). Calm clinical theme in
  light and dark (Light / Dark / System control in the header, remembered per
  browser, applied before first paint so there is no flash). Every text/background
  pair is at least WCAG AA in both themes; status colours (red/amber/green) are
  reserved for meaning. Principles live in [`frontend/AGENTS.md`](frontend/AGENTS.md);
  tokens in `frontend/app/globals.css`.

## Core User Workflow

| Step | What it does | Where |
|------|--------------|-------|
| 1 | **Case creation & patient intake** (title, age, gender, history) | right Context panel |
| 2 | **Document & image upload** — PDF/DOCX/TXT + DICOM/JPG/PNG; text extracted | Docs tab |
| 3 | **AI analysis → Finding Cards** (text + DICOM→PNG vision), confidence + critical flags | Docs tab |
| 4 | **Interactive clinical chat**, streamed, grounded in history + documents + findings | Chat tab |
| 5 | **Report generation & export** (Summary / Key Findings / Possible Diagnoses / Recommendations) → edit → download `.md` / PDF | Report tab |
| 6 | **Home exercise plan** — MedGemma picks areas to train/avoid, dose and precautions from the case + report; the backend selects matching body-weight exercises (GIF, steps) from a 1,324-exercise catalog | Exercises tab |

### How the exercise plan works

The model is never asked to name an exercise, so it cannot invent one. It returns a
small JSON prescription — `target_areas` / `avoid_areas` (restricted to the catalog's
body-part and muscle vocabulary), sets, reps, weekly frequency, precautions, and a
`suitable` flag it can set to `false` when exercise isn't advisable. The backend then
filters `backend/exercises-dataset/data/exercises.json` to **home-suitable** exercises
(body weight, nothing to hang from, nothing to jump off — the catalog's "body weight" tag
alone still includes pull-ups, levers and plyometrics), drops anything touching an
avoided area, and round-robins across the target areas. The plan is stored per case and shown as cards with a thumbnail ↔ GIF toggle and
step-by-step instructions, behind a clinician-review disclaimer. Generate the Report
first: the plan is built around the report's possible diagnoses when one exists.

## What is MedGemma?

MedGemma is a collection of open models from Google, built on the Gemma 3 architecture
and specifically trained for medical text and image comprehension — think of it as Gemma
after medical school and a radiology residency. It ships in **4B (multimodal)** and
**27B (text-only *and* multimodal)** variants. This project uses the **27B multimodal**
model for both strong clinical text reasoning and medical image understanding (chest
X-rays, dermatology, ophthalmology, pathology). Open weights, gated on Hugging Face.

## Why local?

- **Privacy by architecture** — patient data never leaves the machine. No API log, no
  third-party processor. For anything near PHI, "it never left the laptop" is the
  simplest compliance story.
- **Zero per-token cost**, **offline** after the initial ~16GB download, and a **pinned**
  model version that never changes underneath you.

## Requirements

- Apple Silicon Mac (built/tested on M3 Max, 36GB). The 4-bit 27B needs ~16GB RAM
  resident; comfortable alongside the app on 36GB.
- Python 3.13 venv (`.venv`), Node 18+ (built on 22).
- Hugging Face access to `mlx-community/medgemma-27b-it-4bit` (first run downloads ~16GB).

## Repository & privacy

Private GitHub repo: **https://github.com/bilallamal07/healthcare-ai-assistant**

```bash
git clone https://github.com/bilallamal07/healthcare-ai-assistant.git
cd healthcare-ai-assistant
```

Then follow **First-time setup** below.

No patient data or secrets are tracked. `.gitignore` excludes the SQLite DB
(`medassist.db`), uploaded files (`backend/storage/`), DICOM images, all `.env*`
secrets, the venv, `node_modules`, and model weights — nothing near PHI leaves the
machine.

The exercise catalog is **not** included in this repo. It comes from
[hasaneyldrm/exercises-dataset](https://github.com/hasaneyldrm/exercises-dataset), which
is licensed for educational use only. Download it and place it at
`backend/exercises-dataset/` (`data/exercises.json`, plus `images/` and `videos/` for the
thumbnails and GIFs). Without `data/exercises.json` the exercise plan endpoints return
"Exercise catalog not found" and the catalog tests are skipped; without the media the
exercise cards just show broken images.

## First-time setup (once)

Prerequisites: **Apple Silicon Mac**, **Python 3.13**, **Node 18+**, and
[`uv`](https://github.com/astral-sh/uv). Run these from the repo root after cloning:

```bash
# 1. Backend: create the virtualenv and install deps + the model runtime
uv venv --python 3.13 .venv
source .venv/bin/activate
uv pip install -r backend/requirements.txt mlx-vlm

# 2. Download the model (~16GB). Xet disabled + long timeout avoids a known stall;
#    it resumes from disk if the connection drops.
HF_HUB_DISABLE_XET=1 HF_HUB_DOWNLOAD_TIMEOUT=120 \
  hf download mlx-community/medgemma-27b-it-4bit

# 3. Frontend: install deps and point it at the backend
cd frontend && npm install && cp .env.example .env.local && cd ..
```

## Running it (each session)

Three things have to be running at once — the AI model, the backend API, and
the frontend — because that's the three-tier architecture above: the frontend
talks only to the backend, and the backend talks only to the model. Skip any
one of them and the pieces above it can't work, which is the cause of almost
every "it's broken" moment on first run (see **Troubleshooting** below).

They start in **two terminals**, both opened in the repo root, **in this order**:

| Order | Terminal | Runs | Command |
|---|---|---|---|
| **1st** | Terminal 1 | AI model server **+** frontend | `./start_server.sh` |
| **2nd** | Terminal 2 | Backend API | `./start_backend.sh` |

**Fire `start_server.sh` first.** The model is the slowest piece to become
ready (it has ~16GB to load), so starting it first means it's already warming
up while you open the second terminal and run `start_backend.sh`. Starting the
backend first works too — nothing crashes either way, since none of the three
pieces checks the others at startup — but it means an early click in the app
can hit the backend before the model has finished loading and get a 502 (see
**Troubleshooting**). Starting the model first avoids that window. Either way,
nothing works end-to-end until **both** terminals have finished starting.

### Terminal 1 (start this first) — model server + frontend

```bash
./start_server.sh
```

The model takes a few seconds to load (longer the very first time, while it's
still in the Hugging Face cache from setup). You'll see two separate READY
lines as each piece finishes starting — the frontend usually first, the model
last since it has more to load:

```
==> Frontend READY on http://localhost:3000

==> Model server READY on http://127.0.0.1:8081
    Frontend is starting in the background (log: /var/folders/.../medassist-frontend.XXXXXX)
    Start the backend in another terminal, then open the app:
      ./start_backend.sh
    App UI:      http://localhost:3000
    Backend API: http://localhost:8000/docs   (health: /health)
```

**Don't stop here** — that last banner is telling you the next step, not
reporting that everything is ready. The app has nothing to talk to until
Terminal 2 is also running.

### Terminal 2 (start this second) — backend API

```bash
./start_backend.sh
```

It activates the venv and runs `uvicorn app.main:app --reload` for you — same
effect as running that command by hand, just one less thing to remember. Wait
for `Application startup complete` in the output; that's the signal this
terminal is done, there's no separate READY banner here, just that line.
Override the port with `PORT=8001 ./start_backend.sh` if `:8000` is taken.

### Confirm all three are actually up

Before touching the browser, it's worth checking each piece answers — this is
the fastest way to catch a piece that silently failed to start:

| Check | Command | You should see |
|---|---|---|
| Model server | `curl http://127.0.0.1:8081/v1/models` | JSON listing `medgemma-27b-it-4bit` |
| Backend API | `curl http://localhost:8000/health` | `{"status":"ok"}` |
| Frontend | open `http://localhost:3000` | The MedAssist UI, sidebar on the left |

If any of these don't answer, that piece isn't running — go back to its
terminal and check for errors before continuing.

### Using the app

Once all three checks above pass, in the browser at `http://localhost:3000`:

1. Click **+ New Case** and fill in patient details (right Context panel).
2. **Docs** tab → drag in a PDF/DOCX/TXT or a DICOM/JPG/PNG → click **Analyze** to get AI findings.
3. **Chat** tab → ask questions; answers are grounded in the case + documents + findings.
4. **Report** tab → **Generate Report**, edit if needed, then **Download .md** or **PDF**
   (if an exercise plan already exists for the case, it's appended automatically —
   both the preview and the downloads carry it, so one PDF covers diagnosis and
   home exercises together).
5. **Exercises** tab → **Generate home exercise plan** → review areas, dose, precautions and the exercise cards (click a card to play its GIF).

### Stopping

`Ctrl+C` in **Terminal 1** stops both the model server and the frontend — they
share a process group, so nothing is left running on `:3000` and ~16GB of RAM
is freed (the model is intentionally **not** auto-started anywhere else).
`Ctrl+C` in **Terminal 2** stops the backend. Verified: killing the model
server this way leaves no orphaned `next dev` process and no listener on
either port.

### Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| Browser shows **"Cannot reach API. Is the backend running on :8000?"** | Terminal 2 (the backend) was never started, or was closed | Start it: `./start_backend.sh`. Confirm with `curl http://localhost:8000/health`. |
| Clicking **+ New Case** does nothing | Same cause as above — that button calls the backend | Same fix — `./start_backend.sh`. |
| Opening `http://127.0.0.1:8081` or `http://localhost:8000` in a browser shows `{"detail":"Not Found"}` or a plain JSON page | Normal. Neither is the app — they're APIs. `:8081` now shows a small status page (via `backend/model_server.py`); `:8000`'s root returns JSON pointing at `/docs` and the app | Nothing to fix. Open `http://localhost:3000` instead. |
| `Port 8081 is already in use` when running `./start_server.sh` | A previous model server is still running (e.g. from a crashed session) | Either reuse it (skip `start_server.sh`, it's already up) or find and stop the old one: `lsof -ti tcp:8081 \| xargs kill`, then re-run. |
| `Address already in use` on `:8000` when starting the backend | Same as above, for the backend | `./start_backend.sh` already checks this and tells you; either reuse the running one or `lsof -ti tcp:8000 \| xargs kill` then re-run. |
| `start_server.sh` prints `Frontend dev server exited early` | `npm install` was never run in `frontend/` | `cd frontend && npm install`, then re-run `./start_server.sh`. |
| Analysis / Chat / Report / Exercises calls fail with a 502 | The backend can't reach the model server | Confirm Terminal 1 shows `Model server READY` and `curl http://127.0.0.1:8081/v1/models` answers. |

- Backend details & endpoint list: [`backend/README.md`](backend/README.md)
- Build log / decisions / gotchas: [`tasks/todo.md`](tasks/todo.md)

## Testing & CI

One command runs everything — backend tests, frontend typecheck/lint, and an
end-to-end smoke test — instead of running each by hand each session:

```bash
./scripts/check.sh          # full check, including E2E
./scripts/check.sh --fast   # skip E2E — just pytest + tsc + eslint
```

What it does:

- **Backend** — `pytest` (75 tests) against an isolated temp DB. The exercise-plan tests
  use the real catalog JSON with the model mocked; the media-serving test skips itself
  when `images/` is absent (as in CI).
- **Frontend** — `tsc --noEmit` and `eslint`.
- **E2E** — a Playwright test (`frontend/tests/e2e/`) covering case creation → intake
  fields → reload → re-hydration. It reuses your backend on `:8000` if it's already
  running, but the frontend is always a fresh production build+start on `:3100` — a
  long-lived `next dev` can silently stop hydrating new page loads, so "reachable over
  HTTP" isn't proof it's actually interactive. The test deletes the case it creates via
  the API afterward, so it never leaves test data in your real `medassist.db`.

**Scope:** the E2E suite only covers case creation today. It can't cover
analysis/chat/report generation — those need `mlx-vlm` serving MedGemma, which needs
Apple Silicon + MLX and a 16GB model download.

**CI** ([`.github/workflows/check.yml`](.github/workflows/check.yml)) runs the same
`scripts/check.sh` on every push/PR to `main`, on a Linux runner — this job never
touches MLX, so it doesn't need Apple Silicon (only the app itself does).

## Setup notes & gotchas (learned the hard way)

- **Growing the exercise catalog** — `scripts/exercise_pipeline/` is a separate,
  offline-tested pipeline for pulling in more exercises from openly-licensed sources.
  It deliberately does **not** scrape LottieFiles or generic GitHub repos, and it
  cannot reliably produce a "female only" set — its own README explains why, with
  the licensing and gender-data findings behind those calls. Its output needs a
  human review pass before merging into `backend/exercises-dataset/`, it does not
  merge itself.
- **Download this repo with Xet disabled + a longer timeout.** `hf_xet` stalls on this
  repo and the default 10s read timeout crashes long transfers:
  `HF_HUB_DISABLE_XET=1 HF_HUB_DOWNLOAD_TIMEOUT=120 hf download mlx-community/medgemma-27b-it-4bit`
  (retry-on-failure resumes from disk).
- **Broken upstream index.** The repo's `model.safetensors.index.json` references 12
  shards but only 4 exist; `mlx-vlm` globs `*.safetensors` and ignores the index, so
  loading works — don't trust that index.
- **Images use a file path, not base64.** `mlx-vlm`'s `image_url` wants a local file
  path; the backend passes stored file paths (DICOM is converted to PNG first).
- **MedGemma is a "thinking" model.** It can emit a `<unused94>…<unused95>` reasoning
  trace. The backend disables thinking (`enable_thinking=False`) *and* strips it as a
  safety net so chat/report output stays clean.
- **Gemma chat template** rejects two consecutive `system` messages — the backend sends a
  single combined system message.
- **Loopback binding only.** Never start the model server with `--host 0.0.0.0`.
- **Startup problems ("Cannot reach API", a 404 at `:8081` or `:8000`, ports already
  in use)** are covered in **Troubleshooting** under [Running it](#running-it-each-session),
  not here — that's a startup-order issue, not a code gotcha.

## Disclaimer

 **Medical Disclaimer:** This project offers general healthcare professional medical advice and diagnosis but is not a substitute for personalised guidance from a qualified healthcare provider.  Always consult a qualified healthcare professional before making any health-related decisions. For medical emergencies, contact your local emergency services immediately.

## Maintaining this README

Keep this file in sync with the project on every change: update the architecture,
workflow table, quick-start, and gotchas whenever the model, runtime, stack, ports, or
endpoints change. Backend endpoint specifics live in `backend/README.md`; the running
build log lives in `tasks/todo.md`.

## License

MIT, see [LICENSE](LICENSE). This covers the code only; the exercise dataset is third-party
and not included (see above).
