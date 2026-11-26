import json
from pathlib import Path


def test_web_lint_uses_supported_eslint_cli() -> None:
    package = json.loads(Path("web/package.json").read_text())

    assert package["scripts"]["lint"] == "eslint ."
    assert Path("web/eslint.config.mjs").is_file()
