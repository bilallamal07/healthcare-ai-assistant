"""Tests for Step 2: Document & Image Upload."""
import io
import os


async def _make_case(client) -> str:
    r = await client.post("/cases", json={"title": "Doc Case"})
    return r.json()["id"]


def _txt() -> bytes:
    return b"Chief complaint: headache. Vitals stable."


def _pdf() -> bytes:
    import fitz

    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "MRI impression: no acute infarct.")
    data = doc.tobytes()
    doc.close()
    return data


def _docx() -> bytes:
    from docx import Document

    doc = Document()
    doc.add_paragraph("Lab result: WBC 11.2, elevated.")
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _png() -> bytes:
    # 1x1 PNG
    import base64

    return base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
    )


async def _upload(client, case_id, name, data, ctype):
    return await client.post(
        f"/cases/{case_id}/documents",
        files={"file": (name, io.BytesIO(data), ctype)},
    )


async def test_upload_txt_extracts_text(client):
    cid = await _make_case(client)
    r = await _upload(client, cid, "note.txt", _txt(), "text/plain")
    assert r.status_code == 201
    body = r.json()
    assert body["filename"] == "note.txt"
    assert body["category"] == "document"
    assert body["has_text"] is True
    assert body["size_bytes"] == len(_txt())


async def test_upload_pdf_extracts_text(client):
    cid = await _make_case(client)
    r = await _upload(client, cid, "scan.pdf", _pdf(), "application/pdf")
    assert r.status_code == 201
    assert r.json()["category"] == "document"
    assert r.json()["has_text"] is True


async def test_upload_docx_extracts_text(client):
    cid = await _make_case(client)
    r = await _upload(
        client,
        cid,
        "labs.docx",
        _docx(),
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )
    assert r.status_code == 201
    assert r.json()["has_text"] is True


async def test_upload_png_is_image_no_text(client):
    cid = await _make_case(client)
    r = await _upload(client, cid, "xray.png", _png(), "image/png")
    assert r.status_code == 201
    body = r.json()
    assert body["category"] == "image"
    assert body["has_text"] is False


async def test_reject_unsupported_type(client):
    cid = await _make_case(client)
    r = await _upload(client, cid, "malware.exe", b"MZ\x90\x00", "application/octet-stream")
    assert r.status_code == 400


async def test_reject_empty_file(client):
    cid = await _make_case(client)
    r = await _upload(client, cid, "empty.txt", b"", "text/plain")
    assert r.status_code == 400


async def test_upload_to_missing_case_404(client):
    r = await _upload(client, "nope", "note.txt", _txt(), "text/plain")
    assert r.status_code == 404


async def test_list_documents(client):
    cid = await _make_case(client)
    await _upload(client, cid, "a.txt", _txt(), "text/plain")
    await _upload(client, cid, "b.png", _png(), "image/png")
    r = await client.get(f"/cases/{cid}/documents")
    assert r.status_code == 200
    assert len(r.json()) == 2


async def test_list_documents_missing_case_404(client):
    r = await client.get("/cases/nope/documents")
    assert r.status_code == 404


async def test_file_written_to_disk(client):
    cid = await _make_case(client)
    r = await _upload(client, cid, "note.txt", _txt(), "text/plain")
    doc_id = r.json()["id"]
    storage = os.environ["MEDASSIST_STORAGE"]
    expected = os.path.join(storage, cid, f"{doc_id}.txt")
    assert os.path.exists(expected)
    with open(expected, "rb") as f:
        assert f.read() == _txt()


async def test_delete_document_removes_row_and_file(client):
    cid = await _make_case(client)
    r = await _upload(client, cid, "note.txt", _txt(), "text/plain")
    doc_id = r.json()["id"]
    path = os.path.join(os.environ["MEDASSIST_STORAGE"], cid, f"{doc_id}.txt")
    assert os.path.exists(path)

    d = await client.delete(f"/cases/{cid}/documents/{doc_id}")
    assert d.status_code == 204
    assert (await client.get(f"/cases/{cid}/documents")).json() == []
    assert not os.path.exists(path)  # file gone from disk


async def test_delete_missing_document_404(client):
    cid = await _make_case(client)
    r = await client.delete(f"/cases/{cid}/documents/nope")
    assert r.status_code == 404


async def test_delete_document_missing_case_404(client):
    r = await client.delete("/cases/nope/documents/whatever")
    assert r.status_code == 404


async def test_delete_document_cascades_findings(client):
    """Deleting a document removes its AI findings (FK cascade)."""
    import aiosqlite

    cid = await _make_case(client)
    doc_id = (await _upload(client, cid, "note.txt", _txt(), "text/plain")).json()["id"]

    db = await aiosqlite.connect(os.environ["MEDASSIST_DB"])
    await db.execute(
        "INSERT INTO findings (id, case_id, document_id, title, confidence, "
        "is_critical, created_at) VALUES (?, ?, ?, ?, 'high', 0, ?)",
        ("f-del", cid, doc_id, "Test finding", "2020-01-01T00:00:00Z"),
    )
    await db.commit()
    await db.close()

    assert (await client.delete(f"/cases/{cid}/documents/{doc_id}")).status_code == 204

    db = await aiosqlite.connect(os.environ["MEDASSIST_DB"])
    cur = await db.execute(
        "SELECT COUNT(*) FROM findings WHERE document_id = ?", (doc_id,)
    )
    (count,) = await cur.fetchone()
    await db.close()
    assert count == 0


async def test_documents_cascade_on_case_delete(client):
    """FK cascade: deleting a case removes its documents (direct DB check)."""
    import aiosqlite

    cid = await _make_case(client)
    await _upload(client, cid, "note.txt", _txt(), "text/plain")

    db = await aiosqlite.connect(os.environ["MEDASSIST_DB"])
    await db.execute("PRAGMA foreign_keys = ON")
    await db.execute("DELETE FROM cases WHERE id = ?", (cid,))
    await db.commit()
    cur = await db.execute(
        "SELECT COUNT(*) FROM documents WHERE case_id = ?", (cid,)
    )
    (count,) = await cur.fetchone()
    await db.close()
    assert count == 0
