# MedAssist Frontend

The web UI for the Healthcare AI Assistant — a 3-panel clinical workspace that talks to
the FastAPI backend. See the [root README](../README.md) for the whole system and
[`backend/README.md`](../backend/README.md) for the API.

## Stack

- **Next.js 16** (App Router) · **React 19**
- **Tailwind CSS v4** (config via `@theme` in `app/globals.css` — no `tailwind.config.js`)
- **TanStack Query** for server state (cases, documents, findings, messages, report)
- **react-dropzone** (uploads) · **jsPDF** (client-side PDF export)
- Font: **Inter** (via `next/font`)

## Run

```bash
npm install
npm run dev        # http://localhost:3000 (falls back to :3001 if 3000 is taken)
```

Requires the **backend on :8000** and the **model server on :8081** running (see root
README). API base URL is set in `.env.local`:

```
NEXT_PUBLIC_API_URL=http://localhost:8000
```

> The backend allows any `localhost` origin via CORS, so the :3001 fallback works too.

## Layout

```
app/
  layout.tsx        # root layout, Inter font, Providers wrapper
  providers.tsx     # TanStack Query client
  page.tsx          # 3-panel shell + selected-case state
  globals.css       # Tailwind v4 + MedAssist design tokens (@theme)
components/
  Sidebar.tsx       # case list + "New Case"
  ContextPanel.tsx  # right panel: patient intake form (Step 1), autosave-on-blur
  Workspace.tsx     # center: tab bar (Chat / Docs / Images / Report)
  DocumentsTab.tsx  # Step 2 upload + Step 3 Analyze + Finding Cards
  FindingCard.tsx   # a single AI finding (confidence + critical styling)
  ChatTab.tsx       # Step 4 streaming clinical chat
  ReportTab.tsx     # Step 5 generate / edit / download (.md, PDF)
lib/
  api.ts            # fetch wrappers incl. streaming chat (ReadableStream)
  types.ts          # shared types mirroring the backend models
```

## Conventions / notes

- Interactive pieces are **Client Components** (`"use client"`); data flows through
  TanStack Query with `["cases"]`, `["case", id]`, `["documents", id]`,
  `["findings", id]`, `["messages", id]`, `["report", id]` keys.
- Forms **autosave on blur** (PATCH/PUT); the editor/report hydrate **once per case id**
  to avoid clobbering in-progress edits.
- Chat streams `text/plain` from the backend and appends tokens live.
- Design tokens (medical blue, AI teal, warn, critical) live in `globals.css` `@theme`.
- **Not used:** shadcn/ui (hand-rolled Tailwind), Turbopack (disabled at scaffold).

## Keep this in sync

Update this file when the stack, component layout, query keys, or env/config change.
