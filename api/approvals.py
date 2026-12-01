import hashlib
import json
import os
from datetime import UTC, datetime
from typing import Annotated

import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select

from api.database import SessionLocal
from api.models import Approval
from api.observability import APPROVAL_LATENCY
from api.permissions import Identity, require_permission

router = APIRouter(prefix="/approvals", tags=["approvals"])
ApproverIdentity = Annotated[Identity, Depends(require_permission("approval:decide"))]


def request_fingerprint(tool: str, args: dict[str, object]) -> str:
    canonical = json.dumps(
        {"tool": tool, "args": args}, sort_keys=True, separators=(",", ":"), default=str
    )
    return hashlib.sha256(canonical.encode()).hexdigest()


def notify_slack(approval_id: str, tool_name: str) -> bool:
    webhook = os.getenv("SLACK_WEBHOOK_URL")
    if not webhook:
        return False
    try:
        httpx.post(
            webhook,
            json={"text": f"Approval {approval_id} requested for {tool_name}"},
            timeout=3,
        ).raise_for_status()
    except httpx.HTTPError:
        return False
    return True


class ApprovalDecision(BaseModel):
    decision: str


@router.post("/{approval_id}/decision")
def decide_approval(
    approval_id: str, payload: ApprovalDecision, identity: ApproverIdentity
) -> dict[str, str]:
    if payload.decision not in {"approved", "rejected"}:
        raise HTTPException(status_code=422, detail="decision must be approved or rejected")
    with SessionLocal() as session:
        approval = session.scalar(
            select(Approval).where(
                Approval.id == approval_id,
                Approval.org_id == identity.org_id,
            )
        )
        if approval is None:
            raise HTTPException(status_code=404, detail="approval not found")
        if approval.status != "pending":
            raise HTTPException(status_code=409, detail="approval is no longer pending")
        expires_at = approval.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=UTC)
        if expires_at <= datetime.now(UTC):
            approval.status = "denied_timeout"
            session.commit()
            raise HTTPException(status_code=410, detail="approval timed out")
        if approval.requester_user_id == identity.user_id:
            raise HTTPException(status_code=403, detail="self-approval is forbidden")
        approval.status = payload.decision
        approval.approver_user_id = identity.user_id
        created_at = approval.created_at
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=UTC)
        APPROVAL_LATENCY.observe((datetime.now(UTC) - created_at).total_seconds())
        session.commit()
        return {"status": approval.status}
