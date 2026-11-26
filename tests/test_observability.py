import json
from pathlib import Path

from fastapi.testclient import TestClient

from api.main import app as api_app
from gateway.main import app as gateway_app


def test_metrics_and_grafana_dashboard() -> None:
    for app in (api_app, gateway_app):
        response = TestClient(app).get("/metrics")
        assert response.status_code == 200
        assert "control_plane_tool_calls_total" in response.text
    dashboard = Path("infra/grafana/dashboards/control-plane.json")
    body = json.loads(dashboard.read_text())
    assert body["uid"] == "agent-control-plane"
    assert len(body["panels"]) >= 3
