from uuid import uuid4

from fastapi.testclient import TestClient

from api.agent_identity import keys
from api.database import SessionLocal
from api.models import (
    Agent,
    AuditLog,
    Environment,
    Grant,
    Tool,
    ToolCredential,
    ToolVersion,
    User,
)
from api.secrets import encrypt_secret
from gateway.main import app
from scripts.seed import ORG_ID


def token(agent_id: str) -> str:
    from datetime import UTC, datetime, timedelta

    now = datetime.now(UTC)
    return keys.sign(
        {
            "iss": "agent-control-plane",
            "agent_id": agent_id,
            "org_id": ORG_ID,
            "env": "dev",
            "scopes": ["tool:call"],
            "iat": now,
            "exp": now + timedelta(minutes=10),
        }
    )


def test_granted_is_200_and_no_grant_is_403() -> None:
    suffix = uuid4().hex
    with SessionLocal.begin() as session:
        user = session.query(User).filter_by(org_id=ORG_ID).first()
        granted = Agent(org_id=ORG_ID, name=f"granted-agent-{suffix}", owner_user_id=user.id)
        denied = Agent(org_id=ORG_ID, name=f"denied-agent-{suffix}", owner_user_id=user.id)
        tool_name = f"gateway.test-{suffix}"
        tool = Tool(org_id=ORG_ID, name=tool_name)
        session.add_all([granted, denied, tool])
        session.flush()
        session.add(
            ToolVersion(
                org_id=ORG_ID,
                tool_id=tool.id,
                version=1,
                risk_tier="read",
                endpoint="mock://github.read_issue",
            )
        )
        session.add(
            Grant(org_id=ORG_ID, agent_id=granted.id, tool_id=tool.id, environment=Environment.DEV)
        )
        granted_id, denied_id = granted.id, denied.id
    client = TestClient(app)
    body = {"tool": tool_name, "args": {"issue": 1}}
    allowed = client.post(
        "/call", json=body, headers={"Authorization": f"Bearer {token(granted_id)}"}
    )
    assert allowed.status_code == 200
    assert all(
        stage in allowed.headers["server-timing"]
        for stage in ("jwt", "redis", "db_resolve", "budget", "opa", "audit", "upstream")
    )
    assert (
        client.post(
            "/call", json=body, headers={"Authorization": f"Bearer {token(denied_id)}"}
        ).status_code
        == 403
    )


def test_execution_preserves_pii_while_audit_redacts_it() -> None:
    suffix = uuid4().hex
    recipient = "person@example.com"
    with SessionLocal.begin() as session:
        user = session.query(User).filter_by(org_id=ORG_ID).first()
        agent = Agent(org_id=ORG_ID, name=f"pii-agent-{suffix}", owner_user_id=user.id)
        tool = Tool(org_id=ORG_ID, name=f"email-read-risk-{suffix}")
        session.add_all([agent, tool])
        session.flush()
        session.add(
            ToolVersion(
                org_id=ORG_ID,
                tool_id=tool.id,
                version=1,
                risk_tier="read",
                endpoint="mock://email.send",
            )
        )
        session.add(
            Grant(org_id=ORG_ID, agent_id=agent.id, tool_id=tool.id, environment=Environment.DEV)
        )
        agent_id, tool_name, tool_id = agent.id, tool.name, tool.id

    response = TestClient(app).post(
        "/call",
        json={"tool": tool_name, "args": {"to": recipient}},
        headers={"Authorization": f"Bearer {token(agent_id)}"},
    )
    assert response.status_code == 200
    assert response.json()["result"]["accepted"] == [recipient]
    with SessionLocal() as session:
        audit = (
            session.query(AuditLog)
            .filter_by(org_id=ORG_ID, agent_id=agent_id, tool_id=tool_id, decision="allow")
            .order_by(AuditLog.created_at.desc())
            .first()
        )
        assert audit is not None
        assert recipient not in audit.details
        assert "[REDACTED]" in audit.details


def test_external_tool_receives_gateway_injected_bearer_secret(monkeypatch) -> None:
    suffix = uuid4().hex
    secret = "external-tool-secret"
    captured = {}

    class Forwarded:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict[str, bool]:
            return {"ok": True}

    def post(url, **kwargs):
        captured.update({"url": url, **kwargs})
        return Forwarded()

    monkeypatch.setattr("gateway.main.tool_client.post", post)
    with SessionLocal.begin() as session:
        user = session.query(User).filter_by(org_id=ORG_ID).first()
        agent = Agent(org_id=ORG_ID, name=f"http-agent-{suffix}", owner_user_id=user.id)
        tool = Tool(org_id=ORG_ID, name=f"external-api-{suffix}")
        session.add_all([agent, tool])
        session.flush()
        session.add_all(
            [
                ToolVersion(
                    org_id=ORG_ID,
                    tool_id=tool.id,
                    version=1,
                    risk_tier="read",
                    endpoint="https://api.example.com/tool",
                    auth_type="bearer",
                    credential_name="TOKEN",
                ),
                ToolCredential(
                    org_id=ORG_ID,
                    tool_id=tool.id,
                    name="TOKEN",
                    encrypted_value=encrypt_secret(secret),
                ),
                Grant(
                    org_id=ORG_ID,
                    agent_id=agent.id,
                    tool_id=tool.id,
                    environment=Environment.DEV,
                ),
            ]
        )
        agent_id, tool_name = agent.id, tool.name

    response = TestClient(app).post(
        "/call",
        json={"tool": tool_name, "args": {"value": "safe"}},
        headers={"Authorization": f"Bearer {token(agent_id)}"},
    )
    assert response.status_code == 200
    assert response.json() == {"result": {"ok": True}}
    assert captured["headers"] == {"Authorization": f"Bearer {secret}"}
    assert captured["json"] == {"value": "safe"}
    assert secret not in response.text
