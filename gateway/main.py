from datetime import UTC, datetime, timedelta

import jwt
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import select

from api.agent_identity import validate_agent_token
from api.approvals import notify_slack
from api.audit import record_decision
from api.database import SessionLocal
from api.models import Agent, Approval, Grant, Tool, ToolVersion
from gateway.policy import evaluate_policy
from gateway.tools import MOCK_TOOLS

app = FastAPI(title="Agent Control Plane Gateway")


@app.get("/health", tags=["system"])
def health() -> dict[str, str]:
    return {"status": "healthy", "service": "gateway"}


class ToolCall(BaseModel):
    tool: str
    args: dict[str, object]


def authenticate(authorization: str) -> dict[str, object]:
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="bearer token required")
    token = authorization.removeprefix("Bearer ")
    unverified = jwt.decode(token, options={"verify_signature": False})
    try:
        return validate_agent_token(token, str(unverified.get("org_id")))
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=401, detail="invalid agent token") from exc


@app.post("/call")
def call_tool(payload: ToolCall, authorization: str = Header(default="")) -> dict[str, object]:
    claims = authenticate(authorization)
    with SessionLocal() as session:
        tool = session.scalar(
            select(Tool).where(Tool.org_id == claims["org_id"], Tool.name == payload.tool)
        )
        if tool is None:
            raise HTTPException(status_code=404, detail="tool not found")
        grant = session.scalar(
            select(Grant).where(
                Grant.org_id == claims["org_id"],
                Grant.agent_id == claims["agent_id"],
                Grant.tool_id == tool.id,
                Grant.environment == claims["env"],
            )
        )
        if grant is None:
            with session.begin_nested():
                record_decision(
                    session,
                    org_id=str(claims["org_id"]),
                    agent_id=str(claims["agent_id"]),
                    tool_id=tool.id,
                    args=payload.args,
                    decision="deny",
                    policy_version="grant-v1",
                )
            session.commit()
            raise HTTPException(status_code=403, detail="grant required")
        version = session.scalar(
            select(ToolVersion)
            .where(ToolVersion.tool_id == tool.id)
            .order_by(ToolVersion.version.desc())
        )
        if version is None:
            raise HTTPException(status_code=503, detail="tool has no active version")
        decision = evaluate_policy(
            agent={"id": claims["agent_id"], "org_id": claims["org_id"]},
            tool={"id": tool.id, "name": tool.name, "risk_tier": version.risk_tier.value},
            args=payload.args,
            environment=str(claims["env"]),
        )
        if decision == "deny":
            with session.begin_nested():
                record_decision(
                    session,
                    org_id=str(claims["org_id"]),
                    agent_id=str(claims["agent_id"]),
                    tool_id=tool.id,
                    args=payload.args,
                    decision=decision,
                )
            session.commit()
            raise HTTPException(status_code=403, detail="policy denied")
        if decision == "require_approval":
            with session.begin_nested():
                record_decision(
                    session,
                    org_id=str(claims["org_id"]),
                    agent_id=str(claims["agent_id"]),
                    tool_id=tool.id,
                    args=payload.args,
                    decision=decision,
                )
            agent = session.get(Agent, str(claims["agent_id"]))
            approval = Approval(
                org_id=str(claims["org_id"]),
                agent_id=str(claims["agent_id"]),
                tool_id=tool.id,
                requester_user_id=agent.owner_user_id,
                status="pending",
                request_payload=payload.model_dump_json(),
                expires_at=datetime.now(UTC) + timedelta(minutes=5),
            )
            session.add(approval)
            session.commit()
            notify_slack(approval.id, tool.name)
            return JSONResponse(
                status_code=202,
                content={"decision": "require_approval", "approval_id": approval.id},
            )
        with session.begin_nested():
            record_decision(
                session,
                org_id=str(claims["org_id"]),
                agent_id=str(claims["agent_id"]),
                tool_id=tool.id,
                args=payload.args,
                decision="allow",
            )
        session.commit()
        if tool.name in MOCK_TOOLS:
            return {"result": MOCK_TOOLS[tool.name](payload.args)}
        return {"result": {"tool": tool.name, "args": payload.args, "endpoint": version.endpoint}}
