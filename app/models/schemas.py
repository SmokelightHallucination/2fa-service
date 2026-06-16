from typing import Literal, Optional

from pydantic import BaseModel, Field


# ---------- регистрация ----------

class RegisterRequest(BaseModel):
    user_id: str = Field(..., min_length=1, max_length=64, examples=["user123"])
    device_token: str = Field(default="", description="FCM токен устройства (опционально)")
    device_label: str = Field(default="", max_length=64, description="Название устройства")


class RegisterResponse(BaseModel):
    user_id: str
    qr_svg: str = Field(description="QR-код для Google Authenticator в формате SVG")
    totp_uri: str = Field(description="otpauth:// URI (резервный способ привязки)")


# ---------- TOTP верификация ----------

class TOTPVerifyRequest(BaseModel):
    user_id: str
    code: str = Field(..., min_length=6, max_length=6, pattern=r"^\d{6}$")


class VerifyResponse(BaseModel):
    success: bool
    message: str


# ---------- Push ----------

class PushSendRequest(BaseModel):
    user_id: str


class PushSendResponse(BaseModel):
    status: Literal["sent", "demo"]
    message: str


class PushVerifyRequest(BaseModel):
    user_id: str
    code: str = Field(..., min_length=6, max_length=6, pattern=r"^\d{6}$")


# ---------- Устройства ----------

class DeviceInfo(BaseModel):
    token: str
    label: str


class DeviceListResponse(BaseModel):
    user_id: str
    devices: list[DeviceInfo]


# ---------- Список пользователей ----------

class UserSummary(BaseModel):
    user_id: str
    device_count: int


class UserListResponse(BaseModel):
    users: list[UserSummary]
    total: int


class DeviceRemoveRequest(BaseModel):
    user_id: str
    device_token: str


# ---------- Демо ----------

class DemoPushResponse(BaseModel):
    user_id: str
    code: Optional[str]
    message: str


# ---------- Общие ошибки ----------

class ErrorResponse(BaseModel):
    detail: str
