"""
Интеграционные тесты API с моком Redis и демо-режимом.
Запуск: pytest tests/test_api.py -v
"""
import os

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

os.environ["ENCRYPTION_KEY"] = "a" * 64
os.environ["DEMO_MODE"] = "true"

from unittest.mock import AsyncMock, patch

from app.main import app

HEADERS = {"Content-Type": "application/json"}


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest_asyncio.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


# ---------- хранилище в памяти для тестов ----------

_store: dict = {}


def make_redis_mock():
    mock = AsyncMock()

    async def get(key):
        return _store.get(key)

    async def set(key, value):
        _store[key] = value

    async def setex(key, ttl, value):
        _store[key] = value

    async def exists(key):
        return 1 if key in _store else 0

    async def delete(*keys):
        for k in keys:
            _store.pop(k, None)

    async def incr(key):
        _store[key] = str(int(_store.get(key, "0")) + 1)
        return int(_store[key])

    async def expire(key, ttl):
        pass

    async def ping():
        return True

    async def rpush(key, value):
        if key not in _store:
            _store[key] = []
        _store[key].append(value)

    async def lrange(key, start, end):
        return _store.get(key, [])

    mock.get = get
    mock.set = set
    mock.setex = setex
    mock.exists = exists
    mock.delete = delete
    mock.incr = incr
    mock.expire = expire
    mock.ping = ping
    mock.rpush = rpush
    mock.lrange = lrange
    return mock


@pytest.fixture(autouse=True)
def reset_store():
    _store.clear()
    yield
    _store.clear()


@pytest.fixture(autouse=True)
def mock_redis(reset_store):
    redis_mock = make_redis_mock()
    with patch("app.storage.redis_client._redis", redis_mock):
        yield redis_mock


@pytest.mark.asyncio
async def test_health(client):
    r = await client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


@pytest.mark.asyncio
async def test_register_user(client):
    r = await client.post("/auth/register", json={"user_id": "alice"})
    assert r.status_code == 201
    data = r.json()
    assert data["user_id"] == "alice"
    assert "<svg" in data["qr_svg"]
    assert data["totp_uri"].startswith("otpauth://")


@pytest.mark.asyncio
async def test_register_duplicate(client):
    await client.post("/auth/register", json={"user_id": "alice"})
    r = await client.post("/auth/register", json={"user_id": "alice"})
    assert r.status_code == 409


@pytest.mark.asyncio
async def test_totp_verify_valid(client):
    from app.core.totp import generate_secret, get_current_code
    from app.core.crypto import encrypt_secret
    import json

    secret = generate_secret()
    encrypted = encrypt_secret(secret)
    _store["user:bob:secret"] = json.dumps({"secret": encrypted, "device_token": ""})

    code = get_current_code(secret)
    r = await client.post("/auth/totp/verify", json={"user_id": "bob", "code": code})
    assert r.status_code == 200
    assert r.json()["success"] is True


@pytest.mark.asyncio
async def test_totp_verify_wrong_code(client):
    from app.core.totp import generate_secret
    from app.core.crypto import encrypt_secret
    import json

    secret = generate_secret()
    encrypted = encrypt_secret(secret)
    _store["user:carol:secret"] = json.dumps({"secret": encrypted, "device_token": ""})

    r = await client.post("/auth/totp/verify", json={"user_id": "carol", "code": "000000"})
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_push_send_and_verify_demo(client):
    await client.post("/auth/register", json={"user_id": "dave"})

    r = await client.post("/auth/push/send", json={"user_id": "dave"})
    assert r.status_code == 200
    assert r.json()["status"] == "demo"

    r2 = await client.get("/auth/demo/pending-push/dave")
    assert r2.status_code == 200
    code = r2.json()["code"]
    assert code is not None and len(code) == 6

    r3 = await client.post("/auth/push/verify", json={"user_id": "dave", "code": code})
    assert r3.status_code == 200
    assert r3.json()["success"] is True


@pytest.mark.asyncio
async def test_push_verify_wrong_code(client):
    await client.post("/auth/register", json={"user_id": "eve"})
    await client.post("/auth/push/send", json={"user_id": "eve"})

    r = await client.post("/auth/push/verify", json={"user_id": "eve", "code": "999999"})
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_user_not_found(client):
    r = await client.post("/auth/totp/verify", json={"user_id": "ghost", "code": "123456"})
    assert r.status_code == 404
