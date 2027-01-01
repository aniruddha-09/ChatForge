import pytest
import asyncio
import os
import tempfile

os.environ["CHATFORGE_DATABASE_URL"] = ""
os.environ["CHATFORGE_JWT_SECRET"] = "test-secret-key-for-testing-only"
os.environ["CHATFORGE_REDIS_URL"] = ""

from app.core.database import init_db, get_db
from app.core.auth import register_user, hash_password
from app.main import app

from httpx import AsyncClient, ASGITransport


@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(autouse=True)
async def setup_db(tmp_path):
    db_path = str(tmp_path / "test.db")
    os.environ["CHATFORGE_DATABASE_URL"] = db_path

    from app.core import config
    config.settings.database_url = db_path

    await init_db()
    yield
    if os.path.exists(db_path):
        os.unlink(db_path)


@pytest.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest.fixture
async def auth_client(client):
    await client.post("/api/auth/register", json={
        "username": "testuser",
        "email": "test@example.com",
        "password": "testpassword123"
    })
    resp = await client.post("/api/auth/login", json={
        "username": "testuser",
        "password": "testpassword123"
    })
    token = resp.json()["access_token"]
    client.headers["Authorization"] = f"Bearer {token}"
    yield client
