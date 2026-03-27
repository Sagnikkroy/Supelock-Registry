"""
Registry service tests.
Run: pytest tests/ -v
"""

import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
import base64
import os
import tempfile
import supelock_registry.database as db_module


def make_keypair() -> str:
    """Generate a fresh Ed25519 keypair, return base64_pubkey."""
    private_key = Ed25519PrivateKey.generate()
    pub_bytes = private_key.public_key().public_bytes_raw()
    return base64.b64encode(pub_bytes).decode()


@pytest_asyncio.fixture
async def client():
    # Use a real temp file — aiosqlite :memory: doesn't share state across connections
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        tmp_path = f.name

    # Point the database module at the temp file before the app uses it
    db_module.DB_PATH = tmp_path

    from supelock_registry.main import app
    from supelock_registry.database import init_db

    await init_db()

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c

    # Cleanup temp db
    try:
        os.unlink(tmp_path)
    except Exception:
        pass


@pytest.mark.asyncio
async def test_health(client):
    r = await client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


@pytest.mark.asyncio
async def test_register_actor(client):
    pubkey = make_keypair()
    r = await client.post("/actors/register", json={
        "actor_id": "test-bot-1",
        "public_key": pubkey,
        "label": "Test bot",
    })
    assert r.status_code == 201
    data = r.json()
    assert data["actor_id"] == "test-bot-1"
    assert data["public_key"] == pubkey
    assert "registered successfully" in data["message"]


@pytest.mark.asyncio
async def test_register_duplicate(client):
    pubkey = make_keypair()
    await client.post("/actors/register", json={"actor_id": "dup-bot", "public_key": pubkey})
    r = await client.post("/actors/register", json={"actor_id": "dup-bot", "public_key": pubkey})
    assert r.status_code == 409


@pytest.mark.asyncio
async def test_get_actor(client):
    pubkey = make_keypair()
    await client.post("/actors/register", json={"actor_id": "lookup-bot", "public_key": pubkey})
    r = await client.get("/actors/lookup-bot")
    assert r.status_code == 200
    assert r.json()["public_key"] == pubkey
    assert r.json()["revoked"] is False


@pytest.mark.asyncio
async def test_get_unknown_actor(client):
    r = await client.get("/actors/does-not-exist")
    assert r.status_code == 404


@pytest.mark.asyncio
async def test_revoke_actor(client):
    pubkey = make_keypair()
    await client.post("/actors/register", json={"actor_id": "revoke-bot", "public_key": pubkey})
    r = await client.delete("/actors/revoke-bot")
    assert r.status_code == 200
    assert r.json()["revoked"] is True


@pytest.mark.asyncio
async def test_revoked_actor_returns_410(client):
    pubkey = make_keypair()
    await client.post("/actors/register", json={"actor_id": "gone-bot", "public_key": pubkey})
    await client.delete("/actors/gone-bot")
    r = await client.get("/actors/gone-bot")
    assert r.status_code == 410


@pytest.mark.asyncio
async def test_revoke_already_revoked(client):
    pubkey = make_keypair()
    await client.post("/actors/register", json={"actor_id": "twice-bot", "public_key": pubkey})
    await client.delete("/actors/twice-bot")
    r = await client.delete("/actors/twice-bot")
    assert r.status_code == 409


@pytest.mark.asyncio
async def test_list_actors(client):
    pubkey = make_keypair()
    await client.post("/actors/register", json={
        "actor_id": "list-bot-a", "public_key": pubkey, "owner": "team-x"
    })
    await client.post("/actors/register", json={
        "actor_id": "list-bot-b", "public_key": make_keypair(), "owner": "team-x"
    })
    r = await client.get("/actors?owner=team-x")
    assert r.status_code == 200
    ids = [a["actor_id"] for a in r.json()]
    assert "list-bot-a" in ids
    assert "list-bot-b" in ids


@pytest.mark.asyncio
async def test_invalid_public_key_format(client):
    r = await client.post("/actors/register", json={
        "actor_id": "bad-key-bot",
        "public_key": "notvalidbase64!!",
    })
    assert r.status_code == 422


@pytest.mark.asyncio
async def test_invalid_public_key_length(client):
    short_key = base64.b64encode(b"tooshort").decode()
    r = await client.post("/actors/register", json={
        "actor_id": "short-key-bot",
        "public_key": short_key,
    })
    assert r.status_code == 422


@pytest.mark.asyncio
async def test_invalid_actor_id_chars(client):
    pubkey = make_keypair()
    r = await client.post("/actors/register", json={
        "actor_id": "bad bot name!",
        "public_key": pubkey,
    })
    assert r.status_code == 422