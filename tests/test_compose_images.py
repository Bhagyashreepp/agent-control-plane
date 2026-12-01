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


def test_api_and_gateway_wait_for_core_services_to_be_healthy() -> None:
    compose = yaml.safe_load(Path("docker-compose.yml").read_text())
    expected_dependencies = {"postgres", "redis", "opa", "keycloak"}

    for service_name in ("api", "gateway"):
        dependencies = compose["services"][service_name]["depends_on"]
        assert expected_dependencies <= dependencies.keys()
        assert all(
            dependencies[name]["condition"] == "service_healthy" for name in expected_dependencies
        )


def test_docker_context_excludes_generated_dependency_and_build_trees() -> None:
    ignored = set(Path(".dockerignore").read_text().splitlines())

    assert {".git", ".venv", "web/node_modules", "web/.next", "web/test-results"} <= ignored
