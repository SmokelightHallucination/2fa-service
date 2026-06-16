from fastapi import APIRouter, HTTPException, status

from app.models.schemas import DeviceListResponse, DeviceRemoveRequest, UserListResponse, VerifyResponse
from app.storage.redis_client import (
    add_device,
    delete_user_secret,
    get_all_user_ids,
    get_devices,
    get_user_secret,
    remove_device,
    remove_user_from_index,
)

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/users", response_model=UserListResponse)
async def list_users():
    """Возвращает список всех зарегистрированных пользователей."""
    user_ids = await get_all_user_ids()
    users = []
    for uid in user_ids:
        devices = await get_devices(uid)
        users.append({"user_id": uid, "device_count": len(devices)})
    return UserListResponse(users=users, total=len(users))


@router.get("/devices/{user_id}", response_model=DeviceListResponse)
async def list_devices(user_id: str):
    """Возвращает список привязанных устройств пользователя."""
    if not await get_user_secret(user_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Пользователь не найден")

    devices = await get_devices(user_id)
    return DeviceListResponse(user_id=user_id, devices=devices)


@router.post("/devices/add", response_model=VerifyResponse, status_code=status.HTTP_201_CREATED)
async def register_device(user_id: str, device_token: str, label: str = ""):
    """Привязывает новое устройство к пользователю."""
    if not await get_user_secret(user_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Пользователь не найден")

    await add_device(user_id, device_token, label)
    return VerifyResponse(success=True, message=f"Устройство добавлено для {user_id}")


@router.delete("/devices/remove", response_model=VerifyResponse)
async def unregister_device(body: DeviceRemoveRequest):
    """Удаляет устройство пользователя."""
    if not await get_user_secret(body.user_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Пользователь не найден")

    await remove_device(body.user_id, body.device_token)
    return VerifyResponse(success=True, message="Устройство удалено")


@router.delete("/users/{user_id}", response_model=VerifyResponse)
async def delete_user(user_id: str):
    """Полностью удаляет пользователя и его данные из системы."""
    if not await get_user_secret(user_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Пользователь не найден")

    await delete_user_secret(user_id)
    await remove_user_from_index(user_id)
    return VerifyResponse(success=True, message=f"Пользователь {user_id} удалён")
