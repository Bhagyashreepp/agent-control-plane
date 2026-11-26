from urllib.parse import parse_qs, urlparse

from fastapi.testclient import TestClient

from api import auth
from api.main import app
from api.models import User
from scripts.seed import ORG_ID


def test_oidc_login_flow(monkeypatch) -> None:
    client = TestClient(app)
    login = client.get("/auth/login", follow_redirects=False)
    assert login.status_code == 307
    query = parse_qs(urlparse(login.headers["location"]).query)
    assert urlparse(login.headers["location"]).netloc == "localhost:8080"
    state = query["state"][0]
    assert query["response_type"] == ["code"]

    async def fake_exchange(code: str) -> dict[str, str]:
        assert code == "authorization-code"
        return {"sub": "oidc-user", "email": "oidc@example.invalid", "org_id": ORG_ID}

    monkeypatch.setattr(auth, "exchange_code", fake_exchange)
    callback = client.get(
        "/auth/callback",
        params={"code": "authorization-code", "state": state},
        follow_redirects=False,
    )
    assert callback.status_code == 307
    assert callback.headers["location"] == "http://localhost:3000"
    with auth.SessionLocal() as session:
        assert (
            session.query(User).filter_by(org_id=ORG_ID, subject="oidc-user").one().email
            == "oidc@example.invalid"
        )


def test_oidc_callback_rejects_bad_state() -> None:
    response = TestClient(app).get("/auth/callback", params={"code": "code", "state": "wrong"})
    assert response.status_code == 400
