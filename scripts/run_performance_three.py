import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    runs = []
    run_count = int(os.getenv("PERFORMANCE_RUNS", "3"))
    for number in range(1, run_count + 1):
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
    failures = [run for run in runs if run["overhead_p95_ms"] >= 20]
    print(json.dumps(runs, indent=2))
    if failures:
        raise SystemExit(f"latency gate failed in {len(failures)}/{run_count} runs (budget <20 ms)")
    print(f"latency gate passed in {run_count}/{run_count} runs")


if __name__ == "__main__":
    main()
