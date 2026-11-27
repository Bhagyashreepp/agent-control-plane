from pathlib import Path

import yaml

from api.permissions import ROLE_PERMISSIONS, has_permission

ROOT = Path(__file__).resolve().parents[1]
ACTIONS = [
    "registry:read",
    "registry:write",
    "agent:write",
    "grant:write",
    "audit:read",
    "approval:read",
    "approval:decide",
    "call:execute",
    "policy:write",
    "org:delete",
]


def generate() -> list[dict[str, object]]:
    cases: list[dict[str, object]] = []
    for role in ROLE_PERMISSIONS:
        for action in ACTIONS:
            for tenant_match in (True, False):
                cases.append(
                    {
                        "kind": "human",
                        "role": role,
                        "action": action,
                        "tenant_match": tenant_match,
                        "expected": tenant_match and has_permission(frozenset({role}), action),
                    }
                )
    for agent_env in ("dev", "staging", "prod", "dev"):
        for risk in ("read", "write", "destructive", "external"):
            for call_env in ("dev", "staging", "prod"):
                for tenant_match in (True, False):
                    cases.append(
                        {
                            "kind": "agent",
                            "agent_env": agent_env,
                            "tool_risk": risk,
                            "call_env": call_env,
                            "tenant_match": tenant_match,
                            "expected": tenant_match
                            and agent_env == call_env
                            and risk in {"read", "write"},
                        }
                    )
    for failure_mode in (
        "missing_token",
        "expired_token",
        "bad_signature",
        "wrong_org",
        "revoked_agent",
        "dependency_outage",
    ):
        cases.append({"kind": "failure_mode", "failure_mode": failure_mode, "expected": False})
    return cases


if __name__ == "__main__":
    destination = ROOT / "tests/authz/scenarios.yaml"
    destination.parent.mkdir(parents=True, exist_ok=True)
    cases = generate()
    destination.write_text(yaml.safe_dump({"cases": cases}, sort_keys=False))
    print(f"generated {len(cases)} authorization scenarios")
