"""Tests for Step 4: Interactive Clinical Chat (streaming mocked)."""
import io

import pytest

from app import ai


async def _case(client) -> str:
    return (
        await client.post("/cases", json={"title": "Chat Case", "age": 58})
    ).json()["id"]


@pytest.fixture
def mock_stream(monkeypatch):
    """Records the messages sent to the model and yields canned tokens."""
    captured: dict = {}

    async def fake(messages):
        captured["messages"] = messages
        for t in ["Monitor ", "the ", "elevated ", "troponin."]:
            yield t

    monkeypatch.setattr(ai, "astream_chat", fake)
    return captured


async def test_messages_empty_initially(client):
    cid = await _case(client)
    r = await client.get(f"/cases/{cid}/messages")
    assert r.status_code == 200
    assert r.json() == []


async def test_chat_streams_and_persists(client, mock_stream):
    cid = await _case(client)
    r = await client.post(f"/cases/{cid}/chat", json={"content": "What should I watch?"})
    assert r.status_code == 200
    assert "troponin" in r.text  # streamed body

    msgs = (await client.get(f"/cases/{cid}/messages")).json()
    assert len(msgs) == 2
    assert msgs[0]["role"] == "user"
    assert msgs[0]["content"] == "What should I watch?"
    assert msgs[1]["role"] == "assistant"
    assert "troponin" in msgs[1]["content"]


async def test_chat_context_includes_document_text(client, mock_stream):
    cid = await _case(client)
    await client.post(
        f"/cases/{cid}/documents",
        files={"file": ("labs.txt", io.BytesIO(b"Troponin I elevated at 0.9"), "text/plain")},
    )
    await client.post(f"/cases/{cid}/chat", json={"content": "Interpret the labs."})
    system_blob = " ".join(
        m["content"] for m in mock_stream["messages"] if m["role"] == "system"
    )
    assert "labs.txt" in system_blob
    assert "Troponin I elevated" in system_blob


async def test_chat_includes_history_on_second_turn(client, mock_stream):
    cid = await _case(client)
    await client.post(f"/cases/{cid}/chat", json={"content": "First question"})
    await client.post(f"/cases/{cid}/chat", json={"content": "Second question"})
    # the model messages for the 2nd turn should contain both user turns
    contents = [m["content"] for m in mock_stream["messages"]]
    assert "First question" in contents
    assert "Second question" in contents
    msgs = (await client.get(f"/cases/{cid}/messages")).json()
    assert len(msgs) == 4  # 2 user + 2 assistant


async def test_chat_missing_case_404(client, mock_stream):
    r = await client.post("/cases/nope/chat", json={"content": "hi"})
    assert r.status_code == 404


async def test_chat_empty_content_422(client, mock_stream):
    cid = await _case(client)
    r = await client.post(f"/cases/{cid}/chat", json={"content": ""})
    assert r.status_code == 422


async def _agen(items):
    for i in items:
        yield i


async def test_strip_thinking_removes_block():
    from app.routes.chat import _strip_thinking

    toks = ["<unused94>", "thought\n", "reasoning here ", "<unused95>", "Final ", "answer."]
    out = "".join([t async for t in _strip_thinking(_agen(toks))])
    assert out == "Final answer."


async def test_strip_thinking_passthrough_when_no_block():
    from app.routes.chat import _strip_thinking

    toks = ["Direct ", "answer ", "no thinking."]
    out = "".join([t async for t in _strip_thinking(_agen(toks))])
    assert out == "Direct answer no thinking."


async def test_messages_cascade_on_case_delete(client, mock_stream):
    import os

    import aiosqlite

    cid = await _case(client)
    await client.post(f"/cases/{cid}/chat", json={"content": "hi"})
    db = await aiosqlite.connect(os.environ["MEDASSIST_DB"])
    await db.execute("PRAGMA foreign_keys = ON")
    await db.execute("DELETE FROM cases WHERE id = ?", (cid,))
    await db.commit()
    (n,) = await (
        await db.execute("SELECT COUNT(*) FROM messages WHERE case_id = ?", (cid,))
    ).fetchone()
    await db.close()
    assert n == 0
