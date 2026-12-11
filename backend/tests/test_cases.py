"""Tests for Step 1: Case Creation & Patient Intake."""


async def test_root_points_to_app_and_docs(client):
    r = await client.get("/")
    assert r.status_code == 200
    body = r.json()
    assert body["app"] == "http://localhost:3000" and body["docs"] == "/docs"


async def test_health(client):
    r = await client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


async def test_create_minimal(client):
    r = await client.post("/cases", json={"title": "Patient X - Neurological Review"})
    assert r.status_code == 201
    body = r.json()
    assert body["id"]
    assert body["title"] == "Patient X - Neurological Review"
    assert body["age"] is None
    assert body["gender"] == "unspecified"  # default
    assert body["brief_history"] is None
    assert body["created_at"] == body["updated_at"]


async def test_create_full(client):
    payload = {
        "title": "Patient Y",
        "age": 54,
        "gender": "female",
        "brief_history": "Chronic migraine, 2y history.",
    }
    r = await client.post("/cases", json=payload)
    assert r.status_code == 201
    body = r.json()
    for k, v in payload.items():
        assert body[k] == v


async def test_create_missing_title(client):
    r = await client.post("/cases", json={"age": 30})
    assert r.status_code == 422


async def test_create_empty_title(client):
    r = await client.post("/cases", json={"title": ""})
    assert r.status_code == 422


async def test_create_age_out_of_range(client):
    r = await client.post("/cases", json={"title": "Z", "age": 150})
    assert r.status_code == 422


async def test_create_invalid_gender(client):
    r = await client.post("/cases", json={"title": "Z", "gender": "martian"})
    assert r.status_code == 422


async def test_list_cases(client):
    await client.post("/cases", json={"title": "A"})
    await client.post("/cases", json={"title": "B"})
    r = await client.get("/cases")
    assert r.status_code == 200
    assert len(r.json()) == 2


async def test_get_case(client):
    created = (await client.post("/cases", json={"title": "A"})).json()
    r = await client.get(f"/cases/{created['id']}")
    assert r.status_code == 200
    assert r.json()["id"] == created["id"]


async def test_get_missing_case(client):
    r = await client.get("/cases/does-not-exist")
    assert r.status_code == 404


async def test_patch_updates_field_and_timestamp(client):
    created = (await client.post("/cases", json={"title": "A"})).json()
    r = await client.patch(f"/cases/{created['id']}", json={"age": 40, "gender": "male"})
    assert r.status_code == 200
    body = r.json()
    assert body["age"] == 40
    assert body["gender"] == "male"
    assert body["title"] == "A"  # untouched
    assert body["updated_at"] >= created["updated_at"]


async def test_patch_invalid_value(client):
    created = (await client.post("/cases", json={"title": "A"})).json()
    r = await client.patch(f"/cases/{created['id']}", json={"age": -5})
    assert r.status_code == 422


async def test_patch_missing_case(client):
    r = await client.patch("/cases/nope", json={"age": 40})
    assert r.status_code == 404


async def test_delete_case(client):
    created = (await client.post("/cases", json={"title": "To delete"})).json()
    r = await client.delete(f"/cases/{created['id']}")
    assert r.status_code == 204
    # gone
    assert (await client.get(f"/cases/{created['id']}")).status_code == 404
    assert (await client.get("/cases")).json() == []


async def test_delete_missing_case(client):
    r = await client.delete("/cases/does-not-exist")
    assert r.status_code == 404


async def test_delete_case_removes_files(client):
    import io
    import os

    created = (await client.post("/cases", json={"title": "With file"})).json()
    cid = created["id"]
    await client.post(
        f"/cases/{cid}/documents",
        files={"file": ("n.txt", io.BytesIO(b"hello"), "text/plain")},
    )
    case_dir = os.path.join(os.environ["MEDASSIST_STORAGE"], cid)
    assert os.path.isdir(case_dir)  # file was stored
    r = await client.delete(f"/cases/{cid}")
    assert r.status_code == 204
    assert not os.path.exists(case_dir)  # files removed from disk
