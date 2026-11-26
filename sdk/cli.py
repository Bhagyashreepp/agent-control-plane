import argparse
import json
import os

import httpx


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(prog="cpctl")
    root.add_argument("--api-url", default=os.getenv("CONTROL_PLANE_URL", "http://localhost:8000"))
    commands = root.add_subparsers(dest="resource", required=True)
    agent = commands.add_parser("agent")
    agent_sub = agent.add_subparsers(dest="action", required=True)
    create = agent_sub.add_parser("create")
    create.add_argument("name")
    grant = commands.add_parser("grant")
    grant_sub = grant.add_subparsers(dest="action", required=True)
    add = grant_sub.add_parser("add")
    add.add_argument("agent_id")
    add.add_argument("tool_id")
    revoke = commands.add_parser("revoke")
    revoke.add_argument("agent_id")
    audit = commands.add_parser("audit")
    audit.add_argument("action", choices=["verify"])
    return root


def execute(args: argparse.Namespace, client: httpx.Client) -> dict[str, object]:
    if args.resource == "agent":
        response = client.post("/registry/agents", json={"name": args.name})
    elif args.resource == "grant":
        response = client.post("/grants", json={"agent_id": args.agent_id, "tool_id": args.tool_id})
    elif args.resource == "revoke":
        response = client.post(f"/agents/{args.agent_id}/revoke")
    else:
        response = client.post("/audit/verify")
    response.raise_for_status()
    return response.json()


def main() -> None:
    args = parser().parse_args()
    session_cookie = os.getenv("CONTROL_PLANE_SESSION")
    cookies = {"session": session_cookie} if session_cookie else None
    with httpx.Client(base_url=args.api_url, timeout=10, cookies=cookies) as client:
        print(json.dumps(execute(args, client), sort_keys=True))
