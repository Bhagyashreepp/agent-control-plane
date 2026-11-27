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
        return {
            "sub": "demo-admin",
            "email": "admin@example.invalid",
            "org_id": ORG_ID,
            "id_token": "signed-keycloak-id-token",
        }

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
            session.query(User).filter_by(org_id=ORG_ID, subject="demo-admin").one().email
            == "admin@example.invalid"
        )

    dashboard = client.get("/dashboard")
    assert dashboard.status_code == 200
    assert dashboard.json()["identity"] == {
        "name": "admin@example.invalid",
        "roles": ["org_admin"],
    }

    logout = client.post("/auth/logout")
    assert logout.status_code == 200
    assert logout.json()["status"] == "logged_out"
    logout_query = parse_qs(urlparse(logout.json()["logout_url"]).query)
    assert urlparse(logout.json()["logout_url"]).path.endswith("/protocol/openid-connect/logout")
    assert logout_query == {
        "client_id": ["control-plane-web"],
        "id_token_hint": ["signed-keycloak-id-token"],
        "post_logout_redirect_uri": ["http://localhost:3000/?signed_out=1"],
    }
    assert "session=null" in logout.headers["set-cookie"]
    assert client.get("/dashboard").status_code == 401


def test_oidc_callback_rejects_bad_state() -> None:
    response = TestClient(app).get("/auth/callback", params={"code": "code", "state": "wrong"})
    assert response.status_code == 400
