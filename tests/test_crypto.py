import os

import pytest

os.environ["ENCRYPTION_KEY"] = "a" * 64  # тестовый ключ


from app.core.crypto import decrypt_secret, encrypt_secret


def test_encrypt_decrypt_roundtrip():
    original = "JBSWY3DPEHPK3PXP"
    encrypted = encrypt_secret(original)
    assert encrypted != original
    assert decrypt_secret(encrypted) == original


def test_encrypted_values_differ():
    """Каждый вызов даёт разный шифротекст из-за случайного nonce."""
    secret = "MYSECRET"
    enc1 = encrypt_secret(secret)
    enc2 = encrypt_secret(secret)
    assert enc1 != enc2
    assert decrypt_secret(enc1) == decrypt_secret(enc2) == secret


def test_wrong_key_raises():
    encrypted = encrypt_secret("test")
    os.environ["ENCRYPTION_KEY"] = "b" * 64
    # Обновляем settings вручную
    from app.config import settings
    settings.encryption_key = "b" * 64
    with pytest.raises(Exception):
        decrypt_secret(encrypted)
    # Восстанавливаем
    settings.encryption_key = "a" * 64
