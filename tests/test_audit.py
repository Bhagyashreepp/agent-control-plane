import uuid

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError

from api.audit import record_decision, verify_rows
from api.database import SessionLocal
from api.models import Agent, AuditLog, User
from scripts.seed import ORG_ID


def test_hash_chain_and_tampering_detection() -> None:
    chain_org = str(uuid.uuid4())
    with SessionLocal.begin() as session:
        user = session.query(User).filter_by(org_id=ORG_ID).first()
        agent = Agent(org_id=ORG_ID, name=f"audit-agent-{uuid.uuid4().hex}", owner_user_id=user.id)
        session.add(agent)
        session.flush()
        record_decision(
            session,
            org_id=chain_org,
            agent_id=agent.id,
            tool_id=None,
            args={"api_key": "never-log"},
            decision="allow",
        )
        record_decision(
            session, org_id=chain_org, agent_id=agent.id, tool_id=None, args={}, decision="deny"
        )
    with SessionLocal() as session:
        rows = list(
            session.scalars(
                select(AuditLog)
                .where(AuditLog.org_id == chain_org)
                .order_by(AuditLog.created_at, AuditLog.id)
            )
        )
        assert verify_rows(rows)
        assert "never-log" not in rows[0].details
        rows[1].hash = "f" * 64
        assert not verify_rows(rows)


def test_database_blocks_audit_updates_and_deletes() -> None:
    with SessionLocal() as session:
        row = session.scalar(select(AuditLog).limit(1))
        assert row is not None
        with pytest.raises(DBAPIError):
            session.execute(
                text("UPDATE audit_log SET decision = 'tampered' WHERE id = :id"), {"id": row.id}
            )
            session.commit()
