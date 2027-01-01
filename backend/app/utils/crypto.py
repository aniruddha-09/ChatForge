"""Simple encryption for API key storage."""

import base64
import hashlib
import os

from app.core.config import settings


def _derive_key() -> bytes:
    """Derive encryption key from JWT secret."""
    return hashlib.sha256(settings.jwt_secret.encode()).digest()


def encrypt_api_key(plain_key: str) -> str:
    """XOR-encrypt and base64-encode an API key for storage.

    Production systems should use Fernet or a KMS. This keeps
    keys from being stored in plaintext without heavy deps.
    """
    key = _derive_key()
    key_bytes = plain_key.encode()
    encrypted = bytes(b ^ key[i % len(key)] for i, b in enumerate(key_bytes))
    return base64.b64encode(encrypted).decode()


def decrypt_api_key(encrypted_key: str) -> str:
    """Decrypt a stored API key."""
    key = _derive_key()
    encrypted = base64.b64decode(encrypted_key)
    decrypted = bytes(b ^ key[i % len(key)] for i, b in enumerate(encrypted))
    return decrypted.decode()
