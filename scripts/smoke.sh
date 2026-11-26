#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$repo_root"

python_bin="${PYTHON_BIN:-$repo_root/.venv/bin/python}"
api_url="${CONTROL_PLANE_URL:-http://localhost:8000}"
gateway_url="${CONTROL_PLANE_GATEWAY_URL:-http://localhost:8001}"
run_id="$(date +%s)-$$"
agent_name="smoke-agent-$run_id"
client_id="smoke-client-$run_id"
client_secret="$($python_bin -c 'import secrets; print(secrets.token_urlsafe(32))')"

if [[ -z "${CONTROL_PLANE_SESSION:-}" ]]; then
  CONTROL_PLANE_SESSION="$(ENV=local SESSION_SECRET="${SESSION_SECRET:-local-development-session-key-change-me}" \
    "$python_bin" -m scripts.dev_session)"
  export CONTROL_PLANE_SESSION
fi

run_cpctl() {
  if [[ -n "${CPCTL_BIN:-}" ]]; then
    "$CPCTL_BIN" "$@"
  else
    "$python_bin" -c 'from sdk.cli import main; main()' "$@"
  fi
}

echo "Creating agent: $agent_name"
agent_json="$(run_cpctl --api-url "$api_url" agent create "$agent_name")"
agent_id="$(AGENT_JSON="$agent_json" "$python_bin" -c \
  'import json, os; print(json.loads(os.environ["AGENT_JSON"])["id"])')"
echo "AGENT_ID=$agent_id"

tool_id="$(
  AGENT_ID="$agent_id" CLIENT_ID="$client_id" CLIENT_SECRET="$client_secret" \
    "$python_bin" - <<'PY'
import os
from decimal import Decimal

from sqlalchemy import select

from api.agent_identity import hash_secret
from api.database import SessionLocal
from api.models import (
    Agent,
    AgentCredential,
    AgentVersion,
    Budget,
    Environment,
    Tool,
    ToolVersion,
)

agent_id = os.environ["AGENT_ID"]
client_id = os.environ["CLIENT_ID"]
client_secret = os.environ["CLIENT_SECRET"]

with SessionLocal.begin() as session:
    agent = session.get(Agent, agent_id)
    if agent is None:
        raise SystemExit(f"agent not found: {agent_id}")
    session.add(
        AgentVersion(
            org_id=agent.org_id,
            agent_id=agent.id,
            version=1,
            environment=Environment.DEV,
            config="{}",
        )
    )
    session.add(
        AgentCredential(
            org_id=agent.org_id,
            agent_id=agent.id,
            client_id=client_id,
            secret_hash=hash_secret(client_secret),
        )
    )
    session.add(
        Budget(
            org_id=agent.org_id,
            agent_id=agent.id,
            call_limit=100,
            token_limit=10_000,
            cost_limit=Decimal("10"),
        )
    )
    tool = session.scalar(
        select(Tool).where(Tool.org_id == agent.org_id, Tool.name == "github.read_issue")
    )
    if tool is None:
        tool = Tool(org_id=agent.org_id, name="github.read_issue")
        session.add(tool)
        session.flush()
        session.add(
            ToolVersion(
                org_id=agent.org_id,
                tool_id=tool.id,
                version=1,
                risk_tier="read",
                endpoint="mock://github.read_issue",
            )
        )
    denied_tool = session.scalar(
        select(Tool).where(Tool.org_id == agent.org_id, Tool.name == "sql.query")
    )
    if denied_tool is None:
        denied_tool = Tool(org_id=agent.org_id, name="sql.query")
        session.add(denied_tool)
        session.flush()
        session.add(
            ToolVersion(
                org_id=agent.org_id,
                tool_id=denied_tool.id,
                version=1,
                risk_tier="read",
                endpoint="mock://sql.query",
            )
        )
    print(tool.id)
PY
)"

echo "Granting github.read_issue ($tool_id)"
run_cpctl --api-url "$api_url" grant add "$agent_id" "$tool_id"

echo "Calling allowed and denied tools through the SDK"
API_URL="$api_url" GATEWAY_URL="$gateway_url" CLIENT_ID="$client_id" \
  CLIENT_SECRET="$client_secret" "$python_bin" - <<'PY'
import os

import httpx

from sdk.client import Client

with Client(
    os.environ["API_URL"],
    os.environ["CLIENT_ID"],
    os.environ["CLIENT_SECRET"],
    gateway_url=os.environ["GATEWAY_URL"],
) as client:
    try:
        for label, tool, args in (
            ("ALLOWED", "github.read_issue", {"number": 7}),
            ("DENIED", "sql.query", {"query": "SELECT 1"}),
        ):
            client._token = None
            response = client.gateway.post(
                "/call",
                json={"tool": tool, "args": args},
                headers={"Authorization": f"Bearer {client.token()}"},
            )
            print(f"{label}_HTTP_STATUS={response.status_code}")
            print(response.text)
    except httpx.HTTPError as exc:
        status = exc.response.status_code if isinstance(exc, httpx.HTTPStatusError) else "unavailable"
        print(f"HTTP_STATUS={status}")
        print(str(exc))
PY
