import re
import shutil
import subprocess
from pathlib import Path

WORKFLOW = Path(".github/workflows/ci.yml")


def test_ci_workflow_uses_no_yaml_merge_keys_or_aliases() -> None:
    workflow = WORKFLOW.read_text()
    assert "<<:" not in workflow
    assert re.search(r"(?:^|[\s\[,])\*[A-Za-z_][\w-]*", workflow, re.MULTILINE) is None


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
