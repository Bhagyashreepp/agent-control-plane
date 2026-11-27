from datetime import UTC, datetime, timedelta
from decimal import Decimal
from time import perf_counter

import httpx
import jwt
from fastapi import FastAPI, Header, HTTPException, Response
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
from gateway.revocation import authenticate_token_state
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


def authenticate(authorization: str) -> tuple[dict[str, object], float, float]:
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="bearer token required")
    token = authorization.removeprefix("Bearer ")
    try:
        unverified = jwt.decode(token, options={"verify_signature": False})
        claims = validate_agent_token(token, str(unverified.get("org_id")))
    except (jwt.PyJWTError, KeyError) as exc:
        raise HTTPException(status_code=401, detail="invalid agent token") from exc
    jwt_done = perf_counter()
    token_state = authenticate_token_state(
        str(claims["agent_id"]),
        str(claims["jti"]) if claims.get("jti") else None,
        int(claims["exp"]) - int(datetime.now(UTC).timestamp()),
    )
    if token_state == "revoked":
        raise HTTPException(status_code=401, detail="agent revoked")
    if token_state == "replay":
        raise HTTPException(status_code=401, detail="token replay detected")
    if token_state == "unavailable":
        raise HTTPException(status_code=401, detail="authentication state unavailable")
    return claims, jwt_done, perf_counter()


@app.post("/call")
def call_tool(
    payload: ToolCall, response: Response, authorization: str = Header(default="")
) -> dict[str, object]:
    started = perf_counter()
    claims, jwt_done, redis_done = authenticate(authorization)
    safe_args = redact_value(payload.args)
    with SessionLocal() as session:
        resolved = session.execute(
            select(Tool, Grant, Budget, ToolVersion)
            .join(
                Grant,
                (Grant.tool_id == Tool.id)
                & (Grant.org_id == claims["org_id"])
                & (Grant.agent_id == claims["agent_id"])
                & (Grant.environment == claims["env"]),
                isouter=True,
            )
            .join(
                Budget,
                (Budget.org_id == claims["org_id"]) & (Budget.agent_id == claims["agent_id"]),
                isouter=True,
            )
            .join(ToolVersion, ToolVersion.tool_id == Tool.id)
            .where(Tool.org_id == claims["org_id"], Tool.name == payload.tool)
            .order_by(ToolVersion.version.desc())
            .limit(1)
        ).first()
        db_done = perf_counter()
        if resolved is None:
            raise HTTPException(status_code=404, detail="tool not found")
        tool, grant, budget, version = resolved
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
        budget_done = perf_counter()
        if version is None:
            raise HTTPException(status_code=503, detail="tool has no active version")
        decision = evaluate_policy(
            agent={"id": claims["agent_id"], "org_id": claims["org_id"]},
            tool={"id": tool.id, "name": tool.name, "risk_tier": version.risk_tier.value},
            args=safe_args,
            environment=str(claims["env"]),
        )
        opa_done = perf_counter()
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
        audit_done = perf_counter()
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
            response.headers["Server-Timing"] = _server_timing(
                started,
                jwt_done,
                redis_done,
                db_done,
                budget_done,
                opa_done,
                audit_done,
                perf_counter(),
            )
            return {"result": result}
        try:
            forwarded = tool_client.post(version.endpoint, json=safe_args)
            forwarded.raise_for_status()
            result = forwarded.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise HTTPException(status_code=502, detail="tool forwarding failed") from exc
        if contains_prompt_injection(result):
            raise HTTPException(status_code=502, detail="tool output blocked: prompt injection")
        response.headers["Server-Timing"] = _server_timing(
            started,
            jwt_done,
            redis_done,
            db_done,
            budget_done,
            opa_done,
            audit_done,
            perf_counter(),
        )
        return {"result": result}


def _server_timing(*points: float) -> str:
    names = ("jwt", "redis", "db_resolve", "budget", "opa", "audit", "upstream")
    return ", ".join(
        f"{name};dur={(end - start) * 1000:.3f}"
        for name, start, end in zip(names, points[:-1], points[1:], strict=True)
    )
