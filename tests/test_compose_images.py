from pathlib import Path


def test_gateway_image_copies_every_packaged_module() -> None:
    dockerfile = Path("gateway/Dockerfile").read_text()
    pyproject = Path("pyproject.toml").read_text()

    for package in ("api", "gateway", "sdk"):
        assert f'"{package}"' in pyproject
        assert f"COPY {package} ./{package}" in dockerfile
