import httpx
from fastapi.testclient import TestClient

from gateway import policy
from gateway.main import app


def test_opa_unreachable_denies(monkeypatch) -> None:
    def stopped(*args, **kwargs):
        raise httpx.ConnectError("OPA stopped")

    monkeypatch.setattr(policy.httpx, "post", stopped)
    assert policy.evaluate_policy(agent={}, tool={}, args={}, environment="dev") == "deny"
    assert TestClient(app).get("/health").status_code == 200
