"""The site's start page ranks with the package's own code, run in the browser.

These tests run that same code (``scripts/start_page.py``) natively on the JSON the
site build writes, and check it against the benchmark index the CLI uses. If the
JSON round trip or the page's wrapper ever drifted from `rank_orgs`, the benchmark
personas in ``evals/`` would show it here.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.build_site import start_data  # noqa: E402
from scripts.eval_matching import catalog  # noqa: E402
from scripts.start_page import answer, hours_advice, load_index, shared_fit  # noqa: E402

from git_into_gsoc.matching.profile import build_profile  # noqa: E402
from git_into_gsoc.matching.rank import OrgIndex  # noqa: E402


def _personas() -> list[dict[str, Any]]:
    out = []
    for name in ("personas.json", "dev2.json"):
        data = json.loads((ROOT / "evals" / name).read_text(encoding="utf-8"))
        out.extend(p["profile"] for p in data["personas"])
    return out


@pytest.fixture(scope="module")
def page_index() -> OrgIndex:
    """The index the browser builds: through JSON, as ``orgs.json`` is written and read."""
    data_dir = ROOT / "src/git_into_gsoc/data"
    official = json.loads((data_dir / "official_orgs.json").read_text(encoding="utf-8"))
    signals = json.loads((data_dir / "org_signals.json").read_text(encoding="utf-8"))
    return load_index(json.loads(json.dumps(start_data(official, signals))))


def test_page_ranks_every_benchmark_persona_exactly_as_the_cli(page_index: OrgIndex) -> None:
    cli = catalog().index
    for profile in _personas():
        person = build_profile(
            technologies=profile.get("technologies"),
            interests=profile.get("interests"),
            experience=profile.get("experience"),
            hours_per_week=profile.get("hours_per_week"),
        )
        ours = page_index.rank(person, limit=10)
        theirs = cli.rank(person, limit=10)
        assert [(m.org.name, m.score, m.fit) for m in ours] == [
            (m.org.name, m.score, m.fit) for m in theirs
        ], profile
        for mine, cli_match in zip(ours, theirs, strict=True):
            assert mine.reasons() == cli_match.reasons()
            assert mine.evidence() == cli_match.evidence()
            assert mine.caveats == cli_match.caveats


def test_answer_is_shaped_like_what_start_prints(page_index: OrgIndex) -> None:
    result = answer(
        page_index,
        technologies="pyhton",
        interests="science, ai",
        hours=10,
        experience="new",
    )
    assert len(result["organizations"]) == 3
    assert result["read_as"] == ["Read 'pyhton' as 'python'."]
    assert result["commands"] == [
        "git-into-gsoc profile --experience new",
        'git-into-gsoc start --tech "pyhton" --interests "science, ai" --hours 10',
    ]
    assert result["next_steps"][0]["command"].startswith("git-into-gsoc org ")
    first = result["organizations"][0]
    match = page_index.rank(
        build_profile(
            technologies=["pyhton"],
            interests=["science", "ai"],
            experience="new",
            hours_per_week=10,
        ),
        limit=1,
    )[0]
    assert first["name"] == match.org.name
    assert first["why"]
    assert all(any(why in reason for reason in match.reasons()) for why in first["why"])
    # what the visitor's hours allow is said once for the page, never on a card
    assert not [c for org in result["organizations"] for c in org["caveats"] if "hours a week" in c]
    assert result["hours_advice"]["lead"].startswith("10 hours a week is enough")
    assert first["fit"] in {"strong", "good", "partial"}
    assert first["slug"]


def test_the_hours_advice_opens_with_what_is_possible_and_uses_the_tools_sums() -> None:
    from git_into_gsoc.coach import hours_note, project_weeks

    for hours in range(1, 41):
        advice, note = hours_advice(hours), hours_note(hours)
        # the page and the terminal warn the same people
        assert (advice is None) == (note is None), hours
        if advice:
            assert advice["lead"].startswith(f"{hours} hours a week is enough"), hours
    ten = hours_advice(10)
    assert ten and "a small or medium project" in ten["lead"]
    assert f"about {project_weeks(10)['small']} weeks for a small one" in ten["rest"]
    assert "A large one does not fit." in ten["rest"]
    too_few = hours_advice(5)
    assert too_few and "not enough for a GSoC project yet" in too_few["rest"]
    assert hours_advice(None) is None


def test_a_fit_every_card_shares_is_said_once(
    page_index: OrgIndex,
) -> None:
    result = answer(page_index, technologies="python", interests="ai", hours=10, experience="new")
    assert {org["fit"] for org in result["organizations"]} == {"good"}
    assert result["shared_fit"] == "good"


def test_the_shared_fit_is_the_one_every_card_has() -> None:
    assert shared_fit([{"fit": "strong"}, {"fit": "good"}]) is None
    # "cobol" and "chess" find one partial match, which was headed "one that fits you".
    assert shared_fit([{"fit": "partial"}]) == "partial"
    assert shared_fit([{"fit": None}, {"fit": None}]) is None
    assert shared_fit([{"fit": "partial"}, {"fit": "partial"}]) == "partial"


def test_sitting_out_organizations_are_set_aside_as_start_does(page_index: OrgIndex) -> None:
    sitting_out = {
        p.org.name
        for p in page_index.profiles
        if p.participation.get("status") == "not_taking_part"
    }
    assert sitting_out, "the snapshot has no organization sitting out; pick another case"
    result = answer(page_index, technologies="django", interests="web", limit=1)
    shown = {org["name"] for org in result["organizations"]}
    assert shown and not shown & sitting_out
    for org in result["set_aside"]:
        assert org["name"] in sitting_out
        assert org["status"] == "not_taking_part"
        assert org["url"]


def test_blank_answers_rank_nothing(page_index: OrgIndex) -> None:
    result = answer(page_index, technologies="", interests="", hours=None, experience=None)
    assert result["organizations"] == []
    assert result["commands"] == ["git-into-gsoc start"]


HOSTILE = [
    "python, c++",
    "R&D",
    "python, $(touch x)",
    "a`id`",
    "a!b",
    "100%PATH%",
    'x" & calc & "',
    "a$ & calc & rem ",
    "x | calc !",
    "it's $HOME",
    "x\N{RIGHT SINGLE QUOTATION MARK}; calc; \N{LEFT SINGLE QUOTATION MARK}",
    "x\N{RIGHT DOUBLE QUOTATION MARK}; calc; \N{LEFT DOUBLE QUOTATION MARK}",
    "café, 日本語",
    "line1\nline2",
    "tab\there",
    "back\\slash",
    "-n",
    "--help",
]
# Inside double quotes, sh, bash, zsh, cmd.exe and PowerShell read none of these specially.
ALLOWED = " -_.,+#/:()&|°'@"


@pytest.mark.parametrize("value", HOSTILE)
def test_a_quoted_answer_reaches_every_shell_as_plain_text(value: str, tmp_path: Path) -> None:
    # /start/#know=python, $(touch x) once came back as --tech "python, $(touch x)", and
    # pasting that into sh ran the $(...). Single quotes fixed sh and broke Windows:
    # cmd.exe ran the calc in 'a$ & calc & rem', and PowerShell ends a single-quoted
    # string at a curly quote. cmd.exe and PowerShell cannot run here, so their proof is
    # the shape: double quotes around nothing they read specially.
    import shutil
    import subprocess

    from scripts.start_page import shell_quote

    quoted = shell_quote(value)
    inner = quoted[1:-1]
    assert quoted == f'"{inner}"'
    assert all(c.isalnum() or c in ALLOWED for c in inner), quoted
    for dropped in '"$`\\%!^;<>*?~={}[]\n\t\N{LEFT SINGLE QUOTATION MARK}\N{RIGHT SINGLE QUOTATION MARK}\N{LEFT DOUBLE QUOTATION MARK}\N{RIGHT DOUBLE QUOTATION MARK}':
        assert dropped not in inner, (dropped, quoted)
    for shell in ("sh", "zsh"):
        if shutil.which(shell):
            # Git's sh on the Windows runner wrote café as UTF-8, and text=True read it
            # back in the runner's code page (cp1252): "cafÃ©".
            ran = subprocess.run(
                [shell, "-c", f"printf %s {quoted}"],
                cwd=tmp_path,
                capture_output=True,
                encoding="utf-8",
            )
            assert ran.stdout == inner and not ran.stderr, shell
    assert not list(tmp_path.iterdir())


def test_ordinary_answers_come_through_whole() -> None:
    from scripts.start_page import shell_quote

    for value in (
        "c++",
        "C#",
        "node.js",
        "R&D",
        "machine learning",
        "日本語",
        "café",
        "Ste||ar group",
        "52°North (GmbH)",
    ):
        assert shell_quote(value) == f'"{value}"'
    # what is dropped leaves no doubled or trailing space behind
    assert shell_quote("a$ & calc & rem ") == '"a & calc & rem"'
    assert shell_quote("%COMSPEC%") == '"COMSPEC"'


def test_the_terminal_command_cannot_run_what_a_link_put_in_an_answer(
    page_index: OrgIndex,
) -> None:
    result = answer(page_index, technologies="python, $(touch x)", interests="`id`, science")
    assert result["commands"] == [
        'git-into-gsoc start --tech "python, (touch x)" --interests "id, science"'
    ]
