"""The `orient` command end to end, through the service and the CLI; the pure functions are in
test_orientation.py."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import pytest
import respx
from typer.testing import CliRunner

from git_into_gsoc.cli import app
from git_into_gsoc.service import GSoCToolkit

runner = CliRunner()
API = "https://api.github.com/repos/acme/lib"
NOW = datetime.now(UTC)


def _iso(days: int) -> str:
    return (NOW - timedelta(days=days)).isoformat().replace("+00:00", "Z")


def _tree_entry(path: str, kind: str = "blob") -> dict[str, Any]:
    return {"path": path, "type": kind, "size": 10, "sha": "x"}


def _mock_repo(router: respx.MockRouter) -> None:
    router.get(API).mock(
        return_value=httpx.Response(
            200,
            json={
                "full_name": "acme/lib",
                "html_url": "https://github.com/acme/lib",
                # Plain text on GitHub; as markdown it is a hidden link reference.
                "description": "[Beta]: A library",
                "default_branch": "main",
                "stargazers_count": 300,
                "license": {"spdx_id": "MIT"},
                "pushed_at": _iso(1),
            },
        )
    )
    router.get(f"{API}/git/trees/main").mock(
        return_value=httpx.Response(
            200,
            json={
                "sha": "abc123def456",
                "truncated": False,
                "tree": [
                    _tree_entry("README.md"),
                    _tree_entry("CONTRIBUTING.md"),
                    _tree_entry("AGENTS.md"),
                    _tree_entry("pyproject.toml"),
                    _tree_entry(".github", "tree"),
                    _tree_entry(".github/CODEOWNERS"),
                    _tree_entry(".github/workflows", "tree"),
                    _tree_entry(".github/workflows/ci.yml"),
                    _tree_entry(".github/workflows/check-contribution.yaml"),
                    _tree_entry("src", "tree"),
                    _tree_entry("src/lib", "tree"),
                    _tree_entry("src/lib/__main__.py"),
                    _tree_entry("src/lib/core.py"),
                    _tree_entry("tests", "tree"),
                    _tree_entry("tests/test_core.py"),
                ],
            },
        )
    )
    router.get(f"{API}/rules/branches/main").mock(
        return_value=httpx.Response(
            200,
            json=[
                {"type": "deletion"},
                {"type": "non_fast_forward"},
                {
                    "type": "pull_request",
                    "parameters": {
                        "required_approving_review_count": 2,
                        "require_code_owner_review": True,
                        "dismiss_stale_reviews_on_push": True,
                    },
                },
                {
                    "type": "required_status_checks",
                    "parameters": {
                        "strict_required_status_checks_policy": True,
                        "required_status_checks": [{"context": "ci / test"}],
                    },
                },
            ],
        )
    )
    router.get(f"{API}/languages").mock(
        return_value=httpx.Response(200, json={"Python": 900, "C": 100})
    )
    router.get(f"{API}/community/profile").mock(
        return_value=httpx.Response(200, json={"files": {}})
    )
    router.get(f"{API}/commits").mock(
        return_value=httpx.Response(
            200,
            json=[
                {
                    "author": {"login": "maintainer", "type": "User"},
                    "commit": {
                        "message": "feat(core): add thing\n\nSigned-off-by: M <m@x>",
                        "author": {"date": _iso(2)},
                    },
                }
            ]
            * 6,
        )
    )
    router.get(f"{API}/pulls").mock(
        return_value=httpx.Response(
            200,
            json=[
                {
                    "number": 7,
                    "html_url": "https://github.com/acme/lib/pull/7",
                    "title": "Fix docs link",
                    "merged_at": _iso(3),
                    "author_association": "CONTRIBUTOR",
                    "user": {"login": "newbie", "type": "User"},
                    "head": {"sha": "deadbeef"},
                }
            ],
        )
    )
    router.get(f"{API}/assignees").mock(return_value=httpx.Response(200, json=[]))
    router.get(f"{API}/pulls/7/files").mock(
        return_value=httpx.Response(
            200, json=[{"filename": "src/lib/core.py"}, {"filename": "tests/test_core.py"}]
        )
    )
    router.get(f"{API}/commits/deadbeef/check-runs").mock(
        return_value=httpx.Response(
            200, json={"check_runs": [{"name": "DCO"}, {"name": "ci / test"}]}
        )
    )
    router.get(f"{API}/commits/deadbeef/status").mock(
        return_value=httpx.Response(200, json={"statuses": [{"context": "EasyCLA"}]})
    )
    raw = {
        "CONTRIBUTING.md": "Join us on Zulip. We do not assign issues; open a PR. Sign your commits with git commit -s.",
        "AGENTS.md": (
            "# Instructions for AI agents\n\nThis project does not accept fully AI-generated "
            "pull requests. Run the tests before you push.\n"
        ),
        "pyproject.toml": '[project]\nname = "lib"\n[project.scripts]\nlib = "lib.core:app"\n',
        ".github/CODEOWNERS": "src/lib/ @maintainer @other\n",
        ".github/workflows/ci.yml": "jobs:\n  t:\n    steps:\n      - run: pip install -e .\n      - run: pytest -q\n",
        ".github/workflows/check-contribution.yaml": (
            "on: pull_request_target\njobs:\n  check:\n    steps:\n      - uses: org/check@v1\n"
            "        with:\n          check_for: issue_assignee, issue_reference\n"
            "          close_on: issue_assignee, issue_reference\n"
        ),
    }
    for path, text in raw.items():
        router.get(f"{API}/contents/{path}").mock(return_value=httpx.Response(200, text=text))


@respx.mock
def test_orient_repo_builds_facts_and_paths() -> None:
    _mock_repo(respx)
    data = GSoCToolkit().orient_repo("https://github.com/acme/lib")
    assert data["as_of_commit"] == "abc123def456"
    assert data["description"] == "[Beta]: A library"
    assert data["languages"][0] == {"name": "Python", "share": 90}
    assert {row["path"] for row in data["code_map"]} >= {"src", "tests", ".github"}
    assert data["test_commands"][0]["command"] == "pytest -q"
    assert any(p["path"] == "src/lib/core.py" for p in data["entry_points"])
    assert data["maintainers"]["active_committers_90d"][0]["login"] == "maintainer"
    assert data["maintainers"]["codeowners"][0]["owners"] == "@maintainer @other"
    rules = data["conventions"]
    assert rules["dco"]["required"] and rules["cla"]["required"]
    assert rules["conventional_commits"]["expected"]
    gates = [g["gate"] for g in rules["gates"]]
    assert (
        "Needs 2 approving reviews including a code owner; pushing new commits dismisses earlier approvals"
        in gates
    )
    assert "Required checks must pass: ci / test" in gates
    assert "Your branch must be up to date with main before it can merge" in gates
    assert any(
        g["gate"].startswith("Pull requests must reference an issue that is assigned to the author")
        and g["source"] == ".github/workflows/check-contribution.yaml"
        for g in rules["gates"]
    )
    assert not any("delet" in g or "force" in g for g in gates)
    assert data["test_commands"][0]["source"] == ".github/workflows/ci.yml"
    assert any(q["kind"] == "assignment" for q in data["policies"])
    assert data["docs"]["agent_instructions"] == ["AGENTS.md"]
    assert any(
        q["kind"] == "ai" and q["source"] == "AGENTS.md" and "AI-generated" in q["text"]
        for q in data["policies"]
    )
    assert [s["path"] for s in data["reading_plan"][:3]] == [
        "README.md",
        "CONTRIBUTING.md",
        "AGENTS.md",
    ]
    assert data["channels"] == ["Zulip"]
    assert data["example_pr"]["number"] == 7 and data["example_pr"]["touches_tests"]
    assert data["reading_plan"][0]["path"] == "README.md"
    assert data["reading_plan"][-1]["path"].endswith("/pull/7")


@respx.mock
def test_cli_orient_renders_sections() -> None:
    _mock_repo(respx)
    result = runner.invoke(app, ["orient", "acme/lib"])
    assert result.exit_code == 0, result.output
    for needle in (
        "Code map",
        "Entry points",
        "pytest -q",
        "Who writes the code",
        "Before you open a PR",
        "AGENTS.md",
        "Read in this order",
    ):
        assert needle in result.stdout


@respx.mock
def test_cli_orient_writes_a_codetour_file(tmp_path: Path) -> None:
    _mock_repo(respx)
    target = tmp_path / "gsoc.tour"
    result = runner.invoke(app, ["orient", "acme/lib", "--codetour", str(target)])
    assert result.exit_code == 0, result.output
    tour = json.loads(target.read_text())
    assert tour["ref"] == "abc123def456"
    assert any(s.get("file") == "README.md" for s in tour["steps"])
    assert "Wrote the CodeTour file" in result.stdout


@respx.mock
def test_cli_orient_checks_the_codetour_path_first(tmp_path: Path) -> None:
    # `--codetour <a folder>` failed with IsADirectoryError after about 20 API calls, and an
    # existing file was replaced without a word.
    existing = tmp_path / "old.tour"
    existing.write_text("mine")
    for target in (tmp_path, existing):
        result = runner.invoke(app, ["orient", "acme/lib", "--codetour", str(target)])
        assert result.exit_code == 1, result.output
        assert "already exists" in " ".join(result.output.split())
    assert not respx.calls
    assert existing.read_text() == "mine"
    _mock_repo(respx)
    result = runner.invoke(app, ["orient", "acme/lib", "--codetour", str(existing / "x.tour")])
    assert result.exit_code == 1, result.output
    assert "Cannot write" in result.output


def test_example_pr_skips_authors_who_can_be_assigned_issues(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    # ArduPilot (2026-10-21): orient called a PR by @khancyr "a recently merged small PR
    # from an outside contributor"; GitHub marks every merged author CONTRIBUTOR.
    toolkit = GSoCToolkit()
    monkeypatch.setattr(toolkit.github, "list_assignees", lambda o, r: frozenset({"khancyr"}))
    monkeypatch.setattr(
        toolkit.github, "list_pull_files", lambda o, r, n: [{"filename": "src/a.py"}]
    )

    def pull(number: int, login: str) -> dict[str, object]:
        return {
            "number": number,
            "html_url": f"https://github.com/a/b/pull/{number}",
            "title": "t",
            "user": {"login": login},
            "author_association": "CONTRIBUTOR",
        }

    example = toolkit._example_outsider_pr("a", "b", [pull(1, "khancyr"), pull(2, "newcomer")])
    assert example is not None and example["author"] == "newcomer"


@respx.mock
def test_branch_names_with_a_slash_or_an_accent_are_encoded_once() -> None:
    from git_into_gsoc.github.client import GitHubClient

    tree = respx.get(f"{API}/git/trees/release%2F1.x").mock(
        return_value=httpx.Response(200, json={"tree": [_tree_entry("README.md")]})
    )
    rules = respx.get(f"{API}/rules/branches/d%C3%A9veloppement").mock(
        return_value=httpx.Response(200, json=[{"type": "pull_request"}])
    )
    github = GitHubClient()
    assert github.git_tree("acme", "lib", "release/1.x")["tree"]
    assert github.branch_rules("acme", "lib", "développement") == [{"type": "pull_request"}]
    assert tree.calls.last.request.url.raw_path.endswith(b"/trees/release%2F1.x?recursive=1")
    assert rules.calls.last.request.url.raw_path.endswith(b"/branches/d%C3%A9veloppement")


def test_ci_tox_and_sign_off_are_explained_in_plain_words(monkeypatch: Any) -> None:
    from git_into_gsoc import cli

    data = {
        "repo": "acme/lib",
        "description": "",
        "languages": [],
        "license": None,
        "pushed_days_ago": 1,
        "as_of_commit": "abc",
        "default_branch": "main",
        "code_map": [],
        "entry_points": [],
        "test_commands": [{"command": "tox -e tests", "source": ".github/workflows/tests.yml"}],
        "ci_environment": {},
        "setup_hints": [],
        "docs": {
            "readme": "README.rst",
            "contributing": "docs/C.rst",
            "architecture": ["docs/C.rst"],
        },
        "maintainers": {"commits_90d": 0, "active_committers_90d": [], "codeowners": []},
        "conventions": {
            "dco": {"required": True, "evidence": ["a DCO status check runs on pull requests"]},
            "cla": {"required": False, "evidence": []},
            "conventional_commits": {"expected": False, "evidence": []},
            "pre_commit": False,
            "pr_checklist_items": 0,
            "ai_disclosure_in_pr_template": False,
        },
        "policies": [],
        "reading_plan": [],
        "next_steps": [],
        "channels": [],
        "codetour": None,
        "issues": [],
        "note": "",
    }

    class Fake:
        def orient_repo(self, *a: Any, **k: Any) -> dict[str, Any]:
            return data

    monkeypatch.setattr(cli, "_toolkit", lambda: Fake())
    result = CliRunner().invoke(app, ["orient", "acme/lib"], env={"COLUMNS": "200"})
    assert result.exit_code == 0, result.output
    assert "CI is the set of checks GitHub runs on every pull request" in result.output
    assert "tox runs the tests in fresh, separate Python environments" in result.output
    assert "adds a 'Signed-off-by' line" in result.output
    read_first = result.output.split("Read first", 1)[1].split("\n\n", 1)[0]
    assert read_first.count("docs/C.rst") == 1


@respx.mock
def test_orient_stops_at_the_request_limit_instead_of_printing_an_empty_sheet() -> None:
    """With the repository in the cache and the hourly limit used up, `orient` printed
    "Languages: unknown", no rows, and a footer saying every row names a real file, and
    exited 0 (audit, 2026-12-09)."""
    import pytest

    from conftest import rate_limited
    from git_into_gsoc.errors import RateLimitError

    _mock_repo(respx)  # the reads an earlier `repo` run left in the cache still answer
    for read in ("git/trees/main", "languages", "commits", "rules/branches/main"):
        respx.get(f"{API}/{read}").mock(return_value=rate_limited())
    respx.get(url__startswith=f"{API}/contents/").mock(return_value=rate_limited())
    with pytest.raises(RateLimitError):
        GSoCToolkit().orient_repo("acme/lib")
    result = runner.invoke(app, ["orient", "acme/lib"])
    assert result.exit_code == 1
    assert "rate limit" in result.output.lower()
    assert "Code map" not in result.output


@respx.mock
def test_orient_still_prints_a_sheet_for_a_repository_with_no_files() -> None:
    # An empty repository answers 409 for its tree: that is "nothing there", not a
    # refusal, so the sheet is still printed.
    _mock_repo(respx)
    respx.get(f"{API}/git/trees/main").mock(
        return_value=httpx.Response(409, json={"message": "Git Repository is empty."})
    )
    data = GSoCToolkit().orient_repo("acme/lib")
    assert data["code_map"] == [] and data["as_of_commit"] is None
    assert data["languages"][0]["name"] == "Python"


@respx.mock
def test_orient_stops_when_github_refuses_the_token() -> None:
    import pytest

    from git_into_gsoc.errors import HttpError

    _mock_repo(respx)
    respx.get(f"{API}/git/trees/main").mock(
        return_value=httpx.Response(401, json={"message": "Bad credentials"})
    )
    with pytest.raises(HttpError) as refused:
        GSoCToolkit().orient_repo("acme/lib")
    assert refused.value.status_code == 401


_READS = ("git/trees/main", "languages", "commits", "rules/branches/main")
_NO_ANSWER = {
    "a server error": {"return_value": httpx.Response(502)},
    "a blocked repository": {
        "return_value": httpx.Response(403, json={"message": "Repository access blocked"})
    },
    "a dropped connection": {"side_effect": httpx.ConnectError("connection reset")},
}


@pytest.mark.parametrize("failure", list(_NO_ANSWER))
@respx.mock
def test_orient_stops_when_its_reads_get_no_answer(failure: str) -> None:
    """Only the request limit and a refused token stopped `orient` at first. With the
    repository in the cache, a 502 from each read, a blocked repository (403), or a
    dropped connection still printed "Languages: unknown" over an empty code map and
    exited 0 (review, 2026-12-10)."""
    from git_into_gsoc.errors import HttpError

    _mock_repo(respx)
    for read in _READS:
        respx.get(f"{API}/{read}").mock(**_NO_ANSWER[failure])
    with pytest.raises(HttpError):
        GSoCToolkit().orient_repo("acme/lib")
    result = runner.invoke(app, ["orient", "acme/lib"])
    assert result.exit_code == 1 and "Code map" not in result.output, result.output


@pytest.mark.parametrize("read", ["languages", "community/profile", "commits/deadbeef/check-runs"])
@respx.mock
def test_one_read_without_an_answer_stops_orient(read: str) -> None:
    # The docs say no sheet is printed with rows missing: that holds for the reads made
    # after the files are read too (the community profile, the checks on a merged PR).
    from git_into_gsoc.errors import HttpError

    _mock_repo(respx)
    respx.get(f"{API}/{read}").mock(return_value=httpx.Response(502))
    with pytest.raises(HttpError) as stopped:
        GSoCToolkit().orient_repo("acme/lib")
    assert stopped.value.status_code == 502


@respx.mock
def test_the_request_limit_is_the_error_shown_when_reads_fail_differently() -> None:
    from conftest import rate_limited
    from git_into_gsoc.errors import RateLimitError

    _mock_repo(respx)
    respx.get(f"{API}/git/trees/main").mock(return_value=httpx.Response(502))
    respx.get(f"{API}/languages").mock(return_value=rate_limited())
    with pytest.raises(RateLimitError):
        GSoCToolkit().orient_repo("acme/lib")


@respx.mock
def test_orient_prints_the_sheet_when_the_answer_is_not_there() -> None:
    # 404 and 409 are answers: no such file or list, and a repository with no commits.
    # So is 403 on branch rules: a token that may not read rulesets.
    _mock_repo(respx)
    respx.get(f"{API}/git/trees/main").mock(return_value=httpx.Response(409, json={}))
    respx.get(f"{API}/commits").mock(return_value=httpx.Response(409, json={}))
    respx.get(f"{API}/languages").mock(return_value=httpx.Response(404, json={}))
    respx.get(f"{API}/community/profile").mock(return_value=httpx.Response(404, json={}))
    respx.get(f"{API}/commits/deadbeef/check-runs").mock(return_value=httpx.Response(404))
    respx.get(f"{API}/rules/branches/main").mock(
        return_value=httpx.Response(
            403, json={"message": "Resource not accessible by personal access token"}
        )
    )
    data = GSoCToolkit().orient_repo("acme/lib")
    assert data["code_map"] == [] and data["languages"] == []
    assert data["maintainers"]["commits_90d"] == 0


@pytest.mark.parametrize("status", [502, 451])
@respx.mock
def test_orient_says_what_to_try_when_github_does_not_answer(status: int) -> None:
    # A 502 stopped `orient` with only "HTTP 502 from api.github.com" (review, 2026-12-10).
    _mock_repo(respx)
    respx.get(f"{API}/languages").mock(return_value=httpx.Response(status))
    result = runner.invoke(app, ["orient", "acme/lib"])
    said = " ".join(result.output.split())
    assert result.exit_code == 1
    assert f"GitHub did not answer one of the reads orient needs (HTTP {status})" in said
    assert "Try again in a minute; `git-into-gsoc repo acme/lib` shows what could be read" in said


def _mock_other_repo(router: respx.MockRouter, answer: httpx.Response) -> None:
    other = "https://api.github.com/repos/acme/other"
    router.get(other).mock(
        return_value=httpx.Response(200, json={"full_name": "acme/other", "default_branch": "main"})
    )
    router.get(url__startswith=f"{other}/").mock(return_value=answer)


def _in_thread(results: dict[str, Any], key: str, call: Any) -> Any:
    import threading

    def run() -> None:
        try:
            results[key] = call()
        except Exception as exc:  # the outcome under test
            results[key] = exc

    thread = threading.Thread(target=run)
    thread.start()
    return thread


@respx.mock
def test_each_orient_keeps_its_own_record_of_reads_without_an_answer() -> None:
    """The MCP server shares one toolkit and runs tools in threads at once. A second
    `orient` cleared the record of the first, so the first printed a sheet with rows
    missing (review, 2026-12-10)."""
    import threading

    from git_into_gsoc.errors import HttpError

    toolkit = GSoCToolkit()
    _mock_repo(respx)
    _mock_other_repo(respx, httpx.Response(200, json=[]))
    respx.get(f"{API}/languages").mock(return_value=httpx.Response(502))
    waiting, go_on = threading.Event(), threading.Event()

    def checks(request: httpx.Request) -> httpx.Response:
        waiting.set()
        go_on.wait(10)
        return httpx.Response(200, json={"check_runs": []})

    # The failing `orient` waits on its last read while the healthy one runs whole.
    respx.get(f"{API}/commits/deadbeef/check-runs").mock(side_effect=checks)
    results: dict[str, Any] = {}
    failing = _in_thread(results, "lib", lambda: toolkit.orient_repo("acme/lib"))
    assert waiting.wait(10)
    _in_thread(results, "other", lambda: toolkit.orient_repo("acme/other")).join(10)
    go_on.set()
    failing.join(10)
    assert isinstance(results["lib"], HttpError) and results["lib"].status_code == 502
    assert results["other"]["code_map"] == []


@respx.mock
def test_a_read_that_fails_for_another_tool_does_not_stop_orient() -> None:
    import threading

    toolkit = GSoCToolkit()
    _mock_repo(respx)
    _mock_other_repo(respx, httpx.Response(502))
    waiting, go_on = threading.Event(), threading.Event()

    def checks(request: httpx.Request) -> httpx.Response:
        waiting.set()
        go_on.wait(10)
        return httpx.Response(200, json={"check_runs": []})

    respx.get(f"{API}/commits/deadbeef/check-runs").mock(side_effect=checks)
    results: dict[str, Any] = {}
    orient = _in_thread(results, "lib", lambda: toolkit.orient_repo("acme/lib"))
    assert waiting.wait(10)
    # A best-effort read for another tool (`pr_check`, `draft`) fails meanwhile.
    assert toolkit.github.languages("acme", "other") == {}
    go_on.set()
    orient.join(10)
    assert results["lib"]["repo"] == "acme/lib"
