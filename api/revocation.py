from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select

from api.database import SessionLocal
from api.models import Agent
from api.permissions import Identity, require_permission
from gateway.revocation import revoke_agent

router = APIRouter(tags=["agents"])
AgentWriter = Annotated[Identity, Depends(require_permission("agent:write"))]


@router.post("/agents/{agent_id}/revoke")
def revoke(agent_id: str, identity: AgentWriter) -> dict[str, str]:
    with SessionLocal.begin() as session:
        agent = session.scalar(
            select(Agent).where(Agent.id == agent_id, Agent.org_id == identity.org_id)
        )
        if agent is None:
            raise HTTPException(status_code=404, detail="agent not found")
        agent.revoked = True
        revoke_agent(agent.id)
        return {"status": "revoked"}
