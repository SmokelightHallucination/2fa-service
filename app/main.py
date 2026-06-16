from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import admin, auth
from app.config import settings
from app.storage.redis_client import close_redis, get_redis


@asynccontextmanager
async def lifespan(app: FastAPI):
    await get_redis()
    yield
    await close_redis()


app = FastAPI(
    title="2FA Service",
    description=(
        "Сервис двухфакторной аутентификации с поддержкой TOTP (RFC 6238) "
        "и push-уведомлений через Firebase Cloud Messaging."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5500", "http://127.0.0.1:5500"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(admin.router)


@app.get("/health", tags=["system"])
async def health_check():
    """Проверка состояния сервиса и подключения к Redis."""
    r = await get_redis()
    await r.ping()
    return JSONResponse(
        content={
            "status": "ok",
            "demo_mode": settings.demo_mode,
            "redis": "connected",
        }
    )
