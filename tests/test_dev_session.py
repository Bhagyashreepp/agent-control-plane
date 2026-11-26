import json
from base64 import b64decode

import pytest
from itsdangerous import TimestampSigner

from scripts import dev_session


def test_dev_session_cookie_uses_starlette_format() -> None:
    cookie = dev_session.session_cookie("user-id", "demo-admin", "test-secret")
    payload = TimestampSigner("test-secret").unsign(cookie)
    assert json.loads(b64decode(payload))["identity"] == {
        "user_id": "user-id",
        "org_id": dev_session.ORG_ID,
        "subject": "demo-admin",
    }


def test_dev_session_refuses_non_local_environment(monkeypatch) -> None:
    monkeypatch.setenv("ENV", "production")
    monkeypatch.setenv("SESSION_SECRET", "test-secret")
    with pytest.raises(SystemExit, match="ENV=local"):
        dev_session.main()
