import json
import re
import subprocess
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    expected = {
        "control_plane_tool_calls_total",
        "control_plane_tool_cost_total",
        "control_plane_approval_latency_seconds",
    }
    for url in ("http://localhost:8000/metrics", "http://localhost:8001/metrics"):
        response = httpx.get(url, timeout=10)
        response.raise_for_status()
        assert all(series in response.text for series in expected)
    dashboard = json.loads((ROOT / "infra/grafana/dashboards/control-plane.json").read_text())
    assert dashboard["uid"] == "agent-control-plane"
    assert len(dashboard["panels"]) >= 3

    httpx.get("http://localhost:8000/health", timeout=10).raise_for_status()
    httpx.get("http://localhost:8001/health", timeout=10).raise_for_status()
    time.sleep(1)
    logs = subprocess.run(
        ["docker", "compose", "logs", "api", "gateway"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    assert re.search(r'"trace_id":\s*"0x[0-9a-f]+"', logs)
    assert re.search(r'"span_id":\s*"0x[0-9a-f]+"', logs)
    print("live metrics, Grafana JSON, and trace spans passed")


if __name__ == "__main__":
    main()
