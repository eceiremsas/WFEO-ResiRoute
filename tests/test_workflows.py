"""GitHub workflow guards (text checks; PyYAML is not a dependency)."""

import re
from pathlib import Path

WF = Path(__file__).resolve().parent.parent / ".github" / "workflows"


def test_pages_deploys_only_after_ci_succeeds_on_main():
    pages = (WF / "pages.yml").read_text(encoding="utf-8")
    ci_name = re.search(r"^name:\s*(.+)$", (WF / "ci.yml").read_text(encoding="utf-8"), re.M)
    triggers = pages.split("\non:\n", 1)[1].split("\npermissions:", 1)[0]
    assert "push:" not in triggers
    assert f"workflows: [{ci_name.group(1).strip()}]" in triggers
    assert "github.event.workflow_run.conclusion == 'success'" in pages
    assert "github.event.workflow_run.head_branch == 'main'" in pages
    assert "ref: ${{ github.event.workflow_run.head_sha" in pages
    for asset in ("i18n.js", "static-api.js", "istanbul.js"):
        assert asset in pages


def test_dev_ruff_is_pinned():
    pyproject = (WF.parent.parent / "pyproject.toml").read_text(encoding="utf-8")
    assert re.search(r'"ruff==\d+\.\d+\.\d+"', pyproject)
