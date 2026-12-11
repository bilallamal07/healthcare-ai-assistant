"""Tests for Step 5: Report generation & export."""
import pytest

from app import ai

FAKE_REPORT = (
    "## Summary\n58F with exertional chest pain.\n\n"
    "## Key Findings\n- Elevated troponin\n\n"
    "## Possible Diagnoses\n- Possible ACS\n\n"
    "## Recommendations\n- Cardiology referral\n\n_This is AI assistance._"
)


async def _case(client) -> str:
    return (await client.post("/cases", json={"title": "Report Case", "age": 58})).json()["id"]


@pytest.fixture
def mock_report(monkeypatch):
    monkeypatch.setattr(ai, "generate_report", lambda ctx: FAKE_REPORT)


async def test_get_report_404_before_generate(client):
    cid = await _case(client)
    r = await client.get(f"/cases/{cid}/report")
    assert r.status_code == 404


async def test_generate_report(client, mock_report):
    cid = await _case(client)
    r = await client.post(f"/cases/{cid}/report/generate")
    assert r.status_code == 200
    body = r.json()
    assert body["case_id"] == cid
    assert "## Summary" in body["content"]
    assert body["updated_at"]


async def test_get_after_generate(client, mock_report):
    cid = await _case(client)
    await client.post(f"/cases/{cid}/report/generate")
    r = await client.get(f"/cases/{cid}/report")
    assert r.status_code == 200
    assert "Key Findings" in r.json()["content"]


async def test_edit_report_persists(client, mock_report):
    cid = await _case(client)
    await client.post(f"/cases/{cid}/report/generate")
    edited = "## Summary\nEdited by clinician."
    r = await client.put(f"/cases/{cid}/report", json={"content": edited})
    assert r.status_code == 200
    got = (await client.get(f"/cases/{cid}/report")).json()
    assert got["content"] == edited


async def test_generate_is_upsert(client, mock_report):
    cid = await _case(client)
    await client.post(f"/cases/{cid}/report/generate")
    await client.post(f"/cases/{cid}/report/generate")  # again -> still one row
    import os

    import aiosqlite

    db = await aiosqlite.connect(os.environ["MEDASSIST_DB"])
    (n,) = await (
        await db.execute("SELECT COUNT(*) FROM reports WHERE case_id = ?", (cid,))
    ).fetchone()
    await db.close()
    assert n == 1


async def test_generate_missing_case_404(client, mock_report):
    r = await client.post("/cases/nope/report/generate")
    assert r.status_code == 404


async def test_report_cascade_on_case_delete(client, mock_report):
    import os

    import aiosqlite

    cid = await _case(client)
    await client.post(f"/cases/{cid}/report/generate")
    db = await aiosqlite.connect(os.environ["MEDASSIST_DB"])
    await db.execute("PRAGMA foreign_keys = ON")
    await db.execute("DELETE FROM cases WHERE id = ?", (cid,))
    await db.commit()
    (n,) = await (
        await db.execute("SELECT COUNT(*) FROM reports WHERE case_id = ?", (cid,))
    ).fetchone()
    await db.close()
    assert n == 0


def test_strip_thinking_helper():
    assert ai.strip_thinking("<unused94>thinking<unused95>\n## Summary\nX") == "## Summary\nX"
    assert ai.strip_thinking("## Summary\nX") == "## Summary\nX"
    assert ai.strip_thinking("<unused94>only thinking no end").strip() == ""


def test_strip_code_fence_helper():
    assert ai._strip_code_fence("```markdown\n## Summary\nX\n```") == "## Summary\nX"
    assert ai._strip_code_fence("## Summary\nX") == "## Summary\nX"
