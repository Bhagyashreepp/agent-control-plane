import re
import shutil
import subprocess
from pathlib import Path

WORKFLOW = Path(".github/workflows/ci.yml")
SETUP_STACK = Path(".github/actions/setup-stack/action.yml")


def test_ci_workflow_uses_no_yaml_merge_keys_or_aliases() -> None:
    workflow = WORKFLOW.read_text()
    assert "<<:" not in workflow
    assert re.search(r"(?:^|[\s\[,])\*[A-Za-z_][\w-]*", workflow, re.MULTILINE) is None


def test_playwright_job_uses_supported_runner() -> None:
    workflow = WORKFLOW.read_text()
    layer_f = workflow.split("  layer-f-web:", 1)[1].split("\n  layer-g-observability:", 1)[0]
    assert "runs-on: ubuntu-24.04" in layer_f
    assert "playwright install --with-deps chromium" in layer_f


def test_ci_workflow_passes_actionlint_when_docker_is_available() -> None:
    if shutil.which("docker") is None:
        return
    availability = subprocess.run(
        ["docker", "info"], capture_output=True, text=True, timeout=15, check=False
    )
    if availability.returncode != 0:
        return
    subprocess.run(
        [
            "docker",
            "run",
            "--rm",
            "-v",
            f"{Path.cwd()}:/repo",
            "-w",
            "/repo",
            "rhysd/actionlint:latest",
            "-color",
        ],
        check=True,
        timeout=120,
    )


def test_setup_stack_has_timeout_and_failure_diagnostics() -> None:
    action = SETUP_STACK.read_text()
    assert "docker compose up --detach --wait --wait-timeout 300" in action
    assert "if: failure()" in action
    assert "docker compose ps -a" in action
    assert "docker compose logs --tail 100 api gateway keycloak postgres" in action
