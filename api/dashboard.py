import json
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import and_, exists, func, select

from api.audit import verify_rows
from api.database import SessionLocal
from api.models import Agent, Approval, AuditLog, Grant, Policy, Tool, ToolVersion, User
from api.permissions import Identity, require_permission

router = APIRouter(prefix="/dashboard", tags=["dashboard"])
DashboardReader = Annotated[Identity, Depends(require_permission("registry:read"))]


@router.get("")
def dashboard(identity: DashboardReader) -> dict[str, object]:
    with SessionLocal() as session:
        user = session.get(User, identity.user_id)
        agents = list(session.scalars(select(Agent).where(Agent.org_id == identity.org_id)))
        tools = list(session.scalars(select(Tool).where(Tool.org_id == identity.org_id)))
        grants = list(
            session.execute(
                select(Grant, Agent.name, Tool.name)
                .join(Agent, Agent.id == Grant.agent_id)
                .join(Tool, Tool.id == Grant.tool_id)
                .where(Grant.org_id == identity.org_id)
            )
        )
        policies = list(session.scalars(select(Policy).where(Policy.org_id == identity.org_id)))
        approvals = list(
            session.execute(
                select(Approval, Agent.name, Tool.name)
                .join(Agent, Agent.id == Approval.agent_id)
                .join(Tool, Tool.id == Approval.tool_id)
                .where(Approval.org_id == identity.org_id, Approval.status == "pending")
                .order_by(Approval.created_at.desc())
            )
        )
        audit_rows = list(
            session.execute(
                select(AuditLog, Agent.name, Tool.name)
                .outerjoin(Agent, Agent.id == AuditLog.agent_id)
                .outerjoin(Tool, Tool.id == AuditLog.tool_id)
                .where(AuditLog.org_id == identity.org_id)
                .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
                .limit(50)
            )
        )
        chain_rows = list(
            session.scalars(
                select(AuditLog)
                .where(AuditLog.org_id == identity.org_id)
                .order_by(AuditLog.created_at, AuditLog.id)
            )
        )
        cutoff = datetime.now(UTC) - timedelta(days=30)
        unused = list(
            session.execute(
                select(Grant, Agent.name, Tool.name)
                .join(Agent, Agent.id == Grant.agent_id)
                .join(Tool, Tool.id == Grant.tool_id)
                .where(
                    Grant.org_id == identity.org_id,
                    ~exists().where(
                        and_(
                            AuditLog.org_id == Grant.org_id,
                            AuditLog.agent_id == Grant.agent_id,
                            AuditLog.tool_id == Grant.tool_id,
                            AuditLog.created_at >= cutoff,
                        )
                    ),
                )
            )
        )
        versions = {
            tool_id: version
            for tool_id, version in session.execute(
                select(ToolVersion.tool_id, func.max(ToolVersion.version))
                .where(ToolVersion.org_id == identity.org_id)
                .group_by(ToolVersion.tool_id)
            )
        }
    return {
        "identity": {
            "name": user.email if user is not None else identity.user_id,
            "roles": sorted(identity.roles),
        },
        "agents": [{"id": row.id, "name": row.name, "revoked": row.revoked} for row in agents],
        "tools": [
            {"id": row.id, "name": row.name, "version": versions.get(row.id)} for row in tools
        ],
        "grants": [
            {"id": row.id, "agent": agent, "tool": tool, "environment": row.environment.value}
            for row, agent, tool in grants
        ],
        "policies": [
            {"id": row.id, "name": row.name, "version": row.version, "active": row.active}
            for row in policies
        ],
        "approvals": [
            {
                "id": row.id,
                "agent": agent,
                "tool": tool,
                "status": row.status,
                "expires_at": row.expires_at.isoformat(),
            }
            for row, agent, tool in approvals
        ],
        "audit": [
            {
                "id": row.id,
                "agent": agent,
                "tool": tool,
                "decision": row.decision,
                "policy_version": json.loads(row.details).get("policy_version"),
                "created_at": row.created_at.isoformat(),
            }
            for row, agent, tool in audit_rows
        ],
        "unused_grants": [
            {"id": row.id, "agent": agent, "tool": tool} for row, agent, tool in unused
        ],
        "audit_valid": verify_rows(chain_rows),
    }
