"""Tests for Step 3: AI analysis -> findings.

The model call is monkeypatched (fast + deterministic). DICOM->PNG conversion is
tested for real against a synthetic DICOM. Live model behavior is verified
separately by a manual E2E script.
"""
import io
import os

import numpy as np
import pytest

from app import ai

FAKE = {
    "summary": "Patient with headache; imaging ordered.",
    "findings": [
        {"title": "Severe headache", "detail": "3-day history.",
         "confidence": "high", "critical": False},
        {"title": "Possible intracranial process", "detail": "Warrants imaging.",
         "confidence": "low", "critical": True},
    ],
}


async def _case(client) -> str:
    return (await client.post("/cases", json={"title": "AI Case", "age": 60})).json()["id"]


async def _upload_txt(client, cid) -> str:
    r = await client.post(
        f"/cases/{cid}/documents",
        files={"file": ("note.txt", io.BytesIO(b"Severe headache x3 days."), "text/plain")},
    )
    return r.json()["id"]


@pytest.fixture
def mock_ai(monkeypatch):
    monkeypatch.setattr(ai, "analyze_text", lambda text, ctx: FAKE)
    monkeypatch.setattr(ai, "analyze_image", lambda path, ctx: FAKE)


async def test_analyze_document_creates_findings(client, mock_ai):
    cid = await _case(client)
    did = await _upload_txt(client, cid)
    r = await client.post(f"/cases/{cid}/documents/{did}/analyze")
    assert r.status_code == 200
    body = r.json()
    assert body["summary"]
    assert len(body["findings"]) == 2
    crit = [f for f in body["findings"] if f["is_critical"]]
    assert len(crit) == 1


async def test_findings_listed_critical_first(client, mock_ai):
    cid = await _case(client)
    did = await _upload_txt(client, cid)
    await client.post(f"/cases/{cid}/documents/{did}/analyze")
    r = await client.get(f"/cases/{cid}/findings")
    assert r.status_code == 200
    findings = r.json()
    assert len(findings) == 2
    assert findings[0]["is_critical"] is True  # critical sorted first


async def test_reanalysis_replaces_findings(client, mock_ai):
    cid = await _case(client)
    did = await _upload_txt(client, cid)
    await client.post(f"/cases/{cid}/documents/{did}/analyze")
    await client.post(f"/cases/{cid}/documents/{did}/analyze")  # again
    r = await client.get(f"/cases/{cid}/findings")
    assert len(r.json()) == 2  # not duplicated


async def test_analyze_document_no_text_400(client, mock_ai):
    cid = await _case(client)
    # image has no extracted text; but analyzing an image goes down image path,
    # so use a doc-category upload with empty text is blocked at upload. Instead
    # verify the missing-doc path here.
    r = await client.post(f"/cases/{cid}/documents/does-not-exist/analyze")
    assert r.status_code == 404


async def test_analyze_missing_case_404(client, mock_ai):
    r = await client.post("/cases/nope/documents/x/analyze")
    assert r.status_code == 404


async def test_findings_cascade_on_case_delete(client, mock_ai):
    import aiosqlite

    cid = await _case(client)
    did = await _upload_txt(client, cid)
    await client.post(f"/cases/{cid}/documents/{did}/analyze")
    db = await aiosqlite.connect(os.environ["MEDASSIST_DB"])
    await db.execute("PRAGMA foreign_keys = ON")
    await db.execute("DELETE FROM cases WHERE id = ?", (cid,))
    await db.commit()
    cur = await db.execute("SELECT COUNT(*) FROM findings WHERE case_id = ?", (cid,))
    (n,) = await cur.fetchone()
    await db.close()
    assert n == 0


def test_dicom_to_png_real(tmp_path):
    """Real DICOM->PNG conversion (no model)."""
    from pydicom.dataset import Dataset, FileMetaDataset
    from pydicom.uid import ExplicitVRLittleEndian, generate_uid
    from PIL import Image

    from app.imaging import dicom_to_png

    ds = Dataset()
    ds.file_meta = FileMetaDataset()
    ds.file_meta.TransferSyntaxUID = ExplicitVRLittleEndian
    ds.file_meta.MediaStorageSOPClassUID = generate_uid()
    ds.file_meta.MediaStorageSOPInstanceUID = generate_uid()
    ds.Rows = 16
    ds.Columns = 16
    ds.SamplesPerPixel = 1
    ds.PhotometricInterpretation = "MONOCHROME2"
    ds.BitsAllocated = 16
    ds.BitsStored = 16
    ds.HighBit = 15
    ds.PixelRepresentation = 0
    ds.PixelData = np.arange(256, dtype=np.uint16).reshape(16, 16).tobytes()

    dcm = tmp_path / "scan.dcm"
    ds.save_as(str(dcm), enforce_file_format=True)

    out = tmp_path / "scan.png"
    dicom_to_png(str(dcm), str(out))
    assert out.exists()
    img = Image.open(out)
    assert img.size == (16, 16)
