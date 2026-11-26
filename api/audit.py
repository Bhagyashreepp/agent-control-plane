import hashlib
import json
import re
from datetime import UTC, datetime

from sqlalchemy import select, text

from api.models import AuditLog
from gateway.guardrails import redact_value

GENESIS_HASH = "0" * 64
SENSITIVE_KEY = re.compile(r"(?i)(password|secret|token|api[_-]?key|authorization)")


def redact(value):
    if isinstance(value, dict):
        return {
            key: "[REDACTED]" if SENSITIVE_KEY.search(str(key)) else redact(item)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [redact(item) for item in value]
    return redact_value(value)


def record_decision(
    session,
    *,
    org_id: str,
    agent_id: str | None,
    tool_id: str | None,
    args: dict[str, object],
    decision: str,
    policy_version: str = "v1",
) -> AuditLog:
    session.execute(text("SELECT pg_advisory_xact_lock(hashtext(:org_id))"), {"org_id": org_id})
    previous = session.scalar(
        select(AuditLog)
        .where(AuditLog.org_id == org_id)
        .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
        .limit(1)
    )
    prev_hash = previous.hash if previous else GENESIS_HASH
    timestamp = datetime.now(UTC)
    details = json.dumps(
        {"args": redact(args), "policy_version": policy_version, "ts": timestamp.isoformat()},
        sort_keys=True,
        separators=(",", ":"),
    )
    digest = hashlib.sha256(
        f"{prev_hash}|{org_id}|{agent_id}|{tool_id}|{decision}|{details}".encode()
    ).hexdigest()
    row = AuditLog(
        org_id=org_id,
        agent_id=agent_id,
        tool_id=tool_id,
        decision=decision,
        details=details,
        prev_hash=prev_hash,
        hash=digest,
        created_at=timestamp,
    )
    session.add(row)
    session.flush()
    return row


def verify_rows(rows: list[AuditLog]) -> bool:
    previous = GENESIS_HASH
    for row in rows:
        expected = hashlib.sha256(
            f"{previous}|{row.org_id}|{row.agent_id}|{row.tool_id}|{row.decision}|{row.details}".encode()
        ).hexdigest()
        if row.prev_hash != previous or row.hash != expected:
            return False
        previous = row.hash
    return True
