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
from api.approvals import notify_slack, request_fingerprint
from api.audit import record_decision
from api.database import SessionLocal
from api.models import Agent, Approval, Budget, Grant, Tool, ToolVersion
from api.observability import TOOL_CALLS, TOOL_COST, configure_observability
from gateway.budgets import enforce_budget
from gateway.guardrails import contains_prompt_injection, redact_value
from gateway.http_tools import tool_request_auth, validate_tool_endpoint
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
    approval_id: str | None = None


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
    if token_state == "unavailable":
        raise HTTPException(status_code=401, detail="authentication state unavailable")
    return claims, jwt_done, perf_counter()


@app.post("/call")
def call_tool(
    payload: ToolCall, response: Response, authorization: str = Header(default="")
) -> dict[str, object]:
    started = perf_counter()
    claims, jwt_done, redis_done = authenticate(authorization)
    execution_args = payload.args
    audit_args = redact_value(payload.args)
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
                    args=audit_args,
                    decision="deny",
                    policy_version="grant-v1",
                )
            session.commit()
            raise HTTPException(status_code=403, detail="grant required")
        if budget is not None:
            reason = enforce_budget(
                str(claims["agent_id"]),
                tokens=int(execution_args.get("_tokens", 0)),
                cost=Decimal(str(execution_args.get("_cost", 0))),
                call_limit=budget.call_limit,
                token_limit=budget.token_limit,
                cost_limit=budget.cost_limit,
            )
            if reason:
                TOOL_CALLS.labels(str(claims["agent_id"]), "deny").inc()
                raise HTTPException(status_code=429, detail=reason)
            TOOL_COST.labels(str(claims["agent_id"])).inc(float(execution_args.get("_cost", 0)))
        budget_done = perf_counter()
        if version is None:
            raise HTTPException(status_code=503, detail="tool has no active version")
        decision = evaluate_policy(
            agent={"id": claims["agent_id"], "org_id": claims["org_id"]},
            tool={"id": tool.id, "name": tool.name, "risk_tier": version.risk_tier.value},
            args=execution_args,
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
                    args=audit_args,
                    decision=decision,
                )
            session.commit()
            raise HTTPException(status_code=403, detail="policy denied")
        approval_used = False
        if decision == "require_approval" and payload.approval_id:
            approval = session.scalar(
                select(Approval)
                .where(
                    Approval.id == payload.approval_id,
                    Approval.org_id == claims["org_id"],
                    Approval.agent_id == claims["agent_id"],
                    Approval.tool_id == tool.id,
                )
                .with_for_update()
            )
            if approval is None:
                raise HTTPException(status_code=404, detail="approval not found")
            expires_at = approval.expires_at
            if expires_at.tzinfo is None:
                expires_at = expires_at.replace(tzinfo=UTC)
            if expires_at <= datetime.now(UTC):
                approval.status = "expired"
                session.commit()
                raise HTTPException(status_code=410, detail="approval expired")
            if approval.status != "approved":
                raise HTTPException(status_code=409, detail=f"approval is {approval.status}")
            if approval.request_hash != request_fingerprint(payload.tool, execution_args):
                raise HTTPException(status_code=403, detail="approval payload mismatch")
            approval.status = "consumed"
            approval.consumed_at = datetime.now(UTC)
            approval_used = True
            decision = "allow"
        if decision == "require_approval":
            TOOL_CALLS.labels(str(claims["agent_id"]), "require_approval").inc()
            with session.begin_nested():
                record_decision(
                    session,
                    org_id=str(claims["org_id"]),
                    agent_id=str(claims["agent_id"]),
                    tool_id=tool.id,
                    args=audit_args,
                    decision=decision,
                )
            agent = session.get(Agent, str(claims["agent_id"]))
            approval = Approval(
                org_id=str(claims["org_id"]),
                agent_id=str(claims["agent_id"]),
                tool_id=tool.id,
                requester_user_id=agent.owner_user_id,
                status="pending",
                request_payload=ToolCall(tool=payload.tool, args=audit_args).model_dump_json(),
                request_hash=request_fingerprint(payload.tool, execution_args),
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
                args=audit_args,
                decision="allow",
                policy_version="v1+approval" if approval_used else "v1",
            )
        session.commit()
        audit_done = perf_counter()
        TOOL_CALLS.labels(str(claims["agent_id"]), "allow").inc()
        mock_name = version.endpoint.removeprefix("mock://")
        if mock_name in MOCK_TOOLS:
            tool_args = dict(execution_args)
            tool_args["_credentials"] = tool_credentials(
                session, org_id=str(claims["org_id"]), tool_id=tool.id
            )
            result = MOCK_TOOLS[mock_name](tool_args)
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
            validate_tool_endpoint(version.endpoint)
            credentials = tool_credentials(session, org_id=str(claims["org_id"]), tool_id=tool.id)
            headers, basic_auth = tool_request_auth(
                auth_type=version.auth_type,
                credential_name=version.credential_name,
                auth_header=version.auth_header,
                credentials=credentials,
            )
        except ValueError as exc:
            raise HTTPException(status_code=503, detail="tool configuration invalid") from exc
        try:
            forwarded = tool_client.post(
                version.endpoint,
                json=execution_args,
                headers=headers,
                auth=basic_auth,
            )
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
