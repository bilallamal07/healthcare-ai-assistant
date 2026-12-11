# Healthcare AI Assistant — Build Progress

## Model / runtime migration
- [x] Remove old text-only model `medgemma-27b-text-it-MLX-4bit` (15GB) — verified gone
- [x] Install `mlx-vlm` 0.6.4 into `.venv` (transformers stays pinned 5.12.1)
- [x] Download `mlx-community/medgemma-27b-it-4bit` (multimodal, ~16GB) — DONE
      Verified: mlx_vlm.load OK (9s), text generation OK (correct UTI answer).
      REPO QUIRK: model.safetensors.index.json is broken upstream (references
      12 shards; only 4 exist). mlx-vlm globs *.safetensors and ignores the
      index, so loading works fine. Do NOT trust the index for this repo.
      NOTE: hf_xet stalls on this repo (0-byte blobs). Must download with
      HF_HUB_DISABLE_XET=1 (classic downloader works, ~2.5-5MB/s).
      ALSO: default 10s read timeout causes httpx.ReadTimeout crashes on this
      flaky connection (lost ~4.5GB partial once). Fix = HF_HUB_DOWNLOAD_TIMEOUT=120
      + auto-retry loop (scratchpad/download_resilient.sh). hf resumes from disk.
      Orphaned xet cache in ~/.cache/huggingface/xet already deleted (5.2GB).
- [ ] Write `mlx-vlm` start script (replace `mlx_lm.server` in start_server.sh)
- [ ] Verify multimodal model serves + accepts an image via OpenAI-style request

## Phase 1 — Core Workspace & Chat
### Step 1: Case Creation & Patient Intake
- [x] FastAPI app + SQLite (aiosqlite), `cases` table
- [x] Pydantic validation (title required, age 0–120, gender enum, brief_history)
- [x] Endpoints: POST/GET/GET{id}/PATCH `/cases` + `/health`
- [x] pytest suite (13 tests) — PASS
- [x] Live-server smoke test (curl) — PASS
- [x] Frontend: Next.js 16 (App Router) 3-panel workspace + right Context Panel
      intake form (title/age/gender/brief_history), autosave-on-blur, TanStack Query
- [x] End-to-end verified via Playwright: create case → edit all fields →
      persist → reload → re-hydrate. Fixed autosave race (hydrate once per case id).
- [ ] Chat interface + streaming (later in Phase 1)

### Step 2: Document & Image Upload
- [x] Backend `documents` table (FK → cases, ON DELETE CASCADE) + storage.py
- [x] POST/GET `/cases/{id}/documents`: multipart upload, type validation
      (PDF/DOCX/TXT/DICOM/JPG/PNG), 50MB cap, saved to storage/{case_id}/{doc_id}
- [x] Text extraction: PDF (PyMuPDF), DOCX (python-docx), TXT — stored now
- [x] Images (dcm/jpg/png) stored only; pixel analysis deferred to Step 3
- [x] Frontend Documents tab: react-dropzone drag&drop + file list; tabs made functional
- [x] pytest 24/24 (13 case + 11 document); Playwright E2E: upload PDF+TXT →
      persisted on disk + DB + text extracted, verified
- [x] AI findings/summaries per document (done in Step 3)

### Step 3: AI Analysis & Processing
- [x] mlx_vlm.server serves the multimodal model on 127.0.0.1:8081 (loopback-only)
- [x] Resolved image format: mlx-vlm image_url takes a LOCAL FILE PATH (not base64)
- [x] Backend: findings table, ai.py (OpenAI SDK -> mlx-vlm, structured JSON),
      imaging.py (DICOM->PNG via pydicom), routes/analysis.py
- [x] POST /cases/{id}/documents/{doc}/analyze  (idempotent, replaces findings)
- [x] GET  /cases/{id}/findings  (critical first)
- [x] Frontend: per-document Analyze button + AI Finding Cards (critical/confidence)
- [x] pytest 31/31 (AI mocked) + real DICOM->PNG unit test
- [x] LIVE model verified: clinical text -> accurate findings (troponin/chest pain
      flagged CRITICAL); DICOM -> PNG -> vision analysis; UI Analyze button E2E
- [x] start_server.sh updated: mlx_vlm.server, multimodal model, loopback bind

### Step 4: Interactive Clinical Chat
- [x] messages table + models (MessageOut, ChatRequest)
- [x] ai.astream_chat (AsyncOpenAI streaming); CHAT_SYSTEM_PROMPT
- [x] routes/chat.py: POST /cases/{id}/chat (streams text/plain), GET /messages
- [x] Context compiled from patient demographics/history + document excerpts + findings
- [x] Conversation persisted (user + assistant turns); restores on reload
- [x] Frontend Chat tab: streaming bubbles, Enter-to-send, live token append
- [x] pytest 40/40 (streaming mocked + _strip_thinking unit tests)
- [x] LIVE verified: streamed answer grounded in context, cites labs.txt, persisted
- FIXES found only via live testing (mocks couldn't catch):
    1. Gemma template rejects two consecutive system msgs -> merged into one.
    2. MedGemma emits <unused94>thought reasoning on complex prompts. Fixed with
       enable_thinking=False (chat_template_kwargs) AND a _strip_thinking stream
       filter as a safety net. NOTE: a stale uvicorn process masked the fix once —
       always hard-restart (pkill -9) when changing backend code.

### Step 5: Report Generation & Export
- [x] reports table (one per case, cascade); extracted shared context.py (chat+reports)
- [x] ai.generate_report (enable_thinking=False + strip_thinking + strip_code_fence)
- [x] routes/reports.py: POST /report/generate, GET /report, PUT /report (upsert)
- [x] Frontend Report tab: Generate/Regenerate, editable markdown, autosave-on-blur
- [x] Download .md (Blob) and Download PDF (jsPDF, dynamic import)
- [x] pytest 49/49; LIVE verified: structured report (Summary/Key Findings/Possible
      Diagnoses/Recommendations), grounded + cites labs; both downloads valid files
- NOTE: model wraps report in ```markdown fence -> stripped via _strip_code_fence.

## ALL 5 CORE WORKFLOW STEPS COMPLETE (1-5). 49 backend tests pass.

## Added after core
- [x] Delete case: DELETE /cases/{id} (FK cascade + removes storage/{case_id} files);
      sidebar ⋯ menu -> "Delete case" with confirm; deselects if the open case is
      deleted. pytest 52/52. Verified via UI (Playwright).

## Nice-to-have (not in core spec)
- document/finding delete endpoints + UI; analysis summary display; Images tab;
  rendered-markdown report preview (currently raw markdown in editor).

Frontend notes:
- Installed Next 16.2.10 / React 19 / Tailwind v4 (not spec's v14; App Router same).
- Skipped shadcn/ui for now (hand-rolled Tailwind) — can add later.
- CORS: backend allows any localhost port (Next falls back to :3001 since Open
  WebUI holds :3000).

## UI/UX polish & disclaimer (this session)
- [x] Fixed clinical-numeral bug: `font-variant-numeric: slashed-zero tabular-nums`
      was silently stripped by Tailwind v4 / Lightning CSS. Re-applied via
      `@apply slashed-zero tabular-nums` on `<body>` (var()-based value survives
      compilation). Verified live: computed value now active.
- [x] App-wide contrast pass (globals.css): lightened `--color-body`
      `#9fb0c3 → #c3d0de` (11.2:1); added solid `--color-muted #9aabbf` (7.5:1)
      and `--color-faint #7f92a6` (5.1:1). Replaced failing `text-body/50|60|70`
      variants (2.9–4.5:1, below WCAG AA) on labels/placeholders/tabs across
      Sidebar, DocumentsTab, ChatTab, ContextPanel, Workspace.
- [x] Chat/Report markdown readability (lib/markdown.tsx): capped measure at
      `max-w-[70ch]` (~66–70 chars/line), bumped prose `text-sm → text-[15px]`,
      bullet markers `marker:text-body/50 → marker:text-muted` (2.9 → 7.5:1),
      blockquote `text-body/80 → text-body`.
- [x] Bold markdown labels → cyan: `strong` `text-heading → text-medical`
      (#22d3ee, 9.7:1) to match the report "Summary" heading. Affects Chat + Report.
- [x] Docs finding titles → cyan (FindingCard): non-critical titles
      `text-heading → text-medical`; CRITICAL findings keep white title + red
      badge so criticality stays dominant.
- [x] Font switch: Atkinson Hyperlegible Next → **Inter** (app/layout.tsx +
      globals.css `--font-inter`). Verified live: Inter loads (no fallback),
      slashed-zero + tabular-nums still render (Inter supports `zero`/`tnum`).
      GOTCHA: Turbopack served a stale CSS bundle (kept old `var(--font-atkinson)`)
      until a content-hash change to globals.css forced a rebuild — `touch` (mtime)
      was NOT enough. If a font/theme change won't "take", edit globals.css content.
- [x] Answer body brightened to near-white (lib/markdown.tsx): `p`/`ul`/`ol`
      `text-body → text-heading` (#eef3f9, 15.7:1). Bold labels stay cyan.
      NOTE: Docs FindingCard detail text left as softer `text-body` (separate component).
- [x] Removed chat medical disclaimer: dropped the "Add a brief reminder that this
      is AI assistance, not a medical diagnosis" instruction from CHAT_SYSTEM_PROMPT
      (backend/app/ai.py). Report + findings disclaimers RETAINED. Backend restarted;
      verified against LIVE model — a fresh "clinical impression" reply has no disclaimer.
- All frontend changes verified via Playwright (computed color/contrast/font);
  `tsc --noEmit` + `eslint` clean. Backend `pytest` 52/52.

## Notes
- Backend lives in `backend/`, reuses the project `.venv`.
- API on :8000 (Next.js dev on :3000, CORS allowed).
- mlx-vlm server will run on :8081 (Docker holds :8080).

## Home exercise plan (exercises-dataset integration) — 2026-09-13
Decisions (confirmed with user): new **Exercises** tab (replaces the "Images"
placeholder) with a manual "Generate home exercise plan" button; MedGemma returns
structured JSON (target/avoid areas, sets/reps/frequency, precautions, suitable flag)
and the **backend deterministically picks exercises** from the catalog — the model
never names an exercise, so it can't hallucinate one; **body weight only** (325
exercises); keep `backend/exercises-dataset/`, delete the duplicate
`frontend/exercises-dataset/`, gitignore `images/` + `videos/` (187 MB), commit only
`data/exercises.json` (~5 MB).

Acceptance criteria:
- [x] `backend/app/exercises.py`: catalog loaded once (lru_cache); `select_exercises()`
      pure + deterministic (equipment filter, avoid filter over body part/target/
      secondary, round-robin over target areas, whole-body fallback).
- [x] `ai.plan_exercises(context, body_parts, targets)` → `exercises.normalize_plan()`
      (bounded ints, lower-cased areas, `suitable` flag); thinking disabled + stripped.
- [x] `exercise_plans` table (1 per case, cascade). POST `/cases/{id}/exercise-plan/generate`,
      GET `/cases/{id}/exercise-plan` (404 before). Context = case context + saved report.
      503 if catalog missing, 502 (type name only) if the model fails.
- [x] Media mounted at `/exercise-media/{images,videos}` with `check_dir=False` so CI
      (media gitignored) still boots. Verified live: jpeg/gif 200, `../` traversal 404,
      `data/` not exposed.
- [x] Frontend `ExercisesTab` + `ExerciseCard`; "Images" placeholder tab → "Exercises".
      Verified via Playwright against a seeded plan: cards render real thumbnails,
      ▶ Play swaps to the GIF, steps expand, chips/precautions/disclaimer shown; empty
      state + "generate the Report first" tip; 502 surfaces as inline error. 0 console
      errors beyond the expected 404s for "no plan/report yet".
- [x] pytest 75/75 (19 new in tests/test_exercises.py), ruff clean, `tsc` + `eslint` clean.
- [x] READMEs (root + backend) updated; `.gitignore` covers dataset media, the 3 MB
      browser HTML, and `._*` AppleDouble files. Only `data/exercises.json` + dataset
      README are new tracked files (~5 MB).
- [ ] NOT verified against the live model (mlx-vlm server was down this session).
      To verify: `./start_server.sh`, open a case with a report, Exercises → Generate.
      Watch for: model ignoring the vocabulary (unknown areas are dropped → whole-body
      fallback) and `suitable:false` on acute cases.
- [x] `frontend/exercises-dataset/` (182 MB duplicate, untracked): user confirmed
      deletion; the bash-safety hook blocks forced recursive deletes, so it was moved
      to ~/.Trash instead (empty Trash to reclaim the space). Backend copy is the
      single source.
- Gotchas: Playwright element/page screenshots time out while a GIF is animating
  (element never "stable") — use accessibility snapshots to assert state instead.
  A stray `python -m http.server` was squatting on 8765 during the first smoke test:
  always confirm the port is free (or read it from the uvicorn log) before trusting curl.

## Exercise dataset: French instead of Italian/Turkish — 2026-09-13
User asked to keep only `en` + `fr` in `backend/exercises-dataset/data/exercises.json`,
removing `it` and `tr` (the dataset never had `fr` to start with). Decided (confirmed
with user): generate French rather than drop to English-only, translating manually
for speed and accuracy after the local MedGemma server proved slow for this volume
(~7 exercises/min at 8 parallel requests => 3h+ for 1,324 exercises; user asked to
translate directly rather than wait on the model).

What changed:
- [x] `data/exercises.json`: `instructions` and `instruction_steps` now hold only
      `en` + `fr` (was `en`/`it`/`tr`) for all 1,324 exercises. File 4.9 MB -> 3.3 MB.
      Verified: every record has exactly `{en, fr}`, step-count parity, and each
      language's paragraph equals its own steps joined by spaces.
- [x] French translated by hand (this session), covering all 4,414 unique English
      steps (1,324 exercises repeat many steps — bench press, curls etc. share
      wording). Spot-checked directional phrasing ("facing away from you", "opposite
      side", "towards vs away") on 8 random risky steps — correct in each case.
- [x] `scripts/translate_exercises_fr.py` (built but NOT the source of the final
      text): a resumable, parallel MedGemma-based translator with a --verify-directions
      second pass. Kept in the repo as a reusable tool for future dataset additions;
      not deleted even though this run's French came from manual translation instead.
- [x] Dataset README: `instructions.fr` field description and sample record's French
      text corrected (no longer claims MedGemma machine-translation); Turkish rows
      replaced with French throughout usage examples and the schema table.
- [x] No backend/frontend code referenced `it`/`tr` (grepped clean) — `exercises.py`
      only ever read `instruction_steps['en']`, so this is a pure data change.
- [x] pytest 75/75 still pass against the new dataset file.
- Not done: no French UI surface yet (ExercisesTab still shows English steps only,
  per the exercise-plan feature spec) — `fr` sits unused in the app for now, ready
  for a future bilingual toggle if the user asks.

## Theme: dark "premium" → light clinical palette — 2026-09-13
User rule: for healthcare_ai_assistant, "modern" = clean, calm, trustworthy,
accessible, low cognitive load — not trendy (now in frontend/AGENTS.md).
Decision: light palette, blue primary (not teal) so brand colour never collides
with green=success; teal reserved for AI content.

- [x] globals.css: tokens swapped (canvas #F8FAFC, card #FFF, card-2 #F1F5F9,
      line #E2E8F0, heading #0F172A, body #334155, muted #475569, faint #64748B,
      medical #2563EB, accent #1D4ED8, ai #0F766E, success #15803D (new token),
      warn #B45309, critical #DC2626). color-scheme light; flat background (gradients
      removed); `glass` is now a solid surface (blur removed); skeleton + scrollbar
      re-tinted for light. Two of the user's suggested values were darkened because
      they fail AA as text on white: warn #D97706 (3.2:1) → #B45309 (5.0:1) and
      success #16A34A (3.3:1) → #15803D (5.0:1). Accent teal #14B8A6 (2.5:1) not
      used as text at all — `ai` uses the text-safe #0F766E.
- [x] 11 component files: 8 glow shadows removed, 9 `bg-white/*` hovers → `bg-card-2`,
      7 `text-slate-950`-on-accent buttons/badges → `text-white`, hover brightness →
      darker blue, Play overlay dark/white without blur, "Saved ✓" + status dot →
      success, high-confidence badge → success (green), low → muted. Every edit was
      applied with an occurrence-count assertion; grep for dark-theme leftovers = none.
- [x] Verified live (Playwright, seeded case): Docs, Exercises, Report tabs rendered;
      computed contrast on the page: muted labels 7.2–7.6:1, primary button 5.2:1,
      finding titles 5.2:1, CRITICAL badge 4.8:1, low badge 6.9:1; 0 console errors.
      Report preview now matches the PDF export (dark text on white).
- [x] tsc + eslint clean; README architecture bullet updated.
- Not done: no dark mode. If an Images tab returns, give only that panel a dark
  canvas (image contrast); the rest stays light. Chat tab not screenshotted, but
  it uses only tokens that were checked (user bubble = white on blue 5.2:1).

## Dark mode — 2026-09-13
- [x] globals.css: single `:root[data-theme="dark"]` block overrides the same tokens
      (canvas #0F172A, card #1E293B, card-2 #273449, line #334155, heading #F1F5F9,
      body #CBD5E1, muted #ADBACD, faint #8E9DB1, medical #60A5FA, accent #93C5FD,
      ai #2DD4BF, success #4ADE80, warn #FBBF24, critical #F87171). New token
      `on-accent` (white / near-black) replaces the 9 `text-white` uses so solid
      buttons and the CRITICAL badge keep contrast in both themes. Skeleton and
      scrollbar derive from `heading` via color-mix. `color-scheme` follows the theme
      (native selects render correctly). White exercise thumbnails dimmed 10% in dark via
      `dark:brightness-90` — a `@custom-variant dark` keyed to `[data-theme="dark"]`
      now exists in globals.css, so any component can use `dark:` utilities.
      GOTCHA: a plain top-level rule `:root[data-theme="dark"] .exercise-media {…}` was
      silently dropped from the compiled CSS by Tailwind v4 (served stylesheet lacked
      it after HMR and after a full dev-server restart, while neighbouring @keyframes/
      @media blocks survived). Prefer `dark:` utilities over ad-hoc selectors.
- [x] lib/theme.ts + components/ThemeToggle.tsx: Light / Dark / System segmented
      control in the header (aria-pressed, role=group). Preference in localStorage
      `medassist-theme` (absent = System); "System" follows prefers-color-scheme live.
- [x] No flash: inline script in app/layout.tsx <head> stamps data-theme before first
      paint (pattern from node_modules/next/dist/docs/.../preventing-flash-before-hydration.md);
      <html data-theme="light" suppressHydrationWarning>.
- BUG FOUND + FIXED during verification: first version read localStorage in a lazy
  useState → React 19 hydration mismatch ("won't be patched up"), so the control
  highlighted "System" while the page was dark. Fixed with useSyncExternalStore +
  a server snapshot of "system"; re-verified: 0 console errors after reload.
- [x] Verified live (Playwright): fresh load → System/light; click Dark → stored +
      applied; reload → dark before paint, Dark highlighted, 0 errors; click System →
      storage cleared. Dark contrast measured on the page: body 16:1, muted 9:1,
      primary button 7.0:1, finding titles 5.8:1, CRITICAL badge 6.5:1, green/amber
      badges 10:1, input text 11:1, placeholder 4.55:1 (AA). Screenshots in scratchpad.
- [x] tsc + eslint clean; README + frontend/AGENTS.md updated.
- Not done: no OS-level test of the System option flipping live (Playwright MCP has
  no media emulation here) — code path is a matchMedia "change" listener.

## start_server.sh: READY banner — 2026-09-13
User saw `GET / 404 Not Found` / `{"detail":"Not Found"}` after starting the model
server and read it as a failure. Nothing was broken (mlx_vlm.server has no route at
`/`; `/v1/models` and completions worked). Fix = communication, not code:
- [x] start_server.sh prints up front that the URL has no web page, and a background
      waiter polls `/v1/models` then prints a READY banner with the exact next
      commands + the three URLs (app :3000, backend /docs :8000, model /v1/models :8081).
      Waiter is killed on exit via trap. `bash -n` clean; banner logic tested against
      the live server.
- [x] README gotcha added for the 404.

## Exercise plan: first LIVE run against MedGemma + selector fix — 2026-09-13
- [x] LIVE verified: POST /exercise-plan/generate with the real model → HTTP 200 in
      33 s; valid JSON; suitable=true; sensible dose (2×10-15, 3/wk), precautions and a
      red-flag "seek care" note; grounded in the seeded report (lumbar strain).
- BUG FOUND by the live run: model asked for areas ['back','abs','glutes','lower legs',
  'cardio']; catalog-order selection returned archer pull-up, back lever and astride
  jumps for a 47F with low back pain. Cause: the dataset's "body weight" tag hides
  fixed-equipment moves (bars/rings/chair) and plyometric/advanced moves; the dataset
  has no difficulty field.
- [x] FIX: `exercises.home_suitable()` keyword filter over name+steps (fixed equipment
      + high-impact/advanced). 325 → 222 home-suitable; every body part still covered.
      Same live plan now selects: back pec stretch, 45° side bend, circular toe touch,
      ankle circles, back-and-forth step, bodyweight squatting row. 3 new tests incl. an
      exact-areas regression; pytest 78/78. UI copy + READMEs no longer say "325".
- Remaining limitation: no difficulty grading exists in the data — the filter is a
  floor. Clinician review stays mandatory (disclaimer in the tab).

## Model server root page — 2026-09-13
User screenshot: browser at http://127.0.0.1:8081 showing {"detail":"Not Found"} and
"fix this error now". Explaining it wasn't enough, so the URL now answers.
- [x] backend/model_server.py: imports mlx_vlm's FastAPI app (via importlib — the
      package re-exports the app object under the name `app`, shadowing the submodule;
      first attempt crashed with AttributeError), adds GET "/" (HTML status page: running,
      loaded model, link to the app at :3000, /health, /v1/models, /docs), then calls
      mlx_vlm.server.cli.main() unchanged. uvicorn's import string "mlx_vlm.server:app"
      resolves to the same object in-process (workers=1, no reload) — verified `is`.
- [x] start_server.sh runs the launcher instead of `python -m mlx_vlm.server`; banner text
      no longer talks about a 404. Verified: real run on :8081 → GET / 200 text/html with
      "model mlx-community/medgemma-27b-it-4bit loaded", /v1/models + /health OK, READY
      banner printed. Also tested the launcher on :8082 with no model.
- [x] backend/app/main.py: GET "/" returns JSON pointing at the app, /docs, /health
      (was the same 404). Test added; pytest 79/79.
- NOTE: the user's own server on :8081 went down mid-way (most likely they re-ran the
  new script while it still had the import bug). I restarted it from my session only to
  verify, then stopped it — they must run ./start_server.sh in their own terminal.

## start_server.sh now also runs the frontend — 2026-09-14
User: "make npm run dev to run inside start_server.sh". Backend stays separate
(it uses --reload and gets noisy interleaved with another long-lived process);
model server + frontend now share one terminal.

- [x] start_server.sh: backgrounds `cd frontend && npm run dev`, output to a temp
      log (path printed at startup) so mlx_vlm's own logs stay readable. Two waiter
      banners: one for the model (existing), one for the frontend (new) — whichever
      is slower to come up prints last; the frontend waiter also detects an early
      exit (e.g. `npm install` never run) and says so instead of looping silently.
- [x] `set -m` added so each backgrounded job gets its own process group; cleanup on
      EXIT kills by **negative PID** (process group), not the bare PID. Needed because
      `npm run dev` isn't the process that ends up on :3000 — it execs a child
      (`next dev` → a further `next-server` process) that a plain `kill $PID` on the
      npm process does not reach, leaving it orphaned holding the port.
      GOTCHA: `mktemp -t name.XXXXXX.log` does NOT substitute XXXXXX on macOS's BSD
      mktemp (it just appends a random suffix to the whole literal string) — an
      explicit path template (`mktemp "$TMPDIR/name.XXXXXX"`) is required instead.
- [x] Verified live: both servers reach 200 (banners print in order), then simulated
      Ctrl+C by sending SIGINT to the model server's foreground PID (what a real
      terminal Ctrl+C targets) — confirmed via `ps -o pid,pgid` that this correctly
      tears down the whole frontend process group (`next dev` + `next-server`, a
      separate PGID from the model server's own): ports 8081 and 3000 both freed,
      zero orphaned Next.js processes.
- [x] README: two-terminal workflow, explains why backend stays separate, and states
      that Ctrl+C on Terminal 1 now also stops the frontend (verified, not assumed).

## README: "Running it" rewritten with troubleshooting — 2026-09-14
User hit two real confusions in a row: opened the app before starting the backend
("Cannot reach API. Is the backend running on :8000?", "+ New Case" did nothing),
then asked to fully document startup. Root cause both times: the model+frontend
banner from start_server.sh says "Start the backend in another terminal" but reads
easily as a completion message if skimmed.
- [x] Rewrote "Running it (each session)": states up front why 3 things must run and
      why skipping one breaks it; a Terminal 1 / Terminal 2 table; sample real output
      for each terminal with an explicit "don't stop here" callout on the banner;
      a 3-row curl/URL checklist to confirm all three are actually up before touching
      the browser; a Troubleshooting table covering exactly the symptoms hit today
      (unreachable API, dead + New Case button, the 404 status pages, port-in-use,
      frontend exiting early, 502s from analysis/chat/report/exercises).
- [x] Trimmed the now-redundant "app is :3000 not the server URLs" gotcha bullet to a
      one-line pointer at the new Troubleshooting section (anchor verified against
      GitHub's heading-slug rules) instead of duplicating it.
- Not a code change; nothing to test beyond re-reading the rendered file.

## Dark-mode chat bubble / buttons unreadable — real bug, fixed — 2026-09-14
User screenshot: a long chat message (patient report + exercise plan text pasted as a
user message) rendered as dark-navy text on medium blue, hard to read; asked for a
black background fix.
- ROOT CAUSE (found by inspecting computed styles on their live running app, not
  guessed from the screenshot): `--color-medical` is intentionally LIGHTER in dark mode
  (#60a5fa) so it stays legible as inline TEXT on dark cards (links, finding titles).
  But 9 places reused that same token as a solid FILL (chat bubble, every `bg-medical`
  primary button, the CRITICAL badge's `bg-critical`) paired with `text-on-accent`,
  which correctly flips to near-black for contrast — technically 7.02:1 (passes WCAG
  AAA) but visually reads as low-contrast/muddy, and breaks the universal
  colored-bubble-plus-white-text convention every other chat app uses.
- FIX: added theme-CONSTANT fill tokens — `--color-medical-fill` (#2563eb),
  `--color-medical-fill-hover` (#1d4ed8), `--color-critical-fill` (#dc2626) — same
  value in both themes. `--color-on-accent` simplified to a single constant white
  (`#ffffff`); it no longer needs to flip since the fills it pairs with never lighten.
  Swapped all 9 `bg-medical`/`bg-critical` + `text-on-accent` pairings (FindingCard,
  ExerciseCard, DocumentsTab, ExercisesTab, Sidebar, ChatTab ×2, ReportTab ×2) to the
  new fill tokens; left the one non-text usage (`Workspace.tsx`'s active-tab underline
  strip) on the theme-adaptive token, since it's fine with no text on it.
- [x] Verified LIVE on the user's own running app/case (not a synthetic reload):
  re-inspected the exact same DOM element that produced the screenshot — computed
  style went from `color: rgb(15,23,42)` on `rgb(96,165,250)` to `color: rgb(255,255,255)`
  on `rgb(37,99,235)` in dark mode; confirmed identical white-on-blue in light mode
  too (fills are now constant); confirmed the "+ New Case" button fixed the same way;
  confirmed the new CSS classes (`.bg-medical-fill`, `.bg-critical-fill`,
  `.hover\:bg-medical-fill-hover`) and their custom properties actually compiled.
- [x] tsc + eslint clean.
- Design principle recorded in frontend/AGENTS.md: a theme-adaptive text token is not
  automatically safe as a solid fill, even when the math passes.

## start_backend.sh — 2026-09-14
User: mirror start_server.sh with a script for Terminal 2 (the backend), since it was
still a manual `source .venv/bin/activate && cd backend && uvicorn ...` command.

- [x] New start_backend.sh: cd to repo root, activate .venv, PORT=${PORT:-8000} with the
      same "already in use" guard + override hint as start_server.sh, prints what it's
      doing and the /docs + /health URLs, then `exec uvicorn app.main:app --reload
      --port "$PORT"` from backend/. No process-group/trap machinery needed here (unlike
      start_server.sh) — uvicorn's --reload reloader handles SIGINT/Ctrl+C cleanly on
      its own worker subprocess; this is the script's only foreground process.
- [x] Verified live: ran the port-in-use guard against the user's actual running backend
      on :8000 (correctly refused, didn't touch it); ran a real instance on :8099 against
      a throwaway DB — /health and /docs both 200 — then sent SIGINT to simulate Ctrl+C
      and confirmed both the reloader and its worker subprocess exited and :8099 freed.
- [x] Updated: root README (Terminal 2 command + its sample-output block + two
      Troubleshooting rows), backend/README.md's Run section, and start_server.sh's own
      printed banner (it used to tell you the raw uvicorn command — now says
      `./start_backend.sh`). `scripts/check.sh`'s E2E backend intentionally stays on raw
      uvicorn (no --reload, its own throwaway DB, reuses an existing backend if present)
      — different job, left untouched.
- [x] bash -n clean on both scripts.

## README: explicit startup order — 2026-09-14
User asked to document which script to fire first. The two-column table already
numbered them 1/2, but the prose right under it said "order doesn't matter" —
contradicted the implied ordering and gave no reason to prefer one, so re-wrote it
as a definitive recommendation instead of a shrug.
- [x] Table gained an explicit "Order" column (1st / 2nd). Added a paragraph:
      fire `start_server.sh` first because the model (~16GB) is the slowest piece
      to become ready, so it's warming up while you open the second terminal —
      starting the backend first doesn't crash anything (no piece checks the
      others at startup) but opens a window where an early click gets a 502
      before the model's done loading. Section headers now read "(start this
      first)" / "(start this second)" for at-a-glance scanning.
- Not a code change. Anchor `#running-it-each-session` still resolves (heading
  text unchanged); heading count unchanged at 19.

## Report export now includes the exercise plan — 2026-09-14
User: once the report is ready, the exercise plan (the "N exercises · body weight
only · updated …" summary + programme + exercise list) should be part of it when
printed/downloaded as PDF.

- [x] New `lib/exercisePlanText.ts`: `exercisePlanMarkdown(plan)` renders the plan as
      one Markdown string — the exact status line already shown in ExercisesTab
      ("N exercises · body weight only · updated <date>"), programme summary, dose/
      target/avoid, precautions, notes, and a numbered exercise list with full steps
      (capitalized for plain-text/PDF, since ExerciseCard's `capitalize` CSS class has
      no equivalent in exported text). If the plan isn't suitable, renders the caution
      note instead of an exercise list. Single source of truth — used identically by
      the preview, the .md download, and the PDF download, so the three can't drift.
- [x] ReportTab.tsx: fetches the plan via the SAME query key ExercisesTab uses
      (`["exercise-plan", caseId]`) — shares its cache, no extra fetch if already
      generated. When a plan exists: (1) preview renders it as a second `<article>`
      card below the report, so native browser Print (Cmd+P) picks it up too, not just
      the two custom download buttons; (2) both "Download .md" and "Download PDF" now
      export `report content + "\n\n" + exercisePlanMarkdown(plan)` instead of the
      report alone. The plan is NOT merged into the editable report `content`/textarea
      or saved via PUT /report — it stays live-generated-and-separate, only joined at
      export/print time, so editing the report can't accidentally duplicate or go
      stale against the Exercises tab's own copy.
- [x] Verified LIVE against the user's own running app and the real case from the
      dark-mode-bug session (report + 6-exercise plan already generated): preview shows
      two article cards, second headed "Home Exercise Plan" with the identical status
      line the user quoted verbatim ("6 exercises · body weight only · updated
      14/09/2026, 09:19:54"); intercepted the actual download Blob for "Download .md"
      (5,345 chars, ends with exercise 6's full steps); clicked "Download PDF", saved
      the real file, and ran `pdftotext` on it — confirmed the PDF's own text ends with
      the same six exercises and their steps, right after the report content.
- [x] tsc + eslint clean. No backend change — plan/report were already two independent
      GET endpoints; this only combines them in the frontend at render/export time.

## scripts/exercise_pipeline/ — exercise-dataset acquisition tool — 2026-09-15
User asked for a Python pipeline to search/download/structure exercise animations
"like exercises-dataset" from LottieFiles + GitHub, organized by category/body
part/equipment, with per-item JSON metadata, female-only (no male). Researched
before building (WebSearch + WebFetch) rather than assume the premise held:

- FINDING 1: LottieFiles has vector/cartoon fitness animations, not the
  photographic muscle-highlight GIFs this project's dataset uses — wrong content
  type entirely. No LottieFiles provider built.
- FINDING 2: the near-identical GitHub "exercise GIF dataset" repos (including
  hasaneyldrm/exercises-dataset — the literal upstream of backend/exercises-dataset)
  trace to ExerciseDB.io/Gym Visual media. ExerciseDB.io's own FAQ: license covers
  use inside your own app, explicitly NOT redistribution as a downloadable dataset.
  A "scrape GitHub, repackage as a new dataset" tool would reproduce that same
  license problem at a larger scale. No generic GitHub scraper built.
- FINDING 3: no dataset checked has real gender data. backend/exercises-dataset
  itself: 29/1324 tagged "(male)", 4/1324 tagged "(female)", 1291 untagged, ZERO
  exercises exist in both a male and female version (verified by script, not
  assumed). The one genuinely open source found, yuhonas/free-exercise-db (Unlicense,
  verified against its LICENSE.md — 876 exercises, static JPGs not GIFs), has no
  gender signal at all — confirmed live, all 876 classify "neutral".
- [x] Built `scripts/exercise_pipeline/` anyway, scoped to what's real: pluggable
      provider architecture (`providers/base.py` — 3-function contract), one working
      provider (`free_exercise_db.py`), a name-tag gender classifier that reports
      "neutral = unverified" rather than silently treating untagged as female
      (`gender.py`), category/body_part/equipment/<id>/ layout + per-exercise
      metadata.json + an aggregate `data/exercises.json` shaped like the existing
      dataset's schema (`organize.py`, `schema.py`), and a CLI (`build.py`,
      `--gender female|include-neutral|all`, `--dry-run`, `--limit`).
- [x] 15 offline unit tests (`scripts/exercise_pipeline/tests/`, fake in-memory
      provider, zero network) — all pass. Not wired into scripts/check.sh: this
      suite must stay network-independent, run it manually after touching the
      pipeline (`python -m pytest scripts/exercise_pipeline/tests`).
- [x] Verified LIVE against the real network (not just the fake provider): dry-run
      against all 876 real free-exercise-db records confirmed 876/876 classify
      neutral and strict `--gender female` correctly returns 0 (not a silently-wrong
      number); a real `--limit 5 --gender include-neutral` run downloaded 5 real
      JPEGs (verified with `file`), wrote correct category/body_part/equipment/id
      folders + matching metadata.json + aggregate file, and the
      instructions.en == steps-joined-by-spaces invariant held on every record.
      ruff clean.
- [x] Deliberately NOT auto-merged into backend/exercises-dataset/data/exercises.json:
      this source has no GIFs (app's exercises.py assumes every record has one),
      no French, and adds `_source`/`_source_license`/`_media_kind` provenance
      fields — three explicit human decisions documented in the pipeline's own
      README rather than made silently by a script.
- [x] Full findings + licensing table + usage + integration notes:
      scripts/exercise_pipeline/README.md. One-line pointer added to root README's
      "Setup notes & gotchas".

## Exercise figure gender: corrected finding + a real fix — 2026-09-15
User pushed back on my earlier claim that the demonstration figures read as
gender-neutral. Right to — I looked again properly instead of repeating myself.

- CORRECTION: comparing a "(female)"-tagged image (2800-BCs0G2F.jpg: longer hair,
  narrower waist, visible bust contour) against an untagged one (0025-EIeI8Vf.jpg:
  short/no hair, flat chest, broad shoulders) shows the DEFAULT figure used across
  the dataset is masculine-coded, not neutral. Only 4 of 1,324 exercises use the
  feminine-coded figure. My earlier "no visible gender" claim was wrong; corrected
  directly with the user rather than left standing.
- CONCRETE BUG FOUND (not hypothetical): 21 of the 222 exercises the app actually
  selects from for a patient's home plan (home_suitable() pool) carry a literal
  "(male)" suffix in their `name` field, plus 1 "(female)". ExerciseCard.tsx and
  lib/exercisePlanText.ts rendered `exercise.name` raw, so a patient's plan could
  show a card titled e.g. "Arms Overhead Full Sit-Up (Male)" — verified by running
  home_suitable() over the real catalog, not assumed.
- [x] FIX: new `frontend/lib/exerciseDisplayName.ts` — `displayExerciseName()`
      strips a trailing "(male)"/"(female)" for display only (regex, case-
      insensitive); underlying data keeps the tag (still useful — see
      scripts/exercise_pipeline/gender.py). Applied in ExerciseCard.tsx (title +
      alt text) and lib/exercisePlanText.ts (the exercise list rendered into the
      Report tab's preview/.md/PDF exports). tsc + eslint clean; regex verified
      against the real affected names.
- NOT fixed by this, because it can't be with code: the illustration style itself
  (the drawn body, not just the text label) still reads male-coded for ~1,291
  untagged exercises. That needs either a licensed illustration set with real
  male/female coverage or commissioned art — a deliberate decision, not a patch.
  Recommended to user: reframe in-app copy ("illustrations show muscle groups;
  the demonstrator does not indicate exercise suitability") as the realistic
  near-term mitigation, on top of this label fix.

## Exercise gender-aware selection + optional GIF plumbing — 2026-09-15
Two small, deliberately dormant plumbing changes so the catalog can later
accept gender-tagged and/or image-only records (e.g. from
scripts/exercise_pipeline/) without further code changes:

- [x] `exercises.py::_record()` now tags every record `gender` (defaults
      `"unisex"` when the raw JSON has no `gender` key, which is every
      current record — behavior unchanged, verified by re-running the
      existing 22 selection/catalog tests unmodified).
- [x] `select_exercises()` takes an optional `patient_gender` kwarg; when set,
      each target bucket prefers exercises tagged for that gender (or
      "unisex"), falling back to the full bucket. `routes/exercises.py`
      passes the case's own `gender` column in. No-op today since nothing is
      tagged yet. `ExerciseOut.gender` / `Exercise.gender` (frontend) added
      for API parity.
- [x] Resolved integration blocker #1 from `scripts/exercise_pipeline/README.md`
      ("no GIFs" — that source's records carry `gif_url: null`, which the old
      `_record()` would have interpolated straight into a broken
      `/exercise-media/None` URL, not a crash). `gif_url` is now
      `Optional[str]`/`string | null` end-to-end (models.py, types.ts);
      `_record()` stores `None` when absent. `ExerciseCard.tsx` renders a
      plain static image (no play/still toggle, no button wrapper) when
      `gif_url` is null; unchanged for GIF-bearing records.
- [x] 2 new backend tests (`test_record_gif_url_none_for_image_only_source`,
      `test_record_gif_url_built_when_present`); full backend suite 81/81;
      frontend `tsc --noEmit` + `eslint` on the changed files both clean.
- NOT done (deliberately): did not run `scripts/exercise_pipeline/build.py`
  or merge any new records into `exercises.json`. Blockers #2 (provenance
  fields) and #3 (no French) from that pipeline's README are still open
  human decisions.

## Frontend dependency security bump — 2026-12-01
Weekly `frontend-vulnerability-check` (Monday cron) had failed on every run
since at least 2026-10-12: newly disclosed advisories against the pinned
deps, no code changes since 2026-09-17. Run 46480767589 reported 12 vulns
(1 critical, 3 high, 7 moderate, 1 low).

- [x] `next` + `eslint-config-next` 16.3.5 → 16.4.6 (exact pins kept;
      fixes the critical Next.js RCE/cache-poisoning advisories)
- [x] `npm audit fix` for transitive deps: sharp 0.35.6, zod 4.6.7,
      source-map-js 1.3.0, @typescript-eslint/* (lockfile only)
- [x] `npm audit --audit-level=high` → 0 vulnerabilities (exit 0)
- [x] backend pytest 81/81, `tsc --noEmit` clean, `eslint` exit 0,
      `next build` OK, Playwright E2E 1/1 (fresh backend on :8001)
- NOTE: local Playwright needed `npx playwright install chromium`
  (headless shell v1228 was missing from the cache; CI installs its own).
