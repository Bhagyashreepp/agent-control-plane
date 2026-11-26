from decimal import Decimal
from uuid import uuid4

from gateway.budgets import enforce_budget, redis_client


def check_limit(kind: str) -> str:
    agent_id = str(uuid4())
    values = {
        "tokens": 0,
        "cost": Decimal("0"),
        "call_limit": 10,
        "token_limit": 10,
        "cost_limit": Decimal("10"),
    }
    if kind == "calls":
        values["call_limit"] = 1
        assert enforce_budget(agent_id, **values) is None
        return enforce_budget(agent_id, **values) or ""
    if kind == "tokens":
        values["tokens"] = 11
    else:
        values["cost"] = Decimal("11")
    return enforce_budget(agent_id, **values) or ""


def test_call_token_and_cost_limits_return_reasons() -> None:
    redis_client.ping()
    assert check_limit("calls") == "call budget exceeded"
    assert check_limit("tokens") == "token budget exceeded"
    assert check_limit("cost") == "cost budget exceeded"
