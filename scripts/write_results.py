import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def metric(summary: dict, name: str, key: str) -> float:
    return float(summary["metrics"][name][key])


def main() -> None:
    load = json.loads((ROOT / "docs/k6-summary.json").read_text())
    chaos = json.loads((ROOT / "docs/chaos_results.json").read_text())
    direct_p50 = metric(load, "direct_latency", "med")
    direct_p95 = metric(load, "direct_latency", "p(95)")
    gateway_p50 = metric(load, "gateway_latency", "med")
    gateway_p95 = metric(load, "gateway_latency", "p(95)")
    overhead_p50 = gateway_p50 - direct_p50
    overhead_p95 = gateway_p95 - direct_p95
    body = f"""# Measured Results

| Metric | Measured value |
|---|---:|
| Direct p50 | {direct_p50:.3f} ms |
| Direct p95 | {direct_p95:.3f} ms |
| Gateway p50 | {gateway_p50:.3f} ms |
| Gateway p95 | {gateway_p95:.3f} ms |
| Gateway overhead p50 | {overhead_p50:.3f} ms |
| Gateway overhead p95 | {overhead_p95:.3f} ms |
| OPA-down fail-closed | {str(chaos["opa_down_denied"]).lower()} |
| Redis-down fail-closed | {str(chaos["redis_down_denied"]).lower()} |
"""
    (ROOT / "docs/results.md").write_text(body)
    print(f"gateway_overhead_p50_ms={overhead_p50:.3f} gateway_overhead_p95_ms={overhead_p95:.3f}")


if __name__ == "__main__":
    main()
