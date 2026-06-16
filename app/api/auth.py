from fastapi import APIRouter, HTTPException, status

from app.core.crypto import decrypt_secret, encrypt_secret
from app.core.fcm import generate_push_code, send_push_notification
from app.core.totp import generate_qr_svg, generate_secret, get_totp_uri, verify_totp
from app.models.schemas import (
    DemoPushResponse,
    PushSendRequest,
    PushSendResponse,
    PushVerifyRequest,
    RegisterRequest,
    RegisterResponse,
    TOTPVerifyRequest,
    VerifyResponse,
)
from app.storage.redis_client import (
    check_rate_limit,
    delete_push_challenge,
    delete_verification_session,
    get_push_challenge,
    register_user_in_index,
    get_user_secret,
    is_otp_used,
    mark_otp_used,
    save_user_secret,
    add_device,
)

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=RegisterResponse, status_code=status.HTTP_201_CREATED)
async def register_user(body: RegisterRequest):
    """
    Регистрирует пользователя: генерирует TOTP-секрет, шифрует и сохраняет в Redis.
    Возвращает QR-код для Google Authenticator.
    """
    if await get_user_secret(body.user_id):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Пользователь {body.user_id} уже зарегистрирован",
        )

    secret = generate_secret()
    encrypted = encrypt_secret(secret)
    await save_user_secret(body.user_id, encrypted, body.device_token)
    await register_user_in_index(body.user_id)

    if body.device_token:
        await add_device(body.user_id, body.device_token, body.device_label)

    return RegisterResponse(
        user_id=body.user_id,
        qr_svg=generate_qr_svg(body.user_id, secret),
        totp_uri=get_totp_uri(body.user_id, secret),
    )


@router.post("/totp/verify", response_model=VerifyResponse)
async def verify_totp_code(body: TOTPVerifyRequest):
    """
    Проверяет 6-значный TOTP-код.
    Защиты: rate limiting, replay-атаки (blacklist использованных кодов).
    """
    if not await check_rate_limit(body.user_id):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Слишком много попыток. Подождите минуту.",
        )

    user_data = await get_user_secret(body.user_id)
    if not user_data:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Пользователь не найден")

    if await is_otp_used(body.user_id, body.code):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Код уже был использован",
        )

    secret = decrypt_secret(user_data["secret"])
    if not verify_totp(secret, body.code):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Неверный код",
        )

    await mark_otp_used(body.user_id, body.code)
    await delete_verification_session(body.user_id)

    return VerifyResponse(success=True, message="Верификация прошла успешно")


@router.post("/push/send", response_model=PushSendResponse)
async def send_push(body: PushSendRequest):
    """
    Отправляет push-уведомление с кодом подтверждения на устройство пользователя.
    """
    if not await check_rate_limit(body.user_id):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Слишком много запросов",
        )

    user_data = await get_user_secret(body.user_id)
    if not user_data:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Пользователь не найден")

    device_token = user_data.get("device_token", "")
    code = generate_push_code()

    result = await send_push_notification(device_token, body.user_id, code)

    if result["status"] == "demo":
        return PushSendResponse(status="demo", message="Демо-режим: код доступен через /demo/pending-push/{user_id}")

    return PushSendResponse(status="sent", message="Push-уведомление отправлено")


@router.post("/push/verify", response_model=VerifyResponse)
async def verify_push_code(body: PushVerifyRequest):
    """
    Проверяет код из push-уведомления.
    """
    if not await check_rate_limit(body.user_id):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Слишком много попыток",
        )

    stored_code = await get_push_challenge(body.user_id)
    if not stored_code:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Нет активного push-запроса или код истёк",
        )

    if stored_code != body.code:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Неверный код")

    await delete_push_challenge(body.user_id)
    return VerifyResponse(success=True, message="Push-верификация прошла успешно")


@router.get("/demo/pending-push/{user_id}", response_model=DemoPushResponse)
async def get_demo_push(user_id: str):
    """
    Только для демо-режима. Возвращает код, который был бы отправлен на телефон.
    """
    from app.config import settings
    if not settings.demo_mode:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Только в демо-режиме")

    code = await get_push_challenge(user_id)
    if not code:
        return DemoPushResponse(user_id=user_id, code=None, message="Нет активного push-запроса")

    return DemoPushResponse(user_id=user_id, code=code, message="Код который пришёл бы на телефон")
