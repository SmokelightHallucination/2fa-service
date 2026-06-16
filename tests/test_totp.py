import pyotp

from app.core.totp import (
    generate_qr_svg,
    generate_secret,
    get_current_code,
    get_totp_uri,
    verify_totp,
)


def test_generate_secret_is_valid_base32():
    secret = generate_secret()
    assert len(secret) == 32
    # pyotp принимает только валидный base32
    totp = pyotp.TOTP(secret)
    assert len(totp.now()) == 6


def test_verify_current_code():
    secret = generate_secret()
    code = get_current_code(secret)
    assert verify_totp(secret, code) is True


def test_wrong_code_rejected():
    secret = generate_secret()
    assert verify_totp(secret, "000000") is False


def test_totp_uri_format():
    secret = generate_secret()
    uri = get_totp_uri("user123", secret)
    assert uri.startswith("otpauth://totp/")
    assert "user123" in uri


def test_qr_svg_contains_svg_tag():
    secret = generate_secret()
    svg = generate_qr_svg("user123", secret)
    assert "<svg" in svg
