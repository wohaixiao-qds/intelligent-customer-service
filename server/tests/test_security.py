from app.services.security import (
    create_access_token,
    hash_password,
    parse_access_token,
    verify_password,
)


def test_password_hash_roundtrip() -> None:
    salt, digest = hash_password("Admin@123456")

    assert verify_password("Admin@123456", salt, digest) is True
    assert verify_password("wrong-password", salt, digest) is False


def test_access_token_roundtrip() -> None:
    token, _ = create_access_token(
        {
            "tenant_id": "11111111-1111-1111-1111-111111111111",
            "user_id": "22222222-2222-2222-2222-222222222222",
            "role": "admin",
            "email": "admin@demo.local",
        }
    )

    payload = parse_access_token(token)

    assert payload["tenant_id"] == "11111111-1111-1111-1111-111111111111"
    assert payload["user_id"] == "22222222-2222-2222-2222-222222222222"
    assert payload["role"] == "admin"
