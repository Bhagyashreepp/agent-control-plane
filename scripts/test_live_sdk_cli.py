import os
from datetime import UTC, datetime
from uuid import uuid4

import httpx
from sqlalchemy import select

from api.database import SessionLocal
from api.models import Role, User, UserRole
from scripts.dev_session import session_cookie
from scripts.seed import ORG_ID
from sdk.cli import execute, parser
from sdk.client import Client


def checked(response: httpx.Response) -> dict[str, object]:
    response.raise_for_status()
    return response.json()


def main() -> None:
    api_url = os.getenv("CONTROL_PLANE_URL", "http://localhost:8000")
    gateway_url = os.getenv("CONTROL_PLANE_GATEWAY_URL", "http://localhost:8001")
    secret = os.getenv("SESSION_SECRET", "local-development-session-key-change-me")
    with SessionLocal() as database:
        user = database.scalar(
            select(User)
            .join(UserRole, UserRole.user_id == User.id)
            .join(Role, Role.id == UserRole.role_id)
            .where(User.org_id == ORG_ID, Role.name == "org_admin")
        )
        if user is None:
            raise SystemExit("seeded live org admin missing")
        cookie = session_cookie(user.id, user.subject, secret)

    suffix = uuid4().hex
    with httpx.Client(base_url=api_url, cookies={"session": cookie}, timeout=15) as api:
        agent = execute(parser().parse_args(["agent", "create", f"live-sdk-{suffix}"]), api)
        agent_id = str(agent["id"])
        checked(api.post(f"/registry/agents/{agent_id}/versions", json={"environment": "dev"}))
        credential = checked(
            api.post(
                f"/registry/agents/{agent_id}/credentials",
                json={"client_id": f"live-sdk-{suffix}"},
            )
        )
        checked(api.post(f"/registry/agents/{agent_id}/budget", json={}))
        tool = checked(api.post("/registry/tools", json={"name": f"live.read-{suffix}"}))
        tool_id = str(tool["id"])
        checked(
            api.post(
                f"/registry/tools/{tool_id}/versions",
                json={"risk_tier": "read", "endpoint": "mock://github.read_issue"},
            )
        )
        execute(parser().parse_args(["grant", "add", agent_id, tool_id]), api)
        execute(parser().parse_args(["audit", "verify"]), api)

        with Client(
            api_url,
            str(credential["client_id"]),
            str(credential["client_secret"]),
            gateway_url=gateway_url,
        ) as sdk:
            first = sdk.call_tool(str(tool["name"]), {"number": 1})
            sdk._expires_at = datetime.min.replace(tzinfo=UTC)
            second = sdk.call_tool(str(tool["name"]), {"number": 2})
            assert first["result"]["number"] == 1
            assert second["result"]["number"] == 2

        execute(parser().parse_args(["revoke", agent_id]), api)
        with Client(
            api_url,
            str(credential["client_id"]),
            str(credential["client_secret"]),
            gateway_url=gateway_url,
        ) as revoked:
            try:
                revoked.call_tool(str(tool["name"]), {})
            except httpx.HTTPStatusError as exc:
                assert exc.response.status_code == 403
            else:
                raise AssertionError("revoked live agent was allowed")
    print("live SDK refresh and all cpctl commands passed")


if __name__ == "__main__":
    main()
