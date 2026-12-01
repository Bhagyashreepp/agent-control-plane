"""Generate a throwaway development key that must never be used in production."""

import os
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

ROOT = Path(__file__).resolve().parents[1]
DESTINATION = ROOT / ".local/keys/agent-jwt.pem"


def main() -> None:
    if DESTINATION.exists():
        print("local JWT key already exists")
        return
    DESTINATION.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(DESTINATION.parent, 0o755)
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    DESTINATION.write_bytes(
        private.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )
    # Containers run as non-root users and need to read this local-only bind mount.
    os.chmod(DESTINATION, 0o644)
    print("generated local JWT key")


if __name__ == "__main__":
    main()
