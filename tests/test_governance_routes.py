from uuid import uuid4

from fastapi.testclient import TestClient

from api.database import SessionLocal
from api.main import app
from api.models import Agent, Tool, User
from api.permissions import Identity, current_identity
from scripts.seed import ORG_ID


def test_live_cpctl_routes_create_grant_and_verify_audit() -> None:
    with SessionLocal.begin() as session:
        user = session.query(User).filter_by(org_id=ORG_ID).first()
        agent = Agent(org_id=ORG_ID, name=f"route-agent-{uuid4().hex}", owner_user_id=user.id)
        tool = Tool(org_id=ORG_ID, name=f"route-tool-{uuid4().hex}")
        session.add_all([agent, tool])
        session.flush()
        agent_id, tool_id, user_id = agent.id, tool.id, user.id

    app.dependency_overrides[current_identity] = lambda: Identity(
        user_id=user_id, org_id=ORG_ID, roles=frozenset({"org_admin"})
    )
    client = TestClient(app)
    try:
        grant = client.post("/grants", json={"agent_id": agent_id, "tool_id": tool_id})
        dashboard = client.get("/dashboard")
        audit = client.post("/audit/verify")
    finally:
        app.dependency_overrides.clear()

    assert grant.status_code == 201
    assert grant.json()["status"] == "created"
    assert dashboard.status_code == 200
    assert any(row["id"] == agent_id for row in dashboard.json()["agents"])
    assert any(row["id"] == tool_id for row in dashboard.json()["tools"])
    assert any(row["id"] == grant.json()["id"] for row in dashboard.json()["grants"])
    assert audit.status_code == 200
    assert audit.json()["valid"] is True


def test_grant_route_hides_cross_tenant_registry_items() -> None:
    app.dependency_overrides[current_identity] = lambda: Identity(
        user_id="foreign-user", org_id=str(uuid4()), roles=frozenset({"org_admin"})
    )
    try:
        response = TestClient(app).post(
            "/grants", json={"agent_id": str(uuid4()), "tool_id": str(uuid4())}
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 404
