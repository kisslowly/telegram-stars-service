from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)


def test_password_hash_roundtrip():
    hashed = hash_password("super-secret")
    assert verify_password("super-secret", hashed) is True
    assert verify_password("wrong-password", hashed) is False


def test_access_token_roundtrip():
    token = create_access_token("42", extra_claims={"role": "superadmin"})
    payload = decode_token(token)
    assert payload["sub"] == "42"
    assert payload["type"] == "access"
    assert payload["role"] == "superadmin"


def test_refresh_token_type():
    token = create_refresh_token("42")
    payload = decode_token(token)
    assert payload["type"] == "refresh"
