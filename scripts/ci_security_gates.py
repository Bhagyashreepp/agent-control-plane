import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(*command: str) -> None:
    print(f"gate: {' '.join(command)}", flush=True)
    subprocess.run(command, cwd=ROOT, check=True)


def latency_gate() -> None:
    summary = json.loads((ROOT / "docs/k6-summary.json").read_text())
    direct = float(summary["metrics"]["direct_latency"]["p(95)"])
    gateway = float(summary["metrics"]["gateway_latency"]["p(95)"])
    overhead = gateway - direct
    print(f"gate: latency p95 overhead={overhead:.3f}ms budget=20.000ms", flush=True)
    if overhead >= 20:
        raise SystemExit(f"latency gate failed: {overhead:.3f}ms >= 20.000ms")


def main() -> None:
    run(sys.executable, "-m", "ruff", "check", ".")
    run(sys.executable, "-m", "ruff", "format", "--check", ".")
    run(sys.executable, "-m", "pytest", "-q")
    run(
        "docker",
        "run",
        "--rm",
        "-v",
        f"{ROOT / 'policies'}:/policies:ro",
        "openpolicyagent/opa:0.70.0",
        "test",
        "/policies",
    )
    run(sys.executable, "-m", "pytest", "-q", "tests/authz/test_scenarios.py")
    run(sys.executable, "-m", "tests.attacks.run_attacks")
    run(sys.executable, "-m", "scripts.verify_audit")
    latency_gate()
    print("all CI security gates passed")


if __name__ == "__main__":
    main()
