"""Checking a pull request against the repository's own rules."""

from __future__ import annotations

from typing import Any

import httpx
import pytest
import respx

from conftest import load_fixture
from git_into_gsoc.github.client import GitHubClient
from git_into_gsoc.github.prcheck import check_pull_request

TEMPLATE = "## Description\n\n## Checklist\n- [ ] Tests added\n- [ ] Docs updated\n"


def _rules(**extra: Any) -> dict[str, Any]:
    return {
        "dco": {"required": False, "evidence": []},
        "conventional_commits": {"expected": False},
        "changelog": {"expected": False, "evidence": []},
        "ai_disclosure_in_pr_template": False,
        "gates": [],
        **extra,
    }


def _pull(**extra: Any) -> dict[str, Any]:
    return {
        "number": 7,
        "title": "Fix empty input in the reader",
        "body": "Fixes #3. The reader crashed on empty files; it now returns an empty list.\n"
        "- [x] Tests added\n- [x] Docs updated",
        "state": "open",
        "base": {"ref": "main"},
        "additions": 40,
        "deletions": 5,
        "changed_files": 2,
        "mergeable_state": "clean",
        **extra,
    }


def _ids(report: dict[str, Any], status: str) -> set[str]:
    return {f["id"] for f in report["findings"] if f["status"] == status}


def _commit(message: str) -> dict[str, Any]:
    return {"commit": {"message": message}}


FILES = [{"filename": "src/reader.py"}, {"filename": "tests/test_reader.py"}]


def test_a_tidy_pull_request_passes() -> None:
    report = check_pull_request(
        _pull(),
        FILES,
        [_commit("Fix empty input")],
        [{"name": "tests", "status": "completed", "conclusion": "success"}],
        rules=_rules(),
        pr_template=TEMPLATE,
    )
    assert _ids(report, "fail") == set() and _ids(report, "warn") == set()
    assert {"issue_link", "tests", "checks"} <= _ids(report, "pass")
    assert report["verdict"].startswith("Ready for review")


def test_blockers_from_conflict_checks_sign_off_and_issue_gate() -> None:
    gates = [
        {
            "gate": "Pull requests must reference an issue that is assigned to the author",
            "source": ".github/workflows/check.yml",
        }
    ]
    report = check_pull_request(
        _pull(
            body="Small tidy-up of the reader so it handles more cases correctly.",
            mergeable_state="dirty",
        ),
        FILES,
        [_commit("Fix empty input"), _commit("Address review\n\nSigned-off-by: A <a@x>")],
        [{"name": "lint", "status": "completed", "conclusion": "failure"}],
        rules=_rules(dco={"required": True}, gates=gates),
        pr_template=TEMPLATE,
    )
    assert _ids(report, "fail") == {"conflict", "checks", "sign_off", "issue_link"}
    sign_off = next(f for f in report["findings"] if f["id"] == "sign_off")
    assert sign_off["title"] == "1 of 2 commit(s) lack a sign-off"
    assert "git rebase --signoff origin/main" in sign_off["detail"]
    assert report["verdict"] == "Fix 4 problem(s) before asking for review."


def test_warnings_for_template_tests_changelog_disclosure_size_and_style() -> None:
    report = check_pull_request(
        _pull(
            title="Reader improvements",
            body="Fixes #3. Improves the reader in several ways.\n- [ ] Tests added\n- [x] Docs updated",
            additions=900,
            deletions=10,
            changed_files=4,
            draft=True,
        ),
        [{"filename": "src/reader.py"}, {"filename": "src/writer.py"}],
        [_commit("reader improvements")],
        [],
        rules=_rules(
            conventional_commits={"expected": True},
            changelog={"expected": True, "evidence": ["changelog/ holds one entry per change"]},
            ai_disclosure_in_pr_template=True,
        ),
        pr_template=TEMPLATE,
        test_dirs=["tests"],
        news_dir="changelog",
    )
    assert _ids(report, "warn") == {
        "checklist",
        "commit_style",
        "tests",
        "changelog",
        "ai_disclosure",
        "size",
        "draft",
    }
    tests = next(f for f in report["findings"] if f["id"] == "tests")
    assert "tests here live in tests/" in tests["detail"]
    assert report["verdict"].startswith("No blockers")


def test_changelog_entry_in_the_fragment_folder_and_gates_listed() -> None:
    report = check_pull_request(
        _pull(),
        [*FILES, {"filename": "changelog/7.bugfix.rst"}],
        [],
        [],
        rules=_rules(
            changelog={"expected": True, "evidence": []},
            gates=[{"gate": "Needs 2 approving reviews", "source": "ruleset on main"}],
        ),
        pr_template=TEMPLATE,
        news_dir="changelog",
    )
    assert "changelog" in _ids(report, "pass")
    assert report["what_happens_next"] == ["Needs 2 approving reviews"]


# OWASP/threat-dragon's template offers two exclusive options (2026-10-21, PR #1913).
EITHER_OR = (
    "- [x] appropriate unit tests have been created and/or modified\n"
    "- [{a}] *either* no AI-generated content has been used in this pull request\n"
    "- [{b}] *or* any [use of AI](../blob/main/contributing.md#use-of-ai) in this pull "
    "request has been disclosed below:\n"
)


def _checklist(body: str) -> dict[str, Any] | None:
    report = check_pull_request(
        _pull(body="Fixes #3. The reader crashed on empty files; it now returns [].\n" + body),
        FILES,
        [_commit("Fix empty input")],
        [],
        rules=_rules(),
        pr_template=TEMPLATE,
    )
    return next((f for f in report["findings"] if f["id"] == "checklist"), None)


def test_one_ticked_option_of_an_either_or_pair_is_enough() -> None:
    assert _checklist(EITHER_OR.format(a=" ", b="x")) is None
    assert _checklist(EITHER_OR.format(a="x", b=" ")) is None
    neither = _checklist(EITHER_OR.format(a=" ", b=" "))
    assert neither is not None
    assert neither["title"] == "1 checklist item(s) unticked"
    assert "either no AI-generated content has been used in this pull request" in neither["detail"]
    assert "*" not in neither["detail"] and "](" not in neither["detail"]


def test_long_unticked_items_are_cut_at_a_word() -> None:
    item = (
        "you have considered any changes required for the functional tests, the desktop "
        "build, and the documentation site"
    )
    found = _checklist(f"- [ ] {item}\n")
    assert found is not None
    assert "functional tests, the desktop build, and\u2026. Tick them" in found["detail"]


def test_a_body_of_blank_lines_is_scanned_quickly() -> None:
    # The checklist patterns ran their leading whitespace across every blank line
    # below each line start: a 65,000-line empty body took 12 seconds per pattern.
    import time

    from git_into_gsoc.github.prcheck import unticked_items

    body = "a" + "\n" * 65_000 + "x\n  - [ ] I ran the tests\n- [x] I read the guide\n"
    start = time.perf_counter()
    assert unticked_items(body) == ["I ran the tests"]
    assert time.perf_counter() - start < 2.0


@pytest.mark.parametrize("body", ["a" * 65_536, "<!--" * 16_384])
def test_a_body_of_one_long_word_or_unclosed_comments_is_checked_quickly(body: str) -> None:
    # The issue reference pattern began an owner/repo name at every letter (6 seconds),
    # and the comment pattern read to the end from every "<!--" (3 seconds).
    import time

    start = time.perf_counter()
    report = check_pull_request(_pull(body=body), FILES, [], [], rules=_rules())
    assert time.perf_counter() - start < 2.0
    assert report["verdict"]


def test_a_page_about_testing_is_not_a_test_change() -> None:
    # zulip/zulip#40416 (2026-10-21) changes only docs/testing/manual-testing.md, and
    # pr-check said "Includes test changes".
    report = check_pull_request(
        _pull(body="Fixes #3. Update the manual testing page.\n- [ ] Tests added\n- [ ] Docs."),
        [{"filename": "docs/testing/manual-testing.md"}],
        [_commit("docs: update menu references")],
        [],
        rules=_rules(),
        pr_template=TEMPLATE,
    )
    findings = {f["id"]: f for f in report["findings"]}
    assert "tests" not in findings
    assert ".." not in findings["checklist"]["detail"]


def test_failing_commit_statuses_are_failing_checks() -> None:
    # A live check of 0.24.0: KubeVirt's Prow reports as commit statuses, and pr-check
    # said "Checks are passing" and "No blockers" with two Prow jobs failing.
    api = "https://api.github.com/repos/kubevirt/kubevirt/commits/abc123"
    with respx.mock:
        respx.get(f"{api}/check-runs").mock(
            return_value=httpx.Response(
                200,
                json={
                    "check_runs": [
                        {"name": "check-vep", "status": "completed", "conclusion": "success"}
                    ]
                },
            )
        )
        respx.get(f"{api}/status").mock(
            return_value=httpx.Response(200, json=load_fixture("commit_status_prow.json"))
        )
        checks = GitHubClient().check_runs("kubevirt", "kubevirt", "abc123")
    by_name = {c["name"]: c for c in checks}
    assert len(checks) == 7 and by_name["check-vep"]["conclusion"] == "success"
    assert by_name["pull-kubevirt-fuzz"]["conclusion"] == "failure"
    assert by_name["tide"]["status"] == "pending" and by_name["tide"]["conclusion"] is None
    assert by_name["pull-kubevirt-fuzz"]["url"].startswith("https://prow.ci.kubevirt.io/view/")

    report = check_pull_request(_pull(), [], [], checks, rules=_rules())
    failing = next(f for f in report["findings"] if f["id"] == "checks")
    assert failing["status"] == "fail"
    assert failing["title"] == (
        "Failing checks: pull-kubevirt-check-unassigned-tests, pull-kubevirt-fuzz"
    )
    assert (
        "Logs: pull-kubevirt-check-unassigned-tests: https://prow.ci.kubevirt.io/"
        in (failing["detail"])
    )


def test_commit_statuses_are_cleaned_and_do_not_repeat_check_runs() -> None:
    api = "https://api.github.com/repos/acme/lib/commits/abc123"
    statuses = [
        {"context": "ci / test", "state": "failure"},  # also a check run: the run wins
        {
            "context": "build<!-- hidden note -->\u200b",
            "state": "error",
            "target_url": "https://ci.example/1",
        },
        {"context": "", "state": "failure"},
    ]
    with respx.mock:
        respx.get(f"{api}/check-runs").mock(
            return_value=httpx.Response(
                200,
                json={
                    "check_runs": [
                        {"name": "ci / test", "status": "completed", "conclusion": "success"}
                    ]
                },
            )
        )
        respx.get(f"{api}/status").mock(
            return_value=httpx.Response(200, json={"statuses": statuses})
        )
        checks = GitHubClient().check_runs("acme", "lib", "abc123")
    assert [(c["name"], c["conclusion"]) for c in checks] == [
        ("ci / test", "success"),
        ("build", "failure"),
    ]


# The whole command, through the service and the CLI. Until the 2026-11-05 health audit
# only the pure checker above had tests, so a wrong key in the pull request JSON or a
# missing client call would have shipped green.

API = "https://api.github.com/repos/acme/lib"


def _mock_pull_request(router: respx.MockRouter) -> None:
    router.get(f"{API}/pulls/7").mock(
        return_value=httpx.Response(
            200,
            json={
                **_pull(),
                "html_url": "https://github.com/acme/lib/pull/7",
                "user": {"login": "newbie"},
                "head": {"sha": "deadbeef"},
            },
        )
    )
    router.get(f"{API}/pulls/7/files").mock(return_value=httpx.Response(200, json=FILES))
    router.get(f"{API}/pulls/7/commits").mock(
        return_value=httpx.Response(
            200, json=[_commit("Fix empty input\n\nSigned-off-by: N <n@x>")]
        )
    )
    router.get(f"{API}/commits/deadbeef/check-runs").mock(
        return_value=httpx.Response(
            200,
            json={
                "check_runs": [
                    {
                        "name": "tests",
                        "status": "completed",
                        "conclusion": "failure",
                        "id": 42,
                        "app": {"slug": "github-actions"},
                    }
                ]
            },
        )
    )
    router.get(f"{API}/commits/deadbeef/status").mock(
        return_value=httpx.Response(200, json={"statuses": []})
    )
    tree = [
        {"path": p, "type": "blob", "size": 10, "sha": "x"}
        for p in (
            "CONTRIBUTING.md",
            ".github/PULL_REQUEST_TEMPLATE.md",
            ".github/workflows/ci.yml",
            "src/reader.py",
            "tests/test_reader.py",
        )
    ]
    router.get(f"{API}/git/trees/main").mock(
        return_value=httpx.Response(200, json={"sha": "abc", "truncated": False, "tree": tree})
    )
    router.get(f"{API}/rules/branches/main").mock(
        return_value=httpx.Response(
            200,
            json=[
                {
                    "type": "pull_request",
                    "parameters": {"required_approving_review_count": 1},
                }
            ],
        )
    )
    signed = {"commit": {"message": "feat: x\n\nSigned-off-by: M <m@x>", "author": {"date": ""}}}
    router.get(f"{API}/commits").mock(return_value=httpx.Response(200, json=[signed] * 6))
    raw = {
        "CONTRIBUTING.md": "Sign your commits with git commit -s.",
        ".github/PULL_REQUEST_TEMPLATE.md": TEMPLATE,
        ".github/workflows/ci.yml": "on: pull_request\njobs:\n  t:\n    steps:\n      - run: pytest\n",
    }
    for path, text in raw.items():
        router.get(f"{API}/contents/{path}").mock(return_value=httpx.Response(200, text=text))


@respx.mock
def test_pr_check_reads_the_pull_request_its_checks_and_the_repository_rules() -> None:
    from git_into_gsoc.service import GSoCToolkit

    _mock_pull_request(respx.mock)
    data = GSoCToolkit().pr_check("https://github.com/acme/lib/pull/7")
    assert data["ref"] == "acme/lib#7" and data["author"] == "newbie"
    assert data["title"] == "Fix empty input in the reader"
    by_id = {f["id"]: f for f in data["findings"]}
    assert by_id["checks"]["status"] == "fail" and "tests" in by_id["checks"]["title"]
    # Failed job logs need a token; without one the finding says so instead of guessing.
    assert "logs were not read" in by_id["checks"]["detail"]
    assert by_id["sign_off"]["status"] == "pass"  # the repository's rule, read from history
    assert by_id["issue_link"]["status"] == "pass"
    assert any("1 approving review" in gate for gate in data["what_happens_next"])
    assert data["verdict"].startswith("Fix 1 problem")


@respx.mock
def test_cli_pr_check_renders_the_table_and_the_gates() -> None:
    from typer.testing import CliRunner

    from git_into_gsoc.cli import app

    _mock_pull_request(respx.mock)
    result = CliRunner().invoke(app, ["pr-check", "acme/lib", "7"])
    assert result.exit_code == 0, result.output
    assert "Pull request check: acme/lib#7" in result.output
    assert "Before it can merge" in result.output
    assert "Fix 1 problem" in result.output
    as_json = CliRunner().invoke(app, ["pr-check", "acme/lib#7", "--output", "json"])
    assert as_json.exit_code == 0 and '"verdict"' in as_json.output


@respx.mock
def test_pr_check_refuses_a_number_that_is_not_a_pull_request() -> None:
    from git_into_gsoc.errors import InputError
    from git_into_gsoc.service import GSoCToolkit

    respx.get(f"{API}/pulls/9").mock(return_value=httpx.Response(404, json={}))
    with pytest.raises(InputError, match="not a pull request"):
        GSoCToolkit().pr_check("acme/lib", 9)


@respx.mock
def test_pr_check_says_when_github_could_not_answer() -> None:
    # Offline, at the request limit, and on a 502, pr-check said "is not a pull request
    # GitHub can show" about a pull request that exists.
    from typer.testing import CliRunner

    from conftest import rate_limited
    from git_into_gsoc.cli import app
    from git_into_gsoc.errors import HttpError, InputError, RateLimitError
    from git_into_gsoc.service import GSoCToolkit

    respx.get(f"{API}/pulls/9").mock(return_value=rate_limited())
    with pytest.raises(RateLimitError):
        GSoCToolkit().pr_check("acme/lib", 9)
    for number, answer in ((10, httpx.ConnectError("offline")), (11, httpx.Response(502))):
        respx.get(f"{API}/pulls/{number}").mock(side_effect=[answer])
        with pytest.raises(HttpError) as caught:
            GSoCToolkit().pr_check("acme/lib", number)
        assert not isinstance(caught.value, InputError)
    result = CliRunner().invoke(app, ["pr-check", "acme/lib#9"])
    assert result.exit_code == 1
    assert "rate limit" in result.output and "not a pull request" not in result.output


@respx.mock
def test_a_pull_request_that_cannot_be_read_does_not_stop_the_other_checks() -> None:
    # A proposal's links and an issue's linked pull requests are extra evidence: a 502
    # on one of them leaves it unverified, and the rest of the answer stands.
    from git_into_gsoc.service import GSoCToolkit

    respx.get(f"{API}/pulls/9").mock(return_value=httpx.Response(502))
    toolkit = GSoCToolkit()
    report = toolkit.check_proposal("My PR: https://github.com/acme/lib/pull/9", github="me")
    assert report["links"][0]["verified"] is False
    assert toolkit.github._pull_lookup()("acme/lib", 9) is None


def test_one_ticked_option_under_a_question_settles_the_group() -> None:
    """A body "What is this PR: [ ] Bug fix / [x] Addition of a new feature / [ ] Other"
    gave "2 checklist item(s) unticked: Bug fix; Other" (audit, 2026-12-09)."""
    from git_into_gsoc.github.prcheck import unticked_items

    options = "- [ ] Bug fix\n- [x] Addition of a new feature\n- [ ] Other\n"
    assert unticked_items("What is this PR:\n" + options) == []
    assert (
        unticked_items(
            "## Type of change\n\nPlease delete options that are not relevant.\n\n" + options
        )
        == []
    )
    # No option ticked: nothing is settled, so each box is reported, as before.
    assert unticked_items("What is this PR:\n- [ ] Bug fix\n- [ ] Other\n") == ["Bug fix", "Other"]


def test_a_real_checklist_with_unticked_items_is_still_reported() -> None:
    from git_into_gsoc.github.prcheck import unticked_items

    done = "- [x] I have read the contributing guide\n- [ ] I have added tests\n- [ ] I have updated the docs\n"
    for lead in ("## Checklist\n", "Before you submit:\n", ""):
        assert unticked_items(lead + done) == ["I have added tests", "I have updated the docs"]
    # A checklist after an options group, with no line of its own above it, is a checklist.
    body = "What is this PR:\n- [x] Bug fix\n- [ ] Other\n\n" + done
    assert unticked_items(body) == ["I have added tests", "I have updated the docs"]
    # A common template says "all the boxes that apply" above its real checklist.
    apply = "## Checklist:\n<!-- put an `x` in all the boxes that apply -->\n"
    assert len(unticked_items(apply + done)) == 2


def test_a_checklist_item_of_unclosed_links_is_read_quickly() -> None:
    import time

    from git_into_gsoc.github.prcheck import unticked_items

    # 65,536 "[" in one item took 10 seconds on main (audit, 2026-12-09).
    start = time.perf_counter()
    assert len(unticked_items("- [ ] " + "[" * 65_536)) == 1
    assert len(unticked_items("- [ ] " + " *a" * 5_000)) == 1
    assert time.perf_counter() - start < 2
    assert unticked_items("- [ ] I ran [the *tests*](https://example.org) **twice**") == [
        "I ran the tests twice"
    ]


_DONE = "- [x] I have read the contributing guidelines\n- [ ] I have added tests\n"
_REAL_CHECKLISTS = {
    "a question, a line of description, then the checklist": (
        "## What does this PR do?\nFixes the crash in the parser.\n\n"
        + _DONE
        + "- [ ] I have updated the changelog\n",
        ["I have added tests", "I have updated the changelog"],
    ),
    "bold labels in place of headings": (
        "**What does this PR do?**\nFixes foo.\n\n**Checklist**\n"
        "- [x] I have read CONTRIBUTING\n- [ ] Tests added\n- [ ] Docs updated\n",
        ["Tests added", "Docs updated"],
    ),
    "an answer to the question, then the checklist": (
        "Type of change: bug fix\n\nBefore you submit:\n"
        "- [x] I ran the tests\n- [ ] I added a changelog entry\n- [ ] I signed the CLA\n",
        ["I added a changelog entry", "I signed the CLA"],
    ),
    "an answer on the line above short items": (
        "Type of change: bug fix\n- [x] tests\n- [ ] docs\n",
        ["docs"],
    ),
    "check one more time": (
        "Please check one more time that:\n- [x] tests pass\n- [ ] docs build\n",
        ["docs build"],
    ),
    "select one or more reviewers": (
        "Select one or more reviewers, then confirm:\n- [x] CI is green\n- [ ] changelog updated\n",
        ["changelog updated"],
    ),
    "a checklist named in its own heading": (
        "### Checklist: what does this PR include\n- [x] tests\n- [ ] docs\n- [ ] changelog\n",
        ["docs", "changelog"],
    ),
    "options that run on into statements": (
        "## Type of change\n- [x] Bug fix\n- [ ] New feature\n"
        "- [ ] I have added tests that prove my fix is effective\n"
        "- [ ] I have added necessary documentation\n",
        [
            "New feature",
            "I have added tests that prove my fix is effective",
            "I have added necessary documentation",
        ],
    ),
    "what the pull request changes, as nouns": (
        "## What does this PR change?\n- [x] Code\n- [ ] Tests\n- [ ] Changelog\n",
        ["Tests", "Changelog"],
    ),
    "what the pull request includes": (
        "What does this pull request include?\n- [x] Docs\n- [ ] Tests\n",
        ["Tests"],
    ),
    "no option ticked": (
        "## Type of change\n- [ ] Bug fix\n- [ ] New feature\n",
        ["Bug fix", "New feature"],
    ),
}


def test_a_checklist_near_a_question_is_still_a_checklist() -> None:
    """The first rule for options looked for the question in the three lines above the
    checkboxes, so each of these reported nothing: a newcomer was told no box was left
    (review, 2026-12-10). The answers are main's."""
    from git_into_gsoc.github.prcheck import unticked_items

    for what, (body, left) in _REAL_CHECKLISTS.items():
        assert unticked_items(body) == left, what


def test_options_directly_under_their_question_are_settled_by_one_tick() -> None:
    from git_into_gsoc.github.prcheck import unticked_items

    # The pull request the audit read (the Neuroinformatics Unit's movement), as GitHub
    # sends it: a bold question, a blank line, the options, with "\r\n" line ends.
    movement = (
        "Only the last commit is unique to this PR.\r\n\r\n**What is this PR**\r\n\r\n"
        "- [ ] Bug fix\r\n- [x] Addition of a new feature\r\n- [ ] Other\r\n\r\n"
        "**Why is this PR needed?**\r\n\r\nIt is fairly standard.\r\n"
    )
    assert unticked_items(movement) == []
    classic = (
        "## Types of changes\n<!--- What types of changes does your code introduce? -->\n"
        "- [x] Bug fix (non-breaking change which fixes an issue)\n- [ ] New feature\n"
        "- [ ] Breaking change\n\n## Checklist:\n<!--- Go over all the following points -->\n"
        "- [x] My code follows the code style of this project.\n"
        "- [ ] I have updated the documentation accordingly.\n"
    )
    assert unticked_items(classic) == ["I have updated the documentation accordingly."]
    vue = (
        "**What kind of change does this PR introduce?** (check at least one)\n\n"
        "- [x] Bugfix\n- [ ] Feature\n\n"
        "**Does this PR introduce a breaking change?** (check one)\n\n- [ ] Yes\n- [x] No\n\n"
        "**The PR fulfills these requirements:**\n\n"
        "- [x] It's submitted to the `dev` branch\n- [ ] All tests are passing\n"
    )
    assert unticked_items(vue) == ["All tests are passing"]
