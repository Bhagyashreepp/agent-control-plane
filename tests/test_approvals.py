from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from api.approvals import notify_slack
from api.database import SessionLocal
from api.main import app
from api.models import Agent, Approval, Tool, User
from api.permissions import Identity, current_identity
from scripts.seed import ORG_ID


def setup_approval(*, expired: bool = False) -> tuple[str, str, str]:
    with SessionLocal.begin() as session:
        users = session.query(User).filter_by(org_id=ORG_ID).limit(2).all()
        if len(users) < 2:
            users.append(
                User(org_id=ORG_ID, subject="approver-user", email="approver@example.invalid")
            )
            session.add(users[-1])
            session.flush()
        agent = Agent(
            org_id=ORG_ID,
            name=f"approval-agent-{datetime.now(UTC).timestamp()}",
            owner_user_id=users[0].id,
        )
        tool = Tool(org_id=ORG_ID, name=f"approval-tool-{datetime.now(UTC).timestamp()}")
        session.add_all([agent, tool])
        session.flush()
        approval = Approval(
            org_id=ORG_ID,
            agent_id=agent.id,
            tool_id=tool.id,
            requester_user_id=users[0].id,
            status="pending",
            request_payload="{}",
            expires_at=datetime.now(UTC)
            + (timedelta(seconds=-1) if expired else timedelta(minutes=5)),
        )
        session.add(approval)
        session.flush()
        return approval.id, users[0].id, users[1].id


def decision(approval_id: str, user_id: str, value: str) -> int:
    app.dependency_overrides[current_identity] = lambda: Identity(
        user_id=user_id, org_id=ORG_ID, roles=frozenset({"approver"})
    )
    status = (
        TestClient(app)
        .post(f"/approvals/{approval_id}/decision", json={"decision": value})
        .status_code
    )
    app.dependency_overrides.clear()
    return status


def test_approve_reject_timeout_and_no_self_approval() -> None:
    approval, requester, approver = setup_approval()
    assert decision(approval, approver, "approved") == 200
    rejection, _, approver = setup_approval()
    assert decision(rejection, approver, "rejected") == 200
    timeout, _, approver = setup_approval(expired=True)
    assert decision(timeout, approver, "approved") == 410
    own, requester, _ = setup_approval()
    assert decision(own, requester, "approved") == 403


def test_non_approver_is_forbidden() -> None:
    approval, _, viewer = setup_approval()
    app.dependency_overrides[current_identity] = lambda: Identity(
        user_id=viewer, org_id=ORG_ID, roles=frozenset({"viewer"})
    )
    assert (
        TestClient(app)
        .post(f"/approvals/{approval}/decision", json={"decision": "approved"})
        .status_code
        == 403
    )
    app.dependency_overrides.clear()


def test_slack_notifier_is_environment_configured_and_mockable(monkeypatch) -> None:
    calls = []

    class Response:
        def raise_for_status(self) -> None:
            return None

    monkeypatch.setenv("SLACK_WEBHOOK_URL", "https://hooks.example.invalid/test")
    monkeypatch.setattr(
        "api.approvals.httpx.post",
        lambda *args, **kwargs: calls.append((args, kwargs)) or Response(),
    )
    notify_slack("approval-1", "sql.drop_table")
    assert calls[0][0][0] == "https://hooks.example.invalid/test"
