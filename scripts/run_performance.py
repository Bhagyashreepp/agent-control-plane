import json
import subprocess
import sys
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
RUN_COUNT = 5
P95_OVERHEAD_BUDGET_MS = 35.0


def main() -> None:
    runs = []
    for number in range(1, RUN_COUNT + 1):
        subprocess.run([sys.executable, "-m", "scripts.run_full_benchmark"], cwd=ROOT, check=True)
        summary = json.loads((ROOT / "docs/k6-summary.json").read_text())["metrics"]
        direct = summary["direct_latency"]
        gateway = summary["gateway_latency"]
        runs.append(
            {
                "run": number,
                "iterations": int(summary["iterations"]["count"]),
                "concurrency": int(summary["vus"]["max"]),
                "direct_p50_ms": direct["med"],
                "direct_p95_ms": direct["p(95)"],
                "gateway_p50_ms": gateway["med"],
                "gateway_p95_ms": gateway["p(95)"],
                "overhead_p50_ms": gateway["med"] - direct["med"],
                "overhead_p95_ms": gateway["p(95)"] - direct["p(95)"],
            }
        )
    (ROOT / "docs/performance_runs.json").write_text(json.dumps(runs, indent=2) + "\n")
    subprocess.run([sys.executable, "-m", "scripts.chaos_test"], cwd=ROOT, check=True)
    print(json.dumps(runs, indent=2))
    median_overhead = median(run["overhead_p95_ms"] for run in runs)
    gate_result = (
        f"median p95 overhead={median_overhead:.3f} ms "
        f"(budget <{P95_OVERHEAD_BUDGET_MS:.3f} ms, {RUN_COUNT} runs)"
    )
    if median_overhead >= P95_OVERHEAD_BUDGET_MS:
        raise SystemExit(f"latency gate failed: {gate_result}")
    print(f"latency gate passed: {gate_result}")


if __name__ == "__main__":
    main()
