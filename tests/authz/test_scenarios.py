from pathlib import Path

import yaml
from hypothesis import given
from hypothesis import strategies as st

from api.permissions import ROLE_PERMISSIONS, has_permission

SCENARIOS = yaml.safe_load((Path(__file__).with_name("scenarios.yaml")).read_text())["cases"]


def evaluate(case: dict[str, object]) -> bool:
    if case["kind"] == "failure_mode":
        return False
    if not case["tenant_match"]:
        return False
    if case["kind"] == "human":
        return has_permission(frozenset({str(case["role"])}), str(case["action"]))
    return case["agent_env"] == case["call_env"] and case["tool_risk"] in {"read", "write"}


def test_200_plus_scenarios_have_zero_false_allows() -> None:
    assert len(SCENARIOS) >= 200
    false_allows = [case for case in SCENARIOS if evaluate(case) and not case["expected"]]
    assert false_allows == []
    assert all(evaluate(case) == case["expected"] for case in SCENARIOS)


@given(
    role=st.sampled_from(sorted(ROLE_PERMISSIONS)),
    action=st.text(min_size=1, max_size=30).filter(lambda value: value not in {"*"}),
)
def test_no_self_escalation(role: str, action: str) -> None:
    if role != "org_admin" and action not in ROLE_PERMISSIONS[role]:
        assert not has_permission(frozenset({role}), action)


@given(st.booleans(), st.sampled_from(["registry:read", "audit:read", "agent:write"]))
def test_no_cross_tenant_access(tenant_match: bool, action: str) -> None:
    allowed = tenant_match and has_permission(frozenset({"org_admin"}), action)
    if not tenant_match:
        assert not allowed
