import json
import subprocess
from pathlib import Path

from gateway import policy
from gateway.revocation import is_revoked

ROOT = Path(__file__).resolve().parents[1]


def compose(*args: str) -> None:
    subprocess.run(["docker", "compose", *args], cwd=ROOT, check=True)


def main() -> None:
    results: dict[str, bool] = {}
    compose("stop", "opa")
    try:
        results["opa_down_denied"] = (
            policy.evaluate_policy(agent={}, tool={}, args={}, environment="dev") == "deny"
        )
    finally:
        compose("start", "opa")
    compose("stop", "redis")
    try:
        results["redis_down_denied"] = is_revoked("chaos-agent")
    finally:
        compose("start", "redis")
    (ROOT / "docs/chaos_results.json").write_text(json.dumps(results, indent=2) + "\n")
    if not all(results.values()):
        raise SystemExit(f"chaos fail-closed check failed: {results}")
    print(json.dumps(results))


if __name__ == "__main__":
    main()
