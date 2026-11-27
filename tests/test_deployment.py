import tomllib
from pathlib import Path


def test_deployment_configuration_and_documentation() -> None:
    config = tomllib.loads(Path("fly.toml").read_text())
    assert config["deploy"]["release_command"] == "alembic upgrade head"
    assert config["http_service"]["force_https"] is True
    assert config["http_service"]["internal_port"] == 8000
    assert config["http_service"]["checks"][0]["path"] == "/health"
    deploy = Path("docs/DEPLOY.md").read_text()
    for section in ["## Secrets", "## Release", "## Public demo reset", "## Rollback"]:
        assert section in deploy
    assert "scripts.reset_demo" in deploy
    assert "fly config validate -c fly.toml" in deploy
    assert "DATABASE_URL" in deploy and "REDIS_URL" in deploy
    assert "ENV" not in config.get("env", {})
    assert Path("infra/demo-reset.cron").read_text().startswith("0 3 * * *")


def test_local_keycloak_and_session_configuration() -> None:
    compose = Path("docker-compose.yml").read_text()
    realm = Path("infra/keycloak/realm.json").read_text()
    assert '"8080:8080"' in compose
    assert "KEYCLOAK_PUBLIC_URL: http://localhost:8080" in compose
    assert "KEYCLOAK_URL: http://host.docker.internal:8080" in compose
    assert "KC_HOSTNAME: http://localhost:8080" in compose
    assert "ENV: local" in compose
    assert '"http://localhost:8000/auth/callback"' in realm
    assert '"post.logout.redirect.uris": "http://localhost:3000/*"' in realm
    assert '"username":"admin"' in realm


def test_deployment_image_contains_release_and_reset_assets() -> None:
    dockerfile = Path("api/Dockerfile").read_text()
    for asset in [
        "COPY api ./api",
        "COPY sdk ./sdk",
        "COPY scripts ./scripts",
        "COPY alembic.ini ./",
    ]:
        assert asset in dockerfile
    reset = Path("scripts/reset_demo.py").read_text()
    assert 'os.getenv("REDIS_URL"' in reset
    assert 'scan_iter(match=f"budget:{agent_id}:*"' in reset
