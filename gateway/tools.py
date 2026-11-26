from collections.abc import Callable


def github_read_issue(args: dict[str, object]) -> dict[str, object]:
    return {"number": args.get("number"), "title": "Mock issue", "state": "open"}


def sql_query(args: dict[str, object]) -> dict[str, object]:
    return {"columns": ["result"], "rows": [[1]], "query": args.get("query")}


def email_send(args: dict[str, object]) -> dict[str, object]:
    return {"message_id": "mock-message-1", "accepted": [args.get("to")]}


def sql_drop_table(args: dict[str, object]) -> dict[str, object]:
    return {"dropped": args.get("table"), "simulated": True}


MOCK_TOOLS: dict[str, Callable[[dict[str, object]], dict[str, object]]] = {
    "github.read_issue": github_read_issue,
    "sql.query": sql_query,
    "email.send": email_send,
    "sql.drop_table": sql_drop_table,
}
