"""Interactive clinical chat (Step 4): streams MedGemma answers grounded in the
case's patient context, documents, and findings. Conversation is persisted."""
import uuid

import aiosqlite
from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from .. import ai
from ..context import build_case_context
from ..database import get_case_or_404, get_db, utc_now_iso
from ..models import ChatRequest, MessageOut

router = APIRouter(prefix="/cases/{case_id}", tags=["chat"])

# MedGemma thinking delimiters. enable_thinking=False usually suppresses these,
# but the model can still emit a reasoning block on complex prompts, so we also
# strip it from the stream as a safety net (keeps only the final answer).
_THINK_START = "<unused94>"
_THINK_END = "<unused95>"


async def _strip_thinking(tokens):
    """Yield only the answer: drop a leading <unused94>…<unused95> thinking block."""
    buf = ""
    state = "deciding"  # deciding -> (thinking | emitting)
    async for tok in tokens:
        if state == "emitting":
            yield tok
            continue
        buf += tok
        if state == "deciding":
            head = buf.lstrip()
            if not head:
                continue
            if _THINK_START.startswith(head[: len(_THINK_START)]) and len(head) < len(_THINK_START):
                continue  # not enough chars yet to decide
            if head.startswith(_THINK_START):
                state = "thinking"
            else:
                state = "emitting"
                yield buf
                buf = ""
                continue
        if state == "thinking":
            idx = buf.find(_THINK_END)
            if idx != -1:
                after = buf[idx + len(_THINK_END):].lstrip()
                buf = ""
                state = "emitting"
                if after:
                    yield after
    # flush trailing non-thinking buffer (no end marker case)
    if state == "emitting" and buf:
        yield buf


@router.get("/messages", response_model=list[MessageOut])
async def list_messages(
    case_id: str, db: aiosqlite.Connection = Depends(get_db)
) -> list[MessageOut]:
    await get_case_or_404(db, case_id)
    rows = await (
        await db.execute(
            "SELECT * FROM messages WHERE case_id = ? ORDER BY created_at", (case_id,)
        )
    ).fetchall()
    return [MessageOut(**dict(r)) for r in rows]


@router.post("/chat")
async def chat(
    case_id: str, req: ChatRequest, db: aiosqlite.Connection = Depends(get_db)
) -> StreamingResponse:
    case = await get_case_or_404(db, case_id)

    # Persist the user turn first so it survives even if generation fails.
    await db.execute(
        "INSERT INTO messages (id, case_id, role, content, created_at) "
        "VALUES (?, ?, 'user', ?, ?)",
        (str(uuid.uuid4()), case_id, req.content, utc_now_iso()),
    )
    await db.commit()

    context = await build_case_context(db, case)
    history = await (
        await db.execute(
            "SELECT role, content FROM messages WHERE case_id = ? ORDER BY created_at",
            (case_id,),
        )
    ).fetchall()

    # One combined system message: MedGemma's (Gemma) chat template rejects two
    # consecutive system messages ("roles must alternate").
    system = f"{ai.CHAT_SYSTEM_PROMPT}\n\nPATIENT CONTEXT\n{context}"
    model_messages = [
        {"role": "system", "content": system},
        *[{"role": h["role"], "content": h["content"]} for h in history],
    ]

    async def generate():
        parts: list[str] = []
        try:
            async for token in _strip_thinking(ai.astream_chat(model_messages)):
                parts.append(token)
                yield token
        except Exception:
            yield "\n\n[The assistant response was interrupted by a server error.]"
        # Persist whatever was generated as the assistant turn.
        full = "".join(parts).strip()
        if full:
            await db.execute(
                "INSERT INTO messages (id, case_id, role, content, created_at) "
                "VALUES (?, ?, 'assistant', ?, ?)",
                (str(uuid.uuid4()), case_id, full, utc_now_iso()),
            )
            await db.commit()

    return StreamingResponse(generate(), media_type="text/plain; charset=utf-8")
