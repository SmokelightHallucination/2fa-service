import json
from typing import Optional

import redis.asyncio as aioredis

from app.config import settings

_redis: Optional[aioredis.Redis] = None


async def get_redis() -> aioredis.Redis:
    global _redis
    if _redis is None:
        _redis = aioredis.from_url(settings.redis_url, decode_responses=True)
    return _redis


async def close_redis() -> None:
    global _redis
    if _redis is not None:
        await _redis.aclose()
        _redis = None


# ---------- секреты пользователей ----------

async def save_user_secret(user_id: str, encrypted_secret: str, device_token: str = "") -> None:
    r = await get_redis()
    payload = json.dumps({"secret": encrypted_secret, "device_token": device_token})
    await r.set(f"user:{user_id}:secret", payload)


async def get_user_secret(user_id: str) -> Optional[dict]:
    r = await get_redis()
    raw = await r.get(f"user:{user_id}:secret")
    return json.loads(raw) if raw else None


async def delete_user_secret(user_id: str) -> None:
    r = await get_redis()
    await r.delete(f"user:{user_id}:secret")


# ---------- индекс всех пользователей ----------

async def register_user_in_index(user_id: str) -> None:
    r = await get_redis()
    await r.sadd("users:index", user_id)


async def remove_user_from_index(user_id: str) -> None:
    r = await get_redis()
    await r.srem("users:index", user_id)


async def get_all_user_ids() -> list[str]:
    r = await get_redis()
    return sorted(await r.smembers("users:index"))


# ---------- сессии верификации ----------

async def create_verification_session(user_id: str, method: str) -> None:
    r = await get_redis()
    await r.setex(
        f"session:{user_id}:verify",
        settings.totp_session_ttl,
        method,
    )


async def get_verification_session(user_id: str) -> Optional[str]:
    r = await get_redis()
    return await r.get(f"session:{user_id}:verify")


async def delete_verification_session(user_id: str) -> None:
    r = await get_redis()
    await r.delete(f"session:{user_id}:verify")


# ---------- push-challenge ----------

async def save_push_challenge(user_id: str, code: str) -> None:
    r = await get_redis()
    await r.setex(f"push:{user_id}:challenge", settings.push_challenge_ttl, code)


async def get_push_challenge(user_id: str) -> Optional[str]:
    r = await get_redis()
    return await r.get(f"push:{user_id}:challenge")


async def delete_push_challenge(user_id: str) -> None:
    r = await get_redis()
    await r.delete(f"push:{user_id}:challenge")


# ---------- защита от replay-атак ----------

async def mark_otp_used(user_id: str, code: str) -> None:
    r = await get_redis()
    await r.setex(f"otp_used:{user_id}:{code}", settings.otp_blacklist_ttl, "1")


async def is_otp_used(user_id: str, code: str) -> bool:
    r = await get_redis()
    return await r.exists(f"otp_used:{user_id}:{code}") == 1


# ---------- rate limiting ----------

async def check_rate_limit(user_id: str) -> bool:
    """Возвращает True если лимит не превышен, False — если заблокирован."""
    r = await get_redis()
    key = f"ratelimit:{user_id}"
    count = await r.incr(key)
    if count == 1:
        await r.expire(key, settings.rate_limit_window)
    return count <= settings.rate_limit_max_attempts


# ---------- список устройств (для админ-панели) ----------

async def add_device(user_id: str, device_token: str, label: str = "") -> None:
    r = await get_redis()
    device = json.dumps({"token": device_token, "label": label})
    await r.rpush(f"user:{user_id}:devices", device)


async def get_devices(user_id: str) -> list[dict]:
    r = await get_redis()
    raw_list = await r.lrange(f"user:{user_id}:devices", 0, -1)
    return [json.loads(item) for item in raw_list]


async def remove_device(user_id: str, device_token: str) -> None:
    r = await get_redis()
    devices = await get_devices(user_id)
    await r.delete(f"user:{user_id}:devices")
    for d in devices:
        if d["token"] != device_token:
            await r.rpush(f"user:{user_id}:devices", json.dumps(d))
