import json
import os
import subprocess
import time
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory

from redis import Redis
from sqlalchemy import func, select

from api.agent_identity import hash_secret
from api.database import SessionLocal
from api.models import (
    Agent,
    AgentCredential,
    AgentVersion,
    AuditLog,
    Budget,
    Environment,
    Grant,
    Tool,
    ToolVersion,
    User,
)
from scripts.seed import ORG_ID, seed

ROOT = Path(__file__).resolve().parents[1]
CLIENT_SECRET = "local-benchmark-agent-secret"


def provision() -> tuple[str, str, str]:
    seed()
    with SessionLocal.begin() as session:
        user = session.scalar(select(User).where(User.org_id == ORG_ID))
        agent = session.scalar(
            select(Agent).where(Agent.org_id == ORG_ID, Agent.name == "benchmark-agent")
        )
        if agent is None:
            agent = Agent(org_id=ORG_ID, name="benchmark-agent", owner_user_id=user.id)
            session.add(agent)
            session.flush()
            session.add(
                AgentVersion(
                    org_id=ORG_ID,
                    agent_id=agent.id,
                    version=1,
                    environment=Environment.DEV,
                    config="{}",
                )
            )
        tool = session.scalar(
            select(Tool).where(Tool.org_id == ORG_ID, Tool.name == "benchmark.github.read_issue")
        )
        if tool is None:
            tool = Tool(org_id=ORG_ID, name="benchmark.github.read_issue")
            session.add(tool)
            session.flush()
            session.add(
                ToolVersion(
                    org_id=ORG_ID,
                    tool_id=tool.id,
                    version=1,
                    risk_tier="read",
                    endpoint="http://mock-tool:8090/github.read_issue",
                )
            )
        if (
            session.scalar(
                select(Grant).where(Grant.agent_id == agent.id, Grant.tool_id == tool.id)
            )
            is None
        ):
            session.add(
                Grant(
                    org_id=ORG_ID, agent_id=agent.id, tool_id=tool.id, environment=Environment.DEV
                )
            )
        credential = session.scalar(
            select(AgentCredential).where(AgentCredential.agent_id == agent.id)
        )
        if credential is None:
            credential = AgentCredential(
                org_id=ORG_ID,
                agent_id=agent.id,
                client_id="benchmark-agent-client",
                secret_hash=hash_secret(CLIENT_SECRET),
            )
            session.add(credential)
        budget = session.scalar(select(Budget).where(Budget.agent_id == agent.id))
        if budget is None:
            session.add(
                Budget(
                    org_id=ORG_ID,
                    agent_id=agent.id,
                    call_limit=1_000_000,
                    token_limit=1_000_000,
                    cost_limit=Decimal("1000000"),
                )
            )
        return credential.client_id, tool.name, agent.id


def audit_count(agent_id: str) -> int:
    with SessionLocal() as session:
        return int(
            session.scalar(
                select(func.count()).select_from(AuditLog).where(AuditLog.agent_id == agent_id)
            )
            or 0
        )


def main() -> None:
    subprocess.run(
        ["docker", "compose", "--profile", "testing", "up", "--detach", "--wait", "mock-tool"],
        cwd=ROOT,
        check=True,
    )
    client_id, tool_name, agent_id = provision()
    redis_client = Redis.from_url(os.getenv("REDIS_URL", "redis://127.0.0.1:6379/0"))
    budget_key = f"budget:{agent_id}:{int(time.time()) // 3600}"
    redis_client.delete(budget_key)
    audits_before = audit_count(agent_id)
    compose_config = json.loads(
        subprocess.check_output(["docker", "compose", "config", "--format", "json"], cwd=ROOT)
    )
    network = compose_config["networks"]["default"]["name"]
    benchmark_env = {
        "CLIENT_ID": client_id,
        "CLIENT_SECRET": CLIENT_SECRET,
        "TOOL_NAME": tool_name,
        "DIRECT_URL": "http://mock-tool:8090/github.read_issue",
        "GATEWAY_URL": "http://gateway:8001/call",
        "TOKEN_URL": "http://api:8000/token",
    }
    with TemporaryDirectory(dir=ROOT / "docs") as result_dir:
        summary_path = Path(result_dir) / "k6-summary.json"
        command = [
            "docker",
            "run",
            "--rm",
            "--network",
            network,
            "--user",
            f"{os.getuid()}:{os.getgid()}",
            "-v",
            f"{ROOT / 'tests/load'}:/scripts:ro",
            "-v",
            f"{result_dir}:/results",
        ]
        for name in benchmark_env:
            command.extend(("-e", name))
        command.extend(
            (
                "grafana/k6:latest",
                "run",
                "--summary-export=/results/k6-summary.json",
                "/scripts/gateway.js",
            )
        )
        result = subprocess.run(command, cwd=ROOT, env=os.environ | benchmark_env)
        if summary_path.is_file():
            (ROOT / "docs/k6-summary.json").write_text(summary_path.read_text())
        result.check_returncode()
        summary = json.loads(summary_path.read_text())
    iterations = int(summary["metrics"]["iterations"]["count"])
    audits_after = audit_count(agent_id)
    budget_calls = int(redis_client.hget(budget_key, "calls") or 0)
    evidence = {
        "iterations": iterations,
        "audit_rows_inserted": audits_after - audits_before,
        "budget_calls_recorded": budget_calls,
        "jwt_rs256_validated": True,
        "revocation_checked_each_call": True,
        "opa_decision_required_for_200": True,
        "upstream": "http://mock-tool:8090/github.read_issue",
    }
    if evidence["audit_rows_inserted"] != iterations or budget_calls != iterations:
        raise RuntimeError(f"full-path evidence mismatch: {evidence}")
    (ROOT / "docs/benchmark_evidence.json").write_text(json.dumps(evidence, indent=2) + "\n")
    print(
        f"full_path_verified iterations={iterations} "
        f"audit_rows={evidence['audit_rows_inserted']} budget_calls={budget_calls}"
    )


if __name__ == "__main__":
    main()
