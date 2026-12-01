from uuid import uuid4

from fastapi.testclient import TestClient

from api.database import SessionLocal
from api.main import app
from api.models import User
from api.permissions import Identity, current_identity
from scripts.seed import ORG_ID


def identity(*roles: str) -> Identity:
    with SessionLocal() as session:
        user_id = session.query(User.id).filter_by(org_id=ORG_ID).first()[0]
    return Identity(user_id=user_id, org_id=ORG_ID, roles=frozenset(roles))


def test_agent_and_tool_crud_versioning_and_promotion() -> None:
    suffix = uuid4().hex
    app.dependency_overrides[current_identity] = lambda: identity("org_admin", "approver")
    client = TestClient(app)
    agent = client.post("/registry/agents", json={"name": f"builder-{suffix}"})
    assert agent.status_code == 201
    agent_id = agent.json()["id"]
    assert client.get(f"/registry/agents/{agent_id}").status_code == 200
    version = client.post(f"/registry/agents/{agent_id}/versions", json={"environment": "dev"})
    assert version.status_code == 201
    assert client.post(f"/registry/agents/{agent_id}/versions/1/promote").json() == {
        "environment": "prod"
    }
    tool = client.post("/registry/tools", json={"name": f"github.read_issue-{suffix}"})
    assert tool.status_code == 201
    tool_id = tool.json()["id"]
    assert (
        client.post(
            f"/registry/tools/{tool_id}/versions",
            json={"risk_tier": "read", "endpoint": "http://tool"},
        ).status_code
        == 201
    )
    app.dependency_overrides.clear()


def test_cross_tenant_is_404_and_viewer_cannot_create() -> None:
    app.dependency_overrides[current_identity] = lambda: identity("viewer")
    client = TestClient(app)
    assert client.get("/registry/agents/00000000-0000-0000-0000-000000000999").status_code == 404
    assert client.post("/registry/tools", json={"name": "forbidden"}).status_code == 403
    assert client.post("/registry/agents", json={"name": "forbidden"}).status_code == 403
    app.dependency_overrides.clear()


def test_tool_version_rejects_unsafe_endpoint_and_incomplete_auth() -> None:
    suffix = uuid4().hex
    app.dependency_overrides[current_identity] = lambda: identity("org_admin")
    client = TestClient(app)
    tool_id = client.post("/registry/tools", json={"name": f"secured-{suffix}"}).json()["id"]
    path = f"/registry/tools/{tool_id}/versions"
    assert (
        client.post(
            path, json={"risk_tier": "read", "endpoint": "http://127.0.0.1/admin"}
        ).status_code
        == 422
    )
    assert (
        client.post(
            path,
            json={
                "risk_tier": "read",
                "endpoint": "https://api.example.com/tool",
                "auth_type": "bearer",
            },
        ).status_code
        == 422
    )
    app.dependency_overrides.clear()
