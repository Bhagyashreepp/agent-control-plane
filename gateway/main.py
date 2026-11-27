from datetime import UTC, datetime, timedelta
from decimal import Decimal

import httpx
import jwt
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import select

from api.agent_identity import validate_agent_token
from api.approvals import notify_slack
from api.audit import record_decision
from api.database import SessionLocal
from api.models import Agent, Approval, Budget, Grant, Tool, ToolVersion
from api.observability import TOOL_CALLS, TOOL_COST, configure_observability
from gateway.budgets import enforce_budget
from gateway.guardrails import contains_prompt_injection, redact_value
from gateway.policy import evaluate_policy
from gateway.revocation import claim_token_once, is_revoked
from gateway.secrets import tool_credentials
from gateway.tools import MOCK_TOOLS

app = FastAPI(title="Agent Control Plane Gateway")
tool_client = httpx.Client(timeout=10)
configure_observability(app, "control-plane-gateway")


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
    try:
        unverified = jwt.decode(token, options={"verify_signature": False})
        claims = validate_agent_token(token, str(unverified.get("org_id")))
    except (jwt.PyJWTError, KeyError) as exc:
        raise HTTPException(status_code=401, detail="invalid agent token") from exc
    if is_revoked(str(claims["agent_id"])):
        raise HTTPException(status_code=401, detail="agent revoked")
    if claims.get("jti") and not claim_token_once(
        str(claims["jti"]), int(claims["exp"]) - int(datetime.now(UTC).timestamp())
    ):
        raise HTTPException(status_code=401, detail="token replay detected")
    return claims


@app.post("/call")
def call_tool(payload: ToolCall, authorization: str = Header(default="")) -> dict[str, object]:
    claims = authenticate(authorization)
    safe_args = redact_value(payload.args)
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
            TOOL_CALLS.labels(str(claims["agent_id"]), "deny").inc()
            with session.begin_nested():
                record_decision(
                    session,
                    org_id=str(claims["org_id"]),
                    agent_id=str(claims["agent_id"]),
                    tool_id=tool.id,
                    args=safe_args,
                    decision="deny",
                    policy_version="grant-v1",
                )
            session.commit()
            raise HTTPException(status_code=403, detail="grant required")
        budget = session.scalar(
            select(Budget).where(
                Budget.org_id == claims["org_id"], Budget.agent_id == claims["agent_id"]
            )
        )
        if budget is not None:
            reason = enforce_budget(
                str(claims["agent_id"]),
                tokens=int(safe_args.get("_tokens", 0)),
                cost=Decimal(str(safe_args.get("_cost", 0))),
                call_limit=budget.call_limit,
                token_limit=budget.token_limit,
                cost_limit=budget.cost_limit,
            )
            if reason:
                TOOL_CALLS.labels(str(claims["agent_id"]), "deny").inc()
                raise HTTPException(status_code=429, detail=reason)
            TOOL_COST.labels(str(claims["agent_id"])).inc(float(safe_args.get("_cost", 0)))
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
            args=safe_args,
            environment=str(claims["env"]),
        )
        if decision == "deny":
            TOOL_CALLS.labels(str(claims["agent_id"]), "deny").inc()
            with session.begin_nested():
                record_decision(
                    session,
                    org_id=str(claims["org_id"]),
                    agent_id=str(claims["agent_id"]),
                    tool_id=tool.id,
                    args=safe_args,
                    decision=decision,
                )
            session.commit()
            raise HTTPException(status_code=403, detail="policy denied")
        if decision == "require_approval":
            TOOL_CALLS.labels(str(claims["agent_id"]), "require_approval").inc()
            with session.begin_nested():
                record_decision(
                    session,
                    org_id=str(claims["org_id"]),
                    agent_id=str(claims["agent_id"]),
                    tool_id=tool.id,
                    args=safe_args,
                    decision=decision,
                )
            agent = session.get(Agent, str(claims["agent_id"]))
            approval = Approval(
                org_id=str(claims["org_id"]),
                agent_id=str(claims["agent_id"]),
                tool_id=tool.id,
                requester_user_id=agent.owner_user_id,
                status="pending",
                request_payload=ToolCall(tool=payload.tool, args=safe_args).model_dump_json(),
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
                args=safe_args,
                decision="allow",
            )
        session.commit()
        TOOL_CALLS.labels(str(claims["agent_id"]), "allow").inc()
        mock_name = version.endpoint.removeprefix("mock://")
        if mock_name in MOCK_TOOLS:
            execution_args = dict(safe_args)
            execution_args["_credentials"] = tool_credentials(
                session, org_id=str(claims["org_id"]), tool_id=tool.id
            )
            result = MOCK_TOOLS[mock_name](execution_args)
            if contains_prompt_injection(result):
                raise HTTPException(status_code=502, detail="tool output blocked: prompt injection")
            return {"result": result}
        try:
            forwarded = tool_client.post(version.endpoint, json=safe_args)
            forwarded.raise_for_status()
            result = forwarded.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise HTTPException(status_code=502, detail="tool forwarding failed") from exc
        if contains_prompt_injection(result):
            raise HTTPException(status_code=502, detail="tool output blocked: prompt injection")
        return {"result": result}
