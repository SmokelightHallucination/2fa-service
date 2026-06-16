"""
Шифрование секретных ключей пользователей алгоритмом AES-256-GCM.

Формат зашифрованной строки (base64url):
    <nonce:12 байт> | <ciphertext> | <tag:16 байт>
"""
import base64
import os

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.config import settings


def _get_key() -> bytes:
    raw = settings.encryption_key
    if len(raw) != 64:
        raise ValueError(
            "ENCRYPTION_KEY должен быть 64-символьным hex (32 байта). "
            "Сгенерируйте: python -c \"import secrets; print(secrets.token_hex(32))\""
        )
    return bytes.fromhex(raw)


def encrypt_secret(plaintext: str) -> str:
    """Шифрует строку, возвращает base64url-строку."""
    key = _get_key()
    nonce = os.urandom(12)  # 96-бит nonce для GCM
    aesgcm = AESGCM(key)
    ciphertext = aesgcm.encrypt(nonce, plaintext.encode(), None)
    # nonce + ciphertext(+tag) → base64url
    return base64.urlsafe_b64encode(nonce + ciphertext).decode()


def decrypt_secret(token: str) -> str:
    """Расшифровывает base64url-строку, возвращает исходный plaintext."""
    key = _get_key()
    raw = base64.urlsafe_b64decode(token.encode())
    nonce = raw[:12]
    ciphertext = raw[12:]
    aesgcm = AESGCM(key)
    return aesgcm.decrypt(nonce, ciphertext, None).decode()
