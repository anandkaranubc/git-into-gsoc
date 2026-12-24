"""The time budget turns hours per week and the next milestone into a plan."""

from __future__ import annotations

from git_into_gsoc.coach import hours_note, longest_weeks, standard_weeks, time_budget
from git_into_gsoc.models import ProgressState


def _program(*milestones: tuple[str, str, int, bool], phase: str = "org_exploration") -> dict:
    return {
        "phase": {"id": phase},
        "timeline": [
            {"key": key, "label": label, "days_until": days, "status": "upcoming", "official": ok}
            for key, label, days, ok in milestones
        ],
    }


def test_budget_targets_the_proposal_deadline_and_splits_hours() -> None:
    state = ProgressState(profile={"hours_per_week": 6}, phases={"community": True})
    program = _program(
        ("orgs_announced", "Organizations announced", 10, True),
        ("proposal_deadline", "Proposal deadline", 42, True),
    )
    budget = time_budget(state, program)
    assert budget is not None
    assert budget["until"] == "Proposal deadline"
    assert budget["weeks"] == 6 and budget["hours_available"] == 36
    assert budget["official"] is True
    assert sum(part["hours"] for part in budget["suggested_split"]) in {35, 36, 37}
    assert budget["suggested_split"][0]["what"].startswith("Proposal")


def test_budget_needs_hours_and_a_milestone() -> None:
    assert time_budget(ProgressState(), _program(("x", "X", 10, True))) is None
    assert time_budget(ProgressState(profile={"hours_per_week": 5}), _program()) is None
    far = _program(("proposal_deadline", "Proposal deadline", 300, False))
    assert time_budget(ProgressState(profile={"hours_per_week": 5}), far) is None


def test_budget_before_community_contact_puts_setup_first() -> None:
    state = ProgressState(profile={"hours_per_week": "4"})
    budget = time_budget(state, _program(("orgs_announced", "Orgs announced", 14, False)))
    assert budget is not None
    assert budget["official"] is False
    assert budget["suggested_split"][1]["what"].startswith("Set the project up")


def test_each_project_size_has_its_own_longest_coding_period() -> None:
    # Google: small projects run 8 weeks and at most 12; medium and large ones 12 and at
    # most 22. One 22-week limit for all had told people with 5 hours a week to apply for a
    # small project over 18 weeks, which no organization can grant (audit, 2026-12-23).
    assert (standard_weeks(90), longest_weeks(90)) == (8, 12)
    assert (standard_weeks(175), longest_weeks(175)) == (12, 22)
    assert (standard_weeks(350), longest_weeks(350)) == (12, 22)


def test_hours_note_says_which_project_sizes_fit() -> None:
    # 90 hours need 8 hours a week over the 12 weeks a small project can have.
    for hours, weeks in ((3, 30), (5, 18), (7, 13)):
        few = hours_note(hours) or ""
        assert f"even a small project (about 90 hours) takes about {weeks} weeks" in few
        assert (
            "a small project at most 12" in few
            and "about 12 hours a week, or at least 8 if your mentor" in few
        )
        assert "developers.google.com/open-source/gsoc/help/accepted-students" in few
    assert "large projects would not fit" in (hours_note(10) or "")
    # A simulated run at 15 hours a week was told to choose a small idea, though a
    # medium one (about 175 hours) fits in 12 weeks.
    assert "Choose a small or medium idea" in (hours_note(15) or "")
    # 8 hours: both sizes sit at their very limit, so only the smallest is advised.
    eight = hours_note(8) or ""
    assert "a small project (about 90 hours) would take about 12 weeks of the 12" in eight
    assert "a medium one (about 175 hours) would take about 22 weeks of the 22" in eight
    assert "little room for exams or setbacks" in eight
    assert "Choose a small idea and state your hours in your proposal" in eight
    # 10 hours: 9 weeks fits a small project, but only on a longer timeline than its 8.
    assert (
        "a small project (about 90 hours) fits in about 9 weeks, longer than the standard "
        "8, so agree a longer timeline with your mentor and the organization admin"
        in (hours_note(10) or "")
    )
    # The standard period or less needs no such words.
    assert "agree a longer timeline" not in (hours_note(15) or "")
    # 16 hours: 350 hours is 22 weeks, at the limit; 20 hours: 18 weeks, all fit.
    assert "a large one (about 350 hours) would take about 22 weeks" in (hours_note(16) or "")
    assert hours_note(20) is None
    assert hours_note(None) is None and hours_note("lots") is None


def test_saving_few_hours_explains_the_fit(tmp_path) -> None:  # type: ignore[no-untyped-def]
    from typer.testing import CliRunner

    from git_into_gsoc.cli import app

    result = CliRunner().invoke(app, ["profile", "--hours", "5"])
    assert result.exit_code == 0, result.output
    assert "a small project at most 12" in " ".join(result.output.split())


def test_ideas_too_big_for_the_saved_hours_are_marked_and_listed_last() -> None:
    # A simulated beginner with 5 hours a week saw a 350-hour idea ranked first.
    from git_into_gsoc.service import _mark_ideas_too_big

    ideas = [
        {"title": "Theming", "hours": 350},
        {"title": "Docs", "hours": 90},
        {"title": "Scheduler", "hours": 175},
        {"title": "Unknown size"},
    ]
    note = _mark_ideas_too_big(ideas, 8)
    assert [i["title"] for i in ideas] == ["Docs", "Scheduler", "Unknown size", "Theming"]
    assert [i["too_big_for_your_hours"] for i in ideas] == [False, False, False, True]
    assert note is not None and "1 idea(s)" in note and "12 weeks for a small project" in note
    # 90 hours over 12 weeks need 8 hours a week, so at 5 even the small one is too big.
    _mark_ideas_too_big(ideas, 5)
    assert next(i for i in ideas if i["title"] == "Docs")["too_big_for_your_hours"]
    assert _mark_ideas_too_big([{"hours": 350}], 20) is None
    assert _mark_ideas_too_big([{"hours": 350}], None) is None


def test_the_proposal_share_starts_once_organizations_are_announced() -> None:
    """A fresh profile, 70 days before organizations were announced, was told to spend
    120 hours on "Proposal: draft from the template, get mentor feedback, revise": the
    split followed the deadline, whatever the phase (audit, 2026-12-09)."""
    state = ProgressState(profile={"hours_per_week": 15})
    milestones = (
        ("orgs_announced", "Organizations announced", 70, False),
        ("proposal_deadline", "Proposal deadline", 110, False),
    )
    early = time_budget(state, _program(*milestones, phase="before_announcement"))
    assert early is not None and early["until"] == "Proposal deadline"
    assert not any(part["what"].startswith("Proposal") for part in early["suggested_split"])
    assert early["suggested_split"][1]["what"].startswith("Set the project up")
    for phase in ("org_exploration", "proposal_window"):
        later = time_budget(state, _program(*milestones, phase=phase))
        assert later is not None and later["suggested_split"][0]["what"].startswith("Proposal")
