"""SQLite (aiosqlite) connection and schema for MedAssist.

Local-first, zero-config. DB path is configurable via the MEDASSIST_DB env var
so tests can point at a throwaway file.
"""
import os
from datetime import datetime, timezone

import aiosqlite
from fastapi import HTTPException

DB_PATH = os.environ.get("MEDASSIST_DB", "medassist.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS cases (
    id            TEXT PRIMARY KEY,
    title         TEXT NOT NULL,
    age           INTEGER,
    gender        TEXT NOT NULL DEFAULT 'unspecified',
    brief_history TEXT,
    created_at    TEXT NOT NULL,
    updated_at    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS documents (
    id             TEXT PRIMARY KEY,
    case_id        TEXT NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    filename       TEXT NOT NULL,
    stored_path    TEXT NOT NULL,
    content_type   TEXT,
    size_bytes     INTEGER NOT NULL,
    category       TEXT NOT NULL,          -- 'document' | 'image'
    extracted_text TEXT,                   -- documents only; NULL for images
    created_at     TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_documents_case ON documents(case_id);

CREATE TABLE IF NOT EXISTS findings (
    id          TEXT PRIMARY KEY,
    case_id     TEXT NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    document_id TEXT REFERENCES documents(id) ON DELETE CASCADE,
    title       TEXT NOT NULL,
    detail      TEXT,
    confidence  TEXT NOT NULL DEFAULT 'medium',   -- high | medium | low
    is_critical INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_findings_case ON findings(case_id);
CREATE INDEX IF NOT EXISTS idx_findings_document ON findings(document_id);

CREATE TABLE IF NOT EXISTS messages (
    id         TEXT PRIMARY KEY,
    case_id    TEXT NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    role       TEXT NOT NULL,          -- 'user' | 'assistant'
    content    TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_messages_case ON messages(case_id);

CREATE TABLE IF NOT EXISTS reports (
    case_id    TEXT PRIMARY KEY REFERENCES cases(id) ON DELETE CASCADE,
    content    TEXT NOT NULL,          -- Markdown
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS exercise_plans (
    case_id    TEXT PRIMARY KEY REFERENCES cases(id) ON DELETE CASCADE,
    content    TEXT NOT NULL,          -- JSON: plan fields + selected exercise_ids
    updated_at TEXT NOT NULL
);
"""


async def init_db() -> None:
    """Create tables if they don't exist. Safe to call on every startup."""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.executescript(SCHEMA)
        await db.commit()


async def get_db():
    """FastAPI dependency: yields a row-dict connection, closes it after."""
    db = await aiosqlite.connect(DB_PATH)
    db.row_factory = aiosqlite.Row
    await db.execute("PRAGMA foreign_keys = ON")  # enforce ON DELETE CASCADE
    try:
        yield db
    finally:
        await db.close()


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


async def get_case_or_404(db: aiosqlite.Connection, case_id: str) -> aiosqlite.Row:
    """Shared by every route module that scopes a resource under a case."""
    cur = await db.execute("SELECT * FROM cases WHERE id = ?", (case_id,))
    row = await cur.fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Case not found")
    return row
