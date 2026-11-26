from fastapi.testclient import TestClient

from api.agent_identity import keys
from api.database import SessionLocal
from api.models import Agent, Environment, Grant, Tool, ToolVersion, User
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
    with SessionLocal.begin() as session:
        user = session.query(User).filter_by(org_id=ORG_ID).first()
        granted = Agent(org_id=ORG_ID, name="granted-agent", owner_user_id=user.id)
        denied = Agent(org_id=ORG_ID, name="denied-agent", owner_user_id=user.id)
        tool = Tool(org_id=ORG_ID, name="gateway.test")
        session.add_all([granted, denied, tool])
        session.flush()
        session.add(
            ToolVersion(
                org_id=ORG_ID, tool_id=tool.id, version=1, risk_tier="read", endpoint="http://mock"
            )
        )
        session.add(
            Grant(org_id=ORG_ID, agent_id=granted.id, tool_id=tool.id, environment=Environment.DEV)
        )
        granted_id, denied_id = granted.id, denied.id
    client = TestClient(app)
    body = {"tool": "gateway.test", "args": {"issue": 1}}
    assert (
        client.post(
            "/call", json=body, headers={"Authorization": f"Bearer {token(granted_id)}"}
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/call", json=body, headers={"Authorization": f"Bearer {token(denied_id)}"}
        ).status_code
        == 403
    )
