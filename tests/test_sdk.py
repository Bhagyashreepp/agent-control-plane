import json
import os
from datetime import UTC, datetime
from unittest.mock import patch

import httpx

from sdk.cli import execute, main, parser
from sdk.client import Client


def test_client_fetches_once_and_calls_tool_with_bearer() -> None:
    requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.url.path == "/token":
            return httpx.Response(200, json={"access_token": "signed", "expires_in": 600})
        assert request.headers["authorization"] == "Bearer signed"
        return httpx.Response(200, json={"result": {"ok": True}})

    client = Client("https://control.test", "id", "secret", transport=httpx.MockTransport(handler))
    assert client.call_tool("github.read_issue", {"number": 1})["result"]["ok"]
    assert client.call_tool("github.read_issue", {"number": 2})["result"]["ok"]
    assert [request.url.path for request in requests].count("/token") == 1

    client._expires_at = datetime.min.replace(tzinfo=UTC)
    assert client.call_tool("github.read_issue", {"number": 3})["result"]["ok"]
    assert [request.url.path for request in requests].count("/token") == 2


def test_client_can_use_separate_api_and_gateway_urls() -> None:
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        if request.url.path == "/token":
            return httpx.Response(200, json={"access_token": "signed", "expires_in": 600})
        return httpx.Response(200, json={"result": {"ok": True}})

    client = Client(
        "https://api.control.test",
        "id",
        "secret",
        gateway_url="https://gateway.control.test",
        transport=httpx.MockTransport(handler),
    )
    assert client.call_tool("github.read_issue", {})["result"]["ok"]
    assert seen == ["https://api.control.test/token", "https://gateway.control.test/call"]


def test_cpctl_commands_against_mocked_server() -> None:
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append((request.method, request.url.path, request.content))
        return httpx.Response(200, json={"ok": True})

    client = httpx.Client(base_url="https://control.test", transport=httpx.MockTransport(handler))
    cases = [
        ["agent", "create", "worker"],
        ["grant", "add", "agent-1", "tool-1"],
        ["revoke", "agent-1"],
        ["audit", "verify"],
    ]
    for argv in cases:
        assert execute(parser().parse_args(argv), client) == {"ok": True}
    assert [path for _, path, _ in seen] == [
        "/registry/agents",
        "/grants",
        "/agents/agent-1/revoke",
        "/audit/verify",
    ]
    assert json.loads(seen[0][2]) == {"name": "worker"}


def test_cpctl_passes_configured_session_cookie() -> None:
    captured = {}

    class FakeClient:
        def __init__(self, **kwargs):
            captured.update(kwargs)

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return None

        def post(self, path, **kwargs):
            return httpx.Response(200, json={"ok": True}, request=httpx.Request("POST", path))

    with (
        patch.dict(os.environ, {"CONTROL_PLANE_SESSION": "signed-session"}),
        patch("sdk.cli.httpx.Client", FakeClient),
        patch("sdk.cli.parser") as mocked_parser,
    ):
        mocked_parser.return_value.parse_args.return_value = parser().parse_args(
            ["audit", "verify"]
        )
        main()

    assert captured["cookies"] == {"session": "signed-session"}
