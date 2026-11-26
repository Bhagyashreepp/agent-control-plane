import os
from datetime import UTC, datetime

import httpx

OPA_URL = os.getenv("OPA_URL", "http://127.0.0.1:8181")
opa_client = httpx.Client(timeout=2)


def evaluate_policy(
    *,
    agent: dict[str, object],
    tool: dict[str, object],
    args: dict[str, object],
    environment: str,
    call_count: int = 0,
) -> str:
    policy_input = {
        "agent": agent,
        "tool": tool,
        "args": args,
        "env": environment,
        "time": datetime.now(UTC).isoformat(),
        "call_count": call_count,
    }
    try:
        response = opa_client.post(
            f"{OPA_URL}/v1/data/agent_control_plane/decision",
            json={"input": policy_input},
        )
        response.raise_for_status()
        decision = response.json().get("result")
    except (httpx.HTTPError, ValueError):
        return "deny"
    return decision if decision in {"allow", "deny", "require_approval"} else "deny"
