"""Credential encryption and log scrubbing utilities."""

from __future__ import annotations

import base64
import hashlib
import os

from cryptography.fernet import Fernet


def _derive_key() -> bytes:
    """Derive a Fernet key from ANTHROPIC_API_KEY (or a fallback machine ID)."""
    seed = os.environ.get("ANTHROPIC_API_KEY", "") or os.environ.get("HOSTNAME", "local-dev")
    digest = hashlib.sha256(seed.encode()).digest()
    return base64.urlsafe_b64encode(digest)


_fernet = Fernet(_derive_key())


def encrypt(value: str) -> str:
    """Encrypt a plaintext string for storage in the DB."""
    if not value:
        return ""
    return _fernet.encrypt(value.encode()).decode()


def decrypt(token: str) -> str:
    """Decrypt a Fernet token back to plaintext."""
    if not token:
        return ""
    return _fernet.decrypt(token.encode()).decode()


def mask_credentials(text: str, secrets: list[str]) -> str:
    """Replace any credential values in text with '***' before logging."""
    for secret in secrets:
        if secret:
            text = text.replace(secret, "***")
    return text
