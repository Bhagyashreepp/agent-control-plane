import time
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from api.agent_identity import keys
from api.database import SessionLocal
from api.main import app as api_app
from api.models import Agent, User
from api.permissions import Identity, current_identity
from gateway.main import authenticate
from gateway.revocation import authenticate_token_state
from scripts.seed import ORG_ID


def test_revoke_blocks_next_call_and_records_latency() -> None:
    with SessionLocal.begin() as session:
        user = session.query(User).filter_by(org_id=ORG_ID).first()
        if user is None:
            user = User(org_id=ORG_ID, subject="revocation-owner", email="owner@example.invalid")
            session.add(user)
            session.flush()
        agent = Agent(
            org_id=ORG_ID,
            name=f"revoked-agent-{uuid4().hex}",
            owner_user_id=user.id,
        )
        session.add(agent)
        session.flush()
        agent_id, user_id = agent.id, user.id
    now = datetime.now(UTC)
    token = keys.sign(
        {
            "iss": "agent-control-plane",
            "agent_id": agent_id,
            "org_id": ORG_ID,
            "env": "dev",
            "exp": now + timedelta(minutes=10),
        }
    )
    api_app.dependency_overrides[current_identity] = lambda: Identity(
        user_id=user_id, org_id=ORG_ID, roles=frozenset({"org_admin"})
    )
    started = time.perf_counter()
    assert TestClient(api_app).post(f"/agents/{agent_id}/revoke").status_code == 200
    with pytest.raises(HTTPException) as error:
        authenticate(f"Bearer {token}")
    latency_ms = (time.perf_counter() - started) * 1000
    print(f"revoke_to_block_ms={latency_ms:.3f}")
    assert error.value.status_code == 401
    assert latency_ms < 1000
    api_app.dependency_overrides.clear()


def test_short_lived_token_is_reusable_while_revocation_is_checked_each_time(monkeypatch) -> None:
    calls: list[str] = []

    def get(_key: str):
        calls.append("get")
        return None

    monkeypatch.setattr("gateway.revocation.redis_client.get", get)
    assert authenticate_token_state("agent", "jti", 60) is None
    assert authenticate_token_state("agent", "jti", 60) is None
    assert calls == ["get", "get"]
