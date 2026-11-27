from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from api.agent_identity import KeyStore, keys
from gateway.main import app


def signed_token(*, expired: bool = False, org_id: str = "foreign-org") -> str:
    now = datetime.now(UTC)
    return keys.sign(
        {
            "iss": "agent-control-plane",
            "agent_id": "00000000-0000-0000-0000-000000000999",
            "org_id": org_id,
            "env": "dev",
            "iat": now - timedelta(minutes=20) if expired else now,
            "exp": now - timedelta(minutes=10) if expired else now + timedelta(minutes=10),
        }
    )


def test_gateway_rejects_missing_malformed_expired_and_bad_signature_tokens() -> None:
    client = TestClient(app)
    call = {"tool": "github.read_issue", "args": {}}
    assert client.post("/call", json=call).status_code == 401
    assert (
        client.post("/call", json=call, headers={"Authorization": "Bearer not-a-jwt"}).status_code
        == 401
    )
    assert (
        client.post(
            "/call", json=call, headers={"Authorization": f"Bearer {signed_token(expired=True)}"}
        ).status_code
        == 401
    )
    alien = KeyStore().sign(
        {
            "iss": "agent-control-plane",
            "agent_id": "alien",
            "org_id": "foreign-org",
            "env": "dev",
            "exp": datetime.now(UTC) + timedelta(minutes=10),
        }
    )
    assert (
        client.post("/call", json=call, headers={"Authorization": f"Bearer {alien}"}).status_code
        == 401
    )


def test_gateway_scopes_foreign_org_and_rejects_malformed_input() -> None:
    client = TestClient(app)
    foreign = client.post(
        "/call",
        json={"tool": "github.read_issue", "args": {}},
        headers={"Authorization": f"Bearer {signed_token()}"},
    )
    assert foreign.status_code == 404
    malformed = client.post(
        "/call",
        json={"tool": ["not", "a", "string"], "args": "not-an-object"},
        headers={"Authorization": f"Bearer {signed_token()}"},
    )
    assert malformed.status_code == 422
