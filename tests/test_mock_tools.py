from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from api.agent_identity import keys
from api.database import SessionLocal
from api.models import Agent, Environment, Grant, Tool, ToolVersion, User
from gateway.main import app
from scripts.seed import ORG_ID

TOOLS = {
    "github.read_issue": ("read", {"number": 7}),
    "sql.query": ("read", {"query": "SELECT 1"}),
    "email.send": ("external", {"to": "person@example.invalid"}),
    "sql.drop_table": ("destructive", {"table": "temporary"}),
}


def test_all_mock_tools_callable_through_gateway() -> None:
    with SessionLocal.begin() as session:
        user = session.query(User).filter_by(org_id=ORG_ID).first()
        agent = Agent(
            org_id=ORG_ID, name=f"mock-agent-{datetime.now(UTC).timestamp()}", owner_user_id=user.id
        )
        session.add(agent)
        session.flush()
        for name, (risk, _) in TOOLS.items():
            old = session.query(Tool).filter_by(org_id=ORG_ID, name=name).first()
            if old is not None:
                session.delete(old)
                session.flush()
            tool = Tool(org_id=ORG_ID, name=name)
            session.add(tool)
            session.flush()
            session.add(
                ToolVersion(
                    org_id=ORG_ID,
                    tool_id=tool.id,
                    version=1,
                    risk_tier=risk,
                    endpoint=f"mock://{name}",
                )
            )
            session.add(
                Grant(
                    org_id=ORG_ID, agent_id=agent.id, tool_id=tool.id, environment=Environment.DEV
                )
            )
        agent_id = agent.id
    now = datetime.now(UTC)
    token = keys.sign(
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
    client = TestClient(app)
    for canonical, (_, args) in TOOLS.items():
        response = client.post(
            "/call",
            json={"tool": canonical, "args": args},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert response.status_code == 200, (canonical, response.text)
