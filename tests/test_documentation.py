import re
from pathlib import Path

ROOT = Path(__file__).parents[1]


def section(text: str, heading: str) -> str:
    match = re.search(
        rf"^## {re.escape(heading)}\s*$\n(.*?)(?=^## |\Z)",
        text,
        flags=re.MULTILINE | re.DOTALL,
    )
    assert match, f"missing section: {heading}"
    return match.group(1)


def table_rows(text: str) -> dict[str, str]:
    rows = {}
    for name, value in re.findall(r"^\| ([^|]+?) \| ([^|]+?) \|$", text, re.MULTILINE):
        if name not in {"Metric", "---"}:
            rows[name] = value
    return rows


def test_readme_contains_required_project_documentation() -> None:
    readme = (ROOT / "README.md").read_text()
    for heading in [
        "Architecture",
        "Measured results",
        "Tradeoffs",
        "Failure modes",
        "What I'd do differently",
        "Quickstart",
    ]:
        assert section(readme, heading).strip()
    architecture = section(readme, "Architecture")
    assert re.search(r"```mermaid\n.+?\n```", architecture, re.DOTALL)
    tradeoffs = section(readme, "Tradeoffs")
    for choice in [
        "Fail-closed vs. fail-open",
        "Short tokens vs. introspection",
        "Sidecar vs. in-process",
    ]:
        assert choice in tradeoffs


def test_readme_results_are_measured_and_match_source() -> None:
    source_rows = table_rows((ROOT / "docs/results.md").read_text())
    readme_rows = table_rows(section((ROOT / "README.md").read_text(), "Measured results"))
    assert readme_rows
    assert all(source_rows.get(name) == value for name, value in readme_rows.items())
    assert "docs/results.md" in section((ROOT / "README.md").read_text(), "Measured results")


def test_demo_contains_runnable_story_and_expected_outcomes() -> None:
    demo = (ROOT / "docs/DEMO.md").read_text()
    for heading in [
        "Goal",
        "Preparation",
        "Walkthrough",
        "Expected outcomes",
        "Recovery and reset",
    ]:
        assert section(demo, heading).strip()
    for behavior in ["deny by default", "approval", "kill switch", "audit"]:
        assert behavior in demo.lower()
    assert "scripts.reset_demo" in demo


def test_local_markdown_links_resolve() -> None:
    documents = [ROOT / "README.md", ROOT / "docs/DEMO.md", ROOT / "docs/DEPLOY.md"]
    for document in documents:
        for target in re.findall(r"\[[^]]+\]\(([^)]+)\)", document.read_text()):
            if "://" in target or target.startswith("#"):
                continue
            path = (document.parent / target.split("#", 1)[0]).resolve()
            assert path.exists(), f"broken link in {document.relative_to(ROOT)}: {target}"
