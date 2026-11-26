import base64
import hashlib
import os

from cryptography.fernet import Fernet


def fernet() -> Fernet:
    configured = os.getenv("FERNET_KEY")
    if configured:
        return Fernet(configured.encode())
    local_key = base64.urlsafe_b64encode(
        hashlib.sha256(b"agent-control-plane-local-development-key").digest()
    )
    return Fernet(local_key)


def encrypt_secret(value: str) -> str:
    return fernet().encrypt(value.encode()).decode()


def decrypt_secret(value: str) -> str:
    return fernet().decrypt(value.encode()).decode()
