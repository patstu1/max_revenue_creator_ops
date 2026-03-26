"""Fernet encryption for secret system_settings payloads (at-rest)."""

from __future__ import annotations

import base64
import hashlib
import json

from cryptography.fernet import Fernet

from app.config import settings


def _fernet() -> Fernet:
    # Derive a stable 32-byte url-safe key from SECRET_KEY
    digest = hashlib.sha256(settings.SECRET_KEY.encode("utf-8")).digest()
    key = base64.urlsafe_b64encode(digest)
    return Fernet(key)


def encrypt_json_payload(data: dict) -> str:
    raw = json.dumps(data, separators=(",", ":"), sort_keys=True).encode("utf-8")
    return _fernet().encrypt(raw).decode("ascii")


def decrypt_json_payload(token: str) -> dict:
    raw = _fernet().decrypt(token.encode("ascii"))
    return json.loads(raw.decode("utf-8"))
