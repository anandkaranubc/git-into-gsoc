"""Guards for the GitHub Actions workflows: pinned actions, explicit permissions, check names."""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
# GitHub runs .yaml files too, and one would skip every guard below.
WORKFLOWS = sorted((ROOT / ".github" / "workflows").glob("*.y*ml"))
# The main branch ruleset requires these check names; renaming a job blocks every merge.
REQUIRED_CHECKS = {
    "Quality",
    "Test (Python 3.11)",
    "Test (Python 3.13)",
    "Test (Python 3.14)",
    "Test (macOS, Python 3.12)",
    "Test (Windows, Python 3.12)",
    "Installer smoke",
    "Installer smoke (Windows)",
}


def test_workflows_are_found() -> None:
    assert {p.name for p in WORKFLOWS} >= {"ci.yml", "release.yml", "mcp-registry.yml"}


@pytest.mark.parametrize("workflow", WORKFLOWS, ids=lambda p: p.name)
def test_actions_are_pinned_to_a_commit_with_a_version_comment(workflow: Path) -> None:
    # A tag or branch can be moved to new code; a commit cannot. The comment lets
    # Dependabot and people see which release the commit is.
    for line in workflow.read_text(encoding="utf-8").splitlines():
        match = re.match(r"\s*(?:- )?uses:\s*(\S+)(.*)", line)
        if not match or match.group(1).startswith("./"):
            continue
        ref = match.group(1).partition("@")[2]
        assert re.fullmatch(r"[0-9a-f]{40}", ref), f"{workflow.name}: pin {line.strip()!r}"
        assert re.fullmatch(r"\s+# v\d+(\.\d+)*", match.group(2)), f"{workflow.name}: {line!r}"


@pytest.mark.parametrize("workflow", WORKFLOWS, ids=lambda p: p.name)
def test_every_workflow_sets_token_permissions(workflow: Path) -> None:
    # Without a top-level block the token gets the repository default, which can be write.
    assert re.search(r"^permissions:", workflow.read_text(encoding="utf-8"), re.M)


def test_required_check_names_still_exist() -> None:
    text = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    names = set(re.findall(r"^    name: (.+)$", text, re.M))
    names |= {f"Test ({label})" for label in re.findall(r'label: "([^"]+)"', text)}
    assert names >= REQUIRED_CHECKS


@pytest.mark.parametrize("workflow", WORKFLOWS, ids=lambda p: p.name)
def test_every_checkout_drops_its_token(workflow: Path) -> None:
    # By default checkout leaves the job's token in .git/config, where every later step
    # can read it. live.yml had the one checkout without this (health audit, 2026-12-09).
    # Each "- " starts a list item, so the setting must sit in the checkout's own step.
    for step in re.split(r"^\s*- ", workflow.read_text(encoding="utf-8"), flags=re.M):
        if "uses: actions/checkout@" in step:
            assert re.search(r"^\s+persist-credentials: false$", step, re.M), step


@pytest.mark.parametrize("name", ["release.yml", "mcp-registry.yml"])
def test_a_job_that_publishes_installs_only_pinned_tools(name: str) -> None:
    # Both ran "pip install -U pip build", and build then fetched hatchling: one bad upload
    # to PyPI could have changed the package people install (audit, 2026-12-24).
    text = (ROOT / ".github" / "workflows" / name).read_text(encoding="utf-8")
    installs = re.findall(r"^.*\bpip install\b.*$", text, re.M)
    assert installs
    for line in installs:
        assert "--require-hashes -r .github/requirements/release.txt" in line, line
    assert all(
        "--no-isolation" in line for line in re.findall(r"^.*python -m build.*$", text, re.M)
    )


def test_the_pinned_build_tools_cover_what_pyproject_asks_for() -> None:
    # The release builds without downloading, so a tool added to pyproject.toml alone would
    # first fail on release day.
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    folder = ROOT / ".github" / "requirements"
    asked = (folder / "release.in").read_text(encoding="utf-8").splitlines()
    assert set(pyproject["build-system"]["requires"]) <= set(asked)
    pinned = re.findall(r"^([a-z0-9-]+)==", (folder / "release.txt").read_text("utf-8"), re.M)
    assert {re.split(r"[><=]", line)[0] for line in asked if line[:1].isalpha()} <= set(pinned)
