"""
TOTP по RFC 6238 через библиотеку pyotp.
Окно валидации ±1 интервал (30 сек) — защита от рассинхрона часов.
"""
import io

import pyotp
import qrcode
import qrcode.image.svg


def generate_secret() -> str:
    """Генерирует случайный base32-секрет для нового пользователя."""
    return pyotp.random_base32()


def get_totp_uri(user_id: str, secret: str, issuer: str = "2FA-Service") -> str:
    """Возвращает otpauth:// URI для QR-кода."""
    totp = pyotp.TOTP(secret)
    return totp.provisioning_uri(name=user_id, issuer_name=issuer)


def generate_qr_svg(user_id: str, secret: str) -> str:
    """Генерирует QR-код в формате SVG и возвращает его как строку."""
    uri = get_totp_uri(user_id, secret)
    factory = qrcode.image.svg.SvgImage
    img = qrcode.make(uri, image_factory=factory)
    buffer = io.BytesIO()
    img.save(buffer)
    return buffer.getvalue().decode()


def verify_totp(secret: str, code: str) -> bool:
    """
    Проверяет TOTP-код.
    valid_window=1 допускает одно окно (30 сек) смещения в обе стороны.
    """
    totp = pyotp.TOTP(secret)
    return totp.verify(code, valid_window=1)


def get_current_code(secret: str) -> str:
    """Возвращает текущий 6-значный код (используется в тестах и демо)."""
    return pyotp.TOTP(secret).now()
