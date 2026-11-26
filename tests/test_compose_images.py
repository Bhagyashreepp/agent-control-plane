from pathlib import Path

import yaml


def test_gateway_image_copies_every_packaged_module() -> None:
    dockerfile = Path("gateway/Dockerfile").read_text()
    pyproject = Path("pyproject.toml").read_text()

    for package in ("api", "gateway", "sdk"):
        assert f'"{package}"' in pyproject
        assert f"COPY {package} ./{package}" in dockerfile


def test_api_uses_compose_redis_for_revocation() -> None:
    compose = yaml.safe_load(Path("docker-compose.yml").read_text())

    assert compose["services"]["api"]["environment"]["REDIS_URL"] == "redis://redis:6379/0"
