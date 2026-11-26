from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select

from api.audit import verify_rows
from api.database import SessionLocal
from api.models import Agent, AuditLog, Environment, Grant, Tool
from api.permissions import Identity, require_permission

router = APIRouter(tags=["governance"])
GrantWriter = Annotated[Identity, Depends(require_permission("grant:write"))]
AuditReader = Annotated[Identity, Depends(require_permission("audit:read"))]


class GrantCreate(BaseModel):
    agent_id: str
    tool_id: str
    environment: Environment = Environment.DEV


@router.post("/grants", status_code=status.HTTP_201_CREATED)
def create_grant(payload: GrantCreate, identity: GrantWriter) -> dict[str, str]:
    with SessionLocal.begin() as session:
        agent = session.scalar(
            select(Agent).where(Agent.id == payload.agent_id, Agent.org_id == identity.org_id)
        )
        tool = session.scalar(
            select(Tool).where(Tool.id == payload.tool_id, Tool.org_id == identity.org_id)
        )
        if agent is None or tool is None:
            raise HTTPException(status_code=404, detail="registry item not found")
        grant = Grant(
            org_id=identity.org_id,
            agent_id=agent.id,
            tool_id=tool.id,
            environment=payload.environment,
        )
        session.add(grant)
        session.flush()
        return {"id": grant.id, "status": "created"}


@router.post("/audit/verify")
def verify_audit(identity: AuditReader) -> dict[str, object]:
    with SessionLocal() as session:
        rows = list(
            session.scalars(
                select(AuditLog)
                .where(AuditLog.org_id == identity.org_id)
                .order_by(AuditLog.created_at, AuditLog.id)
            )
        )
    valid = verify_rows(rows)
    return {"valid": valid, "entries": len(rows)}
