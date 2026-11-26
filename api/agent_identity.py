import base64
import hashlib
import os
import secrets
import threading
from datetime import UTC, datetime, timedelta

import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select

from api.database import SessionLocal
from api.models import Agent, AgentCredential, AgentVersion
from api.permissions import public_route

router = APIRouter(tags=["agent-identity"])


def encode_int(value: int) -> str:
    raw = value.to_bytes((value.bit_length() + 7) // 8, "big")
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


class KeyStore:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._keys: dict[str, rsa.RSAPrivateKey] = {}
        self.current_kid = ""
        key_path = os.getenv("AGENT_JWT_KEY_PATH")
        if key_path and os.path.exists(key_path):
            private = serialization.load_pem_private_key(open(key_path, "rb").read(), password=None)
            kid = hashlib.sha256(
                private.public_key().public_bytes(
                    serialization.Encoding.DER,
                    serialization.PublicFormat.SubjectPublicKeyInfo,
                )
            ).hexdigest()[:16]
            self._keys[kid] = private
            self.current_kid = kid
        else:
            self.rotate()

    def rotate(self) -> str:
        with self._lock:
            kid = secrets.token_hex(8)
            self._keys[kid] = rsa.generate_private_key(public_exponent=65537, key_size=2048)
            self.current_kid = kid
            return kid

    def sign(self, claims: dict[str, object]) -> str:
        key = self._keys[self.current_kid]
        return jwt.encode(claims, key, algorithm="RS256", headers={"kid": self.current_kid})

    def jwks(self) -> dict[str, list[dict[str, str]]]:
        keys = []
        for kid, private in self._keys.items():
            numbers = private.public_key().public_numbers()
            keys.append(
                {
                    "kty": "RSA",
                    "use": "sig",
                    "alg": "RS256",
                    "kid": kid,
                    "n": encode_int(numbers.n),
                    "e": encode_int(numbers.e),
                }
            )
        return {"keys": keys}

    def public_key(self, kid: str):
        return self._keys[kid].public_key()


keys = KeyStore()


def hash_secret(secret: str, salt: bytes | None = None) -> str:
    salt = salt or os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", secret.encode(), salt, 600_000)
    return f"{salt.hex()}:{digest.hex()}"


def verify_secret(secret: str, encoded: str) -> bool:
    salt_hex, expected = encoded.split(":", 1)
    actual = hash_secret(secret, bytes.fromhex(salt_hex)).split(":", 1)[1]
    return secrets.compare_digest(actual, expected)


class TokenRequest(BaseModel):
    client_id: str
    client_secret: str


@router.post("/token", dependencies=[Depends(public_route)])
def issue_token(payload: TokenRequest) -> dict[str, object]:
    with SessionLocal() as session:
        credential = session.scalar(
            select(AgentCredential).where(
                AgentCredential.client_id == payload.client_id, AgentCredential.active.is_(True)
            )
        )
        if credential is None or not verify_secret(payload.client_secret, credential.secret_hash):
            raise HTTPException(status_code=401, detail="invalid agent credentials")
        agent = session.get(Agent, credential.agent_id)
        version = session.scalar(
            select(AgentVersion)
            .where(AgentVersion.agent_id == agent.id)
            .order_by(AgentVersion.version.desc())
        )
        if agent.revoked or version is None:
            raise HTTPException(status_code=403, detail="agent unavailable")
        now = datetime.now(UTC)
        claims = {
            "sub": agent.id,
            "agent_id": agent.id,
            "org_id": agent.org_id,
            "env": version.environment.value,
            "scopes": ["tool:call"],
            "iat": now,
            "exp": now + timedelta(minutes=10),
            "iss": "agent-control-plane",
            "jti": secrets.token_urlsafe(24),
        }
        return {"access_token": keys.sign(claims), "token_type": "bearer", "expires_in": 600}


@router.get("/.well-known/jwks.json", dependencies=[Depends(public_route)])
def jwks() -> dict[str, list[dict[str, str]]]:
    return keys.jwks()


def validate_agent_token(token: str, expected_org: str) -> dict[str, object]:
    header = jwt.get_unverified_header(token)
    claims = jwt.decode(
        token, keys.public_key(header["kid"]), algorithms=["RS256"], issuer="agent-control-plane"
    )
    if claims.get("org_id") != expected_org:
        raise jwt.InvalidTokenError("wrong organization")
    return claims
