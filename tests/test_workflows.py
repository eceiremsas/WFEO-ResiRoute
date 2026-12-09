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


def _job(text: str, name: str) -> str:
    """Body of job ``name`` (two-space indented key under ``jobs:``)."""
    body = ("\n" + text.split("\njobs:\n", 1)[1]).split(f"\n  {name}:\n", 1)[1]
    return re.split(r"\n  (?=\S)", body, maxsplit=1)[0]


def test_pages_write_and_oidc_only_in_the_deploy_job():
    pages = (WF / "pages.yml").read_text(encoding="utf-8")
    top = pages.split("\njobs:\n", 1)[0]
    # The build job installs third-party packages and runs project code: it must not be able
    # to write Pages or mint an OIDC token. Only the deploy job gets those scopes.
    assert "pages: write" not in top and "id-token: write" not in top
    assert "contents: read" in top
    build, deploy = _job(pages, "build"), _job(pages, "deploy")
    assert "pages: write" not in build and "id-token: write" not in build
    assert "pages: write" in deploy and "id-token: write" in deploy
    assert "actions/configure-pages@" in deploy and "actions/configure-pages@" not in build


def test_checkouts_do_not_persist_the_token():
    for wf in WF.glob("*.yml"):
        text = wf.read_text(encoding="utf-8")
        steps = text.split("uses: actions/checkout@")[1:]
        for step in steps:
            head = step.split("\n      - ", 1)[0]
            assert "persist-credentials: false" in head, wf.name
