from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
from datetime import UTC, datetime, timedelta

from app.core.config import settings


def hash_password(password: str) -> tuple[str, str]:
    salt = os.urandom(16)
    derived = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        settings.password_hash_iterations,
    )
    return salt.hex(), derived.hex()


def verify_password(password: str, salt_hex: str, expected_hash_hex: str) -> bool:
    salt = bytes.fromhex(salt_hex)
    candidate = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        settings.password_hash_iterations,
    )
    return hmac.compare_digest(candidate.hex(), expected_hash_hex)


def create_access_token(payload: dict[str, object]) -> tuple[str, datetime]:
    expires_at = datetime.now(UTC) + timedelta(minutes=settings.auth_token_expire_minutes)
    token_payload = {**payload, "exp": expires_at.isoformat()}
    encoded_payload = _urlsafe_b64encode(json.dumps(token_payload, separators=(",", ":")).encode())
    signature = _sign(encoded_payload)
    return f"{encoded_payload}.{signature}", expires_at


def parse_access_token(token: str) -> dict[str, object]:
    try:
        encoded_payload, signature = token.split(".", 1)
    except ValueError as exc:
        raise ValueError("Invalid token format") from exc

    if not hmac.compare_digest(signature, _sign(encoded_payload)):
        raise ValueError("Invalid token signature")

    try:
        payload = json.loads(_urlsafe_b64decode(encoded_payload))
    except Exception as exc:  # noqa: BLE001
        raise ValueError("Invalid token payload") from exc

    exp_raw = payload.get("exp")
    if not isinstance(exp_raw, str):
        raise ValueError("Token expiration missing")

    expires_at = datetime.fromisoformat(exp_raw)
    if expires_at < datetime.now(UTC):
        raise ValueError("Token expired")

    return payload


def _sign(encoded_payload: str) -> str:
    digest = hmac.new(
        settings.auth_secret_key.encode("utf-8"),
        encoded_payload.encode("utf-8"),
        hashlib.sha256,
    ).digest()
    return _urlsafe_b64encode(digest)


def _urlsafe_b64encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).decode("utf-8").rstrip("=")


def _urlsafe_b64decode(value: str) -> bytes:
    padding = "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode(f"{value}{padding}".encode())
