"""
Отправка push-уведомлений через Firebase Cloud Messaging.
При DEMO_MODE=true реальный FCM не вызывается — код сохраняется в Redis
и доступен через GET /demo/pending-push/{user_id}.
"""
import secrets
import string

from app.config import settings

_firebase_initialized = False


def _init_firebase() -> None:
    global _firebase_initialized
    if _firebase_initialized:
        return
    import firebase_admin
    from firebase_admin import credentials
    cred = credentials.Certificate(settings.firebase_credentials_path)
    firebase_admin.initialize_app(cred)
    _firebase_initialized = True


def generate_push_code(length: int = 6) -> str:
    """Генерирует числовой код для push-подтверждения."""
    return "".join(secrets.choice(string.digits) for _ in range(length))


async def send_push_notification(device_token: str, user_id: str, code: str) -> dict:
    """
    Отправляет push с кодом подтверждения.
    В демо-режиме сохраняет код в Redis вместо реальной отправки.
    """
    if settings.demo_mode:
        return await _send_demo_push(user_id, code)
    return await _send_real_push(device_token, user_id, code)


async def _send_real_push(device_token: str, user_id: str, code: str) -> dict:
    from fastapi import HTTPException
    _init_firebase()
    from firebase_admin import exceptions as fb_exceptions
    from firebase_admin import messaging

    message = messaging.Message(
        notification=messaging.Notification(
            title="Подтверждение входа",
            body=f"Ваш код: {code}. Действителен 2 минуты.",
        ),
        data={"user_id": user_id, "code": code, "type": "2fa_challenge"},
        token=device_token,
    )
    try:
        response = messaging.send(message)
        return {"status": "sent", "message_id": response}
    except fb_exceptions.InvalidArgumentError as e:
        raise HTTPException(status_code=400, detail=f"Неверный FCM токен: {e}")
    except fb_exceptions.FirebaseError as e:
        raise HTTPException(status_code=502, detail=f"Ошибка Firebase: {e}")


async def _send_demo_push(user_id: str, code: str) -> dict:
    from app.storage.redis_client import save_push_challenge
    await save_push_challenge(user_id, code)
    return {"status": "demo", "user_id": user_id, "code": code}
