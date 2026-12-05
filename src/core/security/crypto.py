"""Server-side symmetric encryption and redaction helpers for user BYOK AI keys."""

from __future__ import annotations

import base64
import hashlib
import re

from cryptography.fernet import Fernet, InvalidToken

from src.core.config.settings import settings

_SECRET_PATTERN = re.compile(r"(Bearer\s+\S+|nvapi-[A-Za-z0-9_-]+|sk-[A-Za-z0-9_-]+)", re.IGNORECASE)


def _get_fernet() -> Fernet:
    raw_secret = (settings.ai_key_encryption_secret or "").strip()
    if not raw_secret:
        if settings.environment.lower() == "production":
            msg = "DSA_AI_KEY_ENCRYPTION_SECRET must be configured in production to encrypt BYOK keys."
            raise RuntimeError(msg)
        raw_secret = settings.jwt_secret_key
    digest = hashlib.sha256(raw_secret.encode("utf-8")).digest()
    fernet_key = base64.urlsafe_b64encode(digest)
    return Fernet(fernet_key)


def encrypt_secret(plaintext: str) -> str:
    """Encrypt a plaintext API key using Fernet authenticated encryption."""
    cleaned = plaintext.strip()
    if not cleaned:
        msg = "API key cannot be empty."
        raise ValueError(msg)
    return _get_fernet().encrypt(cleaned.encode("utf-8")).decode("ascii")


def decrypt_secret(ciphertext: str) -> str:
    """Decrypt an encrypted API key using the configured server secret."""
    try:
        return _get_fernet().decrypt(ciphertext.encode("ascii")).decode("utf-8")
    except InvalidToken as exc:
        msg = "Unable to decrypt stored AI credential with current server encryption secret."
        raise ValueError(msg) from exc


def mask_api_key(raw: str) -> str:
    """Return a non-reversible masked representation of an API key."""
    cleaned = raw.strip()
    if len(cleaned) <= 8:
        return "****"
    prefix = cleaned[:6] if "-" in cleaned[:8] else cleaned[:4]
    return f"{prefix}...{cleaned[-4:]}"


def sanitize_provider_error(err: Exception | str) -> str:
    """Strip any bearer/API tokens from upstream provider error messages."""
    text = str(err)
    return _SECRET_PATTERN.sub("[REDACTED]", text)
