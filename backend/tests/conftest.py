"""Test fixtures: isolated throwaway SQLite DB + async HTTP client.

MEDASSIST_DB must be set before importing the app so the app binds to the
temp DB rather than the real medassist.db.
"""
import os
import shutil
import tempfile

_TMP = tempfile.gettempdir()
os.environ["MEDASSIST_DB"] = os.path.join(_TMP, "medassist_test.db")
os.environ["MEDASSIST_STORAGE"] = os.path.join(_TMP, "medassist_test_storage")

import pytest  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402

from app.database import init_db  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(autouse=True)
async def fresh_db():
    """Each test starts with an empty database and empty storage dir."""
    path = os.environ["MEDASSIST_DB"]
    if os.path.exists(path):
        os.remove(path)
    storage = os.environ["MEDASSIST_STORAGE"]
    if os.path.exists(storage):
        shutil.rmtree(storage)
    await init_db()
    yield


@pytest.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
