import json

import httpx

from sdk.cli import execute, parser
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
