from datetime import UTC, datetime, timedelta
from uuid import uuid4

import jwt
import pytest
from fastapi.testclient import TestClient

from api.agent_identity import hash_secret, keys, validate_agent_token
from api.database import SessionLocal
from api.main import app
from api.models import Agent, AgentCredential, AgentVersion, Environment, User
from scripts.seed import ORG_ID


def provision() -> tuple[str, str]:
    secret = "agent-secret"
    with SessionLocal.begin() as session:
        user = session.query(User).filter_by(org_id=ORG_ID).first()
        agent = Agent(
            org_id=ORG_ID,
            name=f"token-agent-{uuid4().hex}",
            owner_user_id=user.id,
        )
        session.add(agent)
        session.flush()
        session.add(
            AgentVersion(
                org_id=ORG_ID,
                agent_id=agent.id,
                version=1,
                environment=Environment.DEV,
                config="{}",
            )
        )
        credential = AgentCredential(
            org_id=ORG_ID,
            agent_id=agent.id,
            client_id=f"client-{agent.id}",
            secret_hash=hash_secret(secret),
        )
        session.add(credential)
        return credential.client_id, secret


def test_token_expiry_signature_org_and_rotation() -> None:
    client_id, secret = provision()
    response = TestClient(app).post(
        "/token", json={"client_id": client_id, "client_secret": secret}
    )
    assert response.status_code == 200
    token = response.json()["access_token"]
    assert validate_agent_token(token, ORG_ID)["env"] == "dev"
    with pytest.raises(jwt.InvalidTokenError):
        validate_agent_token(token, "wrong-org")
    other_key = __import__(
        "cryptography.hazmat.primitives.asymmetric.rsa", fromlist=["rsa"]
    ).generate_private_key(public_exponent=65537, key_size=2048)
    bad = jwt.encode(
        {"iss": "agent-control-plane", "exp": datetime.now(UTC) + timedelta(minutes=1)},
        other_key,
        algorithm="RS256",
        headers={"kid": keys.current_kid},
    )
    with pytest.raises(jwt.InvalidSignatureError):
        validate_agent_token(bad, ORG_ID)
    old_kid = keys.current_kid
    keys.rotate()
    assert old_kid in {
        item["kid"] for item in TestClient(app).get("/.well-known/jwks.json").json()["keys"]
    }
    expired = keys.sign(
        {
            "iss": "agent-control-plane",
            "org_id": ORG_ID,
            "exp": datetime.now(UTC) - timedelta(seconds=1),
        }
    )
    with pytest.raises(jwt.ExpiredSignatureError):
        validate_agent_token(expired, ORG_ID)
