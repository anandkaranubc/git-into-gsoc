"""`issues` searches the organizations that fit the person's interests, not just a language."""

from __future__ import annotations

from typing import Any

from git_into_gsoc.models import IssueCandidate, OrgSummary
from git_into_gsoc.progress.store import ProgressStore
from git_into_gsoc.service import GSoCToolkit

ORGS = [
    OrgSummary(name="Apache", github_orgs=["apache"], match_reasons=["Uses C++"], interest_fit=0.0),
    OrgSummary(
        name="ArduPilot",
        github_orgs=["ArduPilot"],
        match_reasons=["Topic: Robotics"],
        interest_fit=1.0,
    ),
    OrgSummary(
        name="Open Robotics",
        github_orgs=["osrf"],
        match_reasons=["Topic: Robotics"],
        interest_fit=1.0,
    ),
    OrgSummary(
        name="JdeRobot",
        github_orgs=["JdeRobot"],
        match_reasons=["Related topic: Robotics"],
        interest_fit=0.6,
    ),
]


def test_scope_is_checked_before_any_search(monkeypatch: Any) -> None:
    """MCP passes raw text: "GSoC" used to miss the exact match and search all of GitHub."""
    import pytest

    from git_into_gsoc.errors import InputError

    toolkit, searched = _toolkit(monkeypatch, [[]])
    with pytest.raises(InputError, match="scope must be"):
        toolkit.find_issues(language="python", scope="gsoc_orgs")
    assert searched == []
    toolkit.find_issues(language="python", scope=" GSoC ")
    assert searched


def _issue(repo: str, number: int) -> IssueCandidate:
    url = f"https://github.com/{repo}/issues/{number}"
    return IssueCandidate(repo=repo, number=number, title="x", url=url)


def _toolkit(monkeypatch: Any, found: list[list[IssueCandidate]]) -> tuple[GSoCToolkit, list[Any]]:
    toolkit = GSoCToolkit()
    searched: list[Any] = []
    monkeypatch.setattr(toolkit.gsoc, "search_organizations", lambda **k: (None, list(ORGS)))
    catalog = type("Catalog", (), {"year": 2026})()
    monkeypatch.setattr(toolkit.gsoc, "catalog", lambda year=None: (catalog, ORGS))

    def search(**kwargs: Any) -> list[IssueCandidate]:
        searched.append(kwargs["orgs"])
        return found.pop(0)

    monkeypatch.setattr(toolkit.github, "find_beginner_issues", search)
    return toolkit, searched


def test_profile_interests_pick_the_orgs_that_are_searched(monkeypatch: Any) -> None:
    # A simulated C++ + robotics beginner got only Apache and LLVM issues.
    ProgressStore().set_profile(technologies=["c++"], interests=["robotics"])
    hits = [_issue("ArduPilot/ardupilot", n) for n in (1, 2, 3)]
    toolkit, searched = _toolkit(monkeypatch, [hits])
    data = toolkit.find_issues(max_results=3)
    assert searched == [["ArduPilot", "osrf", "JdeRobot"]]
    assert "match your interests (robotics)" in data["note"]


def test_too_few_interest_matches_are_kept_first_and_filled_from_the_language(
    monkeypatch: Any,
) -> None:
    ProgressStore().set_profile(technologies=["c++"], interests=["robotics"])
    toolkit, searched = _toolkit(monkeypatch, [[_issue("osrf/rocker", 1)], [_issue("apache/x", 2)]])
    data = toolkit.find_issues(max_results=3)
    assert searched[1][0] == "apache"
    assert [i["repo"] for i in data["issues"]] == ["osrf/rocker", "apache/x"]  # interests first
    assert "Only 1 issue(s) came from those" in data["note"]


def test_a_repository_search_says_what_it_leaves_out(monkeypatch: Any) -> None:
    # A simulated run saw `repo` count 38 beginner issues and `issues --repo` show 2.
    toolkit = GSoCToolkit()
    monkeypatch.setattr(toolkit, "gsoc_github_orgs", lambda **k: ({}, [], ""))
    monkeypatch.setattr(toolkit.github, "list_labels", lambda o, r: [])
    monkeypatch.setattr(toolkit.github, "find_beginner_issues", lambda **k: [])
    monkeypatch.setattr(toolkit.github, "get_repo", lambda o, r: {"has_issues": True})
    monkeypatch.setattr(toolkit.github, "list_owner_repos", lambda owner, **k: [])
    data = toolkit.find_issues(repo="ArduPilot/ardupilot", max_results=3)
    assert "Left out: issues with an assignee or a linked pull request" in data["note"]


def test_org_accepts_a_gsoc_name_and_its_ideas_page_projects(monkeypatch: Any) -> None:
    # A simulated robotics beginner: Open Robotics lists only openrobotics and osrf as
    # GitHub owners, so ros2 and open-rmf work named on its ideas page was never searched.
    from git_into_gsoc.models import RepoLead

    toolkit = GSoCToolkit()
    robotics = OrgSummary(
        name="Open Robotics",
        github_orgs=["openrobotics", "osrf"],
        ideas_url="https://github.com/osrf/osrf_wiki/wiki/GSoC-2026",
    )
    monkeypatch.setattr(toolkit.gsoc, "get_organization", lambda name, **k: robotics)
    monkeypatch.setattr(toolkit, "gsoc_github_orgs", lambda **k: ({}, [], ""))
    monkeypatch.setattr("git_into_gsoc.service.fetch_ideas_text", lambda *a: "ideas")
    leads = [
        RepoLead(full_name=f, url=f"https://github.com/{f}", score=1.0)
        for f in ("ros2/rclcpp", "open-rmf/crossflow", "ros2/rclpy")
    ]
    monkeypatch.setattr(toolkit, "_repos_named_on_page", lambda *a, **k: leads)
    seen: dict[str, Any] = {}

    def search(**kwargs: Any) -> list[IssueCandidate]:
        seen.update(kwargs)
        return []

    monkeypatch.setattr(toolkit.github, "find_beginner_issues", search)
    data = toolkit.find_issues(org="Open Robotics", max_results=5)
    assert seen["org"] is None
    assert seen["orgs"] == ["openrobotics", "osrf", "ros2", "open-rmf"]
    assert "Open Robotics" in data["note"] and "ros2" in data["note"]
    assert seen["org_names"]["osrf"] == "Open Robotics"
    assert seen["org_names"]["ros2"] == "named on the Open Robotics ideas page"


def test_the_organizations_own_issues_come_before_linked_projects(monkeypatch: Any) -> None:
    from git_into_gsoc.models import Availability

    toolkit = GSoCToolkit()
    monkeypatch.setattr(toolkit, "gsoc_github_orgs", lambda **k: ({}, [], ""))
    monkeypatch.setattr(
        toolkit, "_gsoc_owners", lambda *a, **k: (["zulip"], ["readthedocs"], "Searching Zulip.")
    )
    free = {"availability": Availability.AVAILABLE}
    linked = _issue("readthedocs/sphinx-autoapi", 312).model_copy(
        update={**free, "beginner_score": 70}
    )
    own = _issue("zulip/zulip-flutter", 1727).model_copy(update={**free, "beginner_score": 60})
    taken = _issue("zulip/zulip", 9).model_copy(
        update={"beginner_score": 90, "availability": Availability.LIKELY_TAKEN}
    )
    monkeypatch.setattr(toolkit.github, "find_beginner_issues", lambda **k: [taken, linked, own])
    data = toolkit.find_issues(org="Zulip", max_results=5)
    assert [i["repo"] for i in data["issues"]] == [
        "zulip/zulip-flutter",
        "readthedocs/sphinx-autoapi",
        "zulip/zulip",
    ]


def test_a_pull_request_linked_on_an_ideas_page_is_not_a_project(monkeypatch: Any) -> None:
    # Zulip's ideas page links a flutter/flutter pull request as an example; flutter
    # issues were then listed under "Zulip".
    toolkit = GSoCToolkit()
    looked_up: list[str] = []

    def get_repo(owner: str, name: str) -> dict[str, Any]:
        looked_up.append(f"{owner}/{name}")
        return {"full_name": f"{owner}/{name}", "owner": {"type": "Organization"}}

    monkeypatch.setattr(toolkit.github, "get_repo", get_repo)
    monkeypatch.setattr(toolkit.github, "list_owner_repos", lambda owner, **k: [])
    page = (
        "Like https://github.com/flutter/flutter/pull/129802 did, see "
        "https://github.com/flutter/devtools/commit/abc123 and the theme at "
        "https://github.com/readthedocs/sphinx_rtd_theme or "
        "https://github.com/colcon/colcon-mixin/issues/39."
    )
    leads = toolkit._repos_named_on_page(page, ["zulip"], language=None)
    assert looked_up == ["readthedocs/sphinx_rtd_theme", "colcon/colcon-mixin"]
    assert [lead.full_name for lead in leads] == looked_up


def test_org_still_takes_a_plain_github_login(monkeypatch: Any) -> None:
    toolkit = GSoCToolkit()
    monkeypatch.setattr(toolkit.gsoc, "get_organization", lambda name, **k: None)
    monkeypatch.setattr(toolkit, "gsoc_github_orgs", lambda **k: ({}, [], ""))
    seen: dict[str, Any] = {}
    monkeypatch.setattr(toolkit.github, "find_beginner_issues", lambda **k: seen.update(k) or [])
    toolkit.find_issues(org="ros2", max_results=5)
    assert seen["org"] == "ros2" and seen["orgs"] is None


def test_an_empty_search_says_what_to_try_next(monkeypatch: Any) -> None:
    # A simulated HTML and CSS beginner saw an empty table and the line
    # "Only 0 issue(s) came from those; the rest are from other organizations".
    ProgressStore().set_profile(technologies=["html"], interests=["robotics"])
    toolkit, _ = _toolkit(monkeypatch, [[], []])
    data = toolkit.find_issues(max_results=3)
    assert "Only 0" not in data["note"]
    assert "had none free either" in data["note"]
    assert "Also searching css, vue, javascript, typescript" in data["note"]
    assert any("git-into-gsoc orgs --tech html" in step for step in data["next_steps"])
    assert any("--scope all" in step for step in data["next_steps"])


def test_a_search_with_results_has_no_next_steps(monkeypatch: Any) -> None:
    ProgressStore().set_profile(technologies=["c++"], interests=["robotics"])
    hits = [_issue("ArduPilot/ardupilot", n) for n in (1, 2, 3)]
    toolkit, _ = _toolkit(monkeypatch, [hits])
    assert toolkit.find_issues(max_results=3)["next_steps"] == []


def test_an_empty_org_search_points_at_that_orgs_repositories(monkeypatch: Any) -> None:
    toolkit = GSoCToolkit()
    monkeypatch.setattr(toolkit, "gsoc_github_orgs", lambda **k: ({}, [], ""))
    monkeypatch.setattr(
        toolkit, "_gsoc_owners", lambda *a, **k: (["zulip"], [], "Searching Zulip.")
    )
    monkeypatch.setattr(toolkit.github, "find_beginner_issues", lambda **k: [])
    steps = toolkit.find_issues(org="Zulip", max_results=5)["next_steps"]
    assert any('git-into-gsoc repos "Zulip"' in step for step in steps)
    assert not any("Pick an organization first" in step for step in steps)
    assert not any("--scope all" in step for step in steps)


def test_a_repository_search_uses_every_beginner_label_it_has(monkeypatch: Any) -> None:
    # learning-unlimited/ESP-Website labels beginner work 'Easy' and 'Starter';
    # only 'Easy' was searched, which found two issues, both held for discussion.
    from git_into_gsoc.github.repos import beginner_labels

    labels = [{"name": n} for n in ("bug", "Easy", "Starter", "Idea for Discussion")]
    assert beginner_labels(labels) == ["Easy", "Starter"]
    toolkit = GSoCToolkit()
    monkeypatch.setattr(toolkit, "gsoc_github_orgs", lambda **k: ({}, [], ""))
    monkeypatch.setattr(toolkit.github, "list_labels", lambda o, r: labels)
    seen: dict[str, Any] = {}
    monkeypatch.setattr(toolkit.github, "find_beginner_issues", lambda **k: seen.update(k) or [])
    monkeypatch.setattr(toolkit.github, "get_repo", lambda o, r: {"has_issues": True})
    monkeypatch.setattr(toolkit.github, "list_owner_repos", lambda owner, **k: [])
    data = toolkit.find_issues(repo="learning-unlimited/ESP-Website", max_results=5)
    assert seen["labels"][:2] == ["Easy", "Starter"]
    assert "'Easy', 'Starter'" in data["note"]


def test_an_org_search_includes_common_beginner_label_names(monkeypatch: Any) -> None:
    toolkit = GSoCToolkit()
    monkeypatch.setattr(toolkit, "gsoc_github_orgs", lambda **k: ({}, [], ""))
    monkeypatch.setattr(
        toolkit,
        "_gsoc_owners",
        lambda *a, **k: (["learning-unlimited"], [], "Searching Learning Unlimited."),
    )
    seen: dict[str, Any] = {}
    monkeypatch.setattr(toolkit.github, "find_beginner_issues", lambda **k: seen.update(k) or [])
    toolkit.find_issues(org="Learning Unlimited", max_results=5)
    assert "starter" in seen["labels"] and seen["labels"][-1] == "help wanted"


def test_a_language_no_gsoc_organization_lists_is_not_searched_on_all_of_github(
    monkeypatch: Any,
) -> None:
    """`issues --language klingon` said "Searching all of GitHub" and listed personal
    repositories at score 100, though the default scope is GSoC organizations (audit,
    2026-12-09)."""
    toolkit, searched = _toolkit(monkeypatch, [[_issue("someone/klingon", 1)]])
    monkeypatch.setattr(toolkit.gsoc, "search_organizations", lambda **k: (None, []))
    data = toolkit.find_issues(language="klingon")
    assert searched == []
    assert (data["scope"], data["count"], data["issues"]) == ("gsoc", 0, [])
    assert data["note"].startswith("No GSoC organization lists klingon, so nothing was searched.")
    assert "--scope all" in data["note"]
    assert "issues --language klingon --scope all" in data["next_steps"][-1]
    # Asked for on purpose, all of GitHub is still searched.
    wide = toolkit.find_issues(language="klingon", scope="all")
    assert searched and wide["count"] == 1 and wide["scope"] == "custom"


def test_cli_issues_says_no_gsoc_organization_lists_the_language(monkeypatch: Any) -> None:
    from typer.testing import CliRunner

    from git_into_gsoc import cli

    toolkit, searched = _toolkit(monkeypatch, [[]])
    monkeypatch.setattr(toolkit.gsoc, "search_organizations", lambda **k: (None, []))
    monkeypatch.setattr(cli, "_toolkit", lambda: toolkit)
    result = CliRunner().invoke(
        cli.app, ["issues", "--language", "klingon"], env={"COLUMNS": "200"}
    )
    assert result.exit_code == 0 and searched == []
    assert "No GSoC organization lists klingon" in result.output
    assert "Searching all of GitHub" not in result.output
