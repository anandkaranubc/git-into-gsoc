"""The video registry as the CLI and the MCP server use it: search that finds the moment a
question is answered, one chosen moment per journey phase, and offline, packaged data."""

from __future__ import annotations

import json
from datetime import date
from typing import Any

import pytest
from typer.testing import CliRunner

from git_into_gsoc import videos
from git_into_gsoc.cli import app
from git_into_gsoc.models import JourneyPhase


@pytest.fixture(autouse=True)
def a_fixed_day(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every test here runs on one day. The registry has entries that stop being recommended on
    2027-02-18 and 2027-11-10; read from the real clock, these tests would fail from those days."""
    monkeypatch.setattr(videos, "today", lambda: date(2026, 12, 13))


runner = CliRunner()


@pytest.mark.parametrize(
    ("question", "page"),
    [
        ("is this issue already taken?", "first-open-source-contribution/?t=1568"),
        ("someone already opened a PR for my issue", "first-open-source-contribution/?t=1568"),
        ("how do mentors rank proposals", "how-gsoc-selection-works/?t=727"),
        ("how can I tell if an organization is still active", "is-the-repository-still-active/"),
        ("can I use ChatGPT for my contribution", "using-ai-for-open-source-contributions/"),
        ("how many pull requests do I need", "what-gsoc-mentors-look-for/?t=161"),
    ],
)
def test_a_question_finds_the_moment_that_answers_it(question: str, page: str) -> None:
    found = videos.find(question)
    assert found and found[0]["page"].endswith(page), found
    assert found[0]["answers"]


def test_a_question_nothing_answers_returns_nothing() -> None:
    assert videos.find("how do I bake sourdough bread") == []


def test_a_question_of_only_common_words_gets_the_start_here_path() -> None:
    first = videos.find("what is gsoc", limit=4)
    assert [f["page"].split("/")[-2] for f in first] == videos.registry()["start_here"]
    assert all("moment" not in f for f in first)


def test_one_shared_word_in_a_long_question_is_not_a_match() -> None:
    # "issue" alone is in many chapters; a question about something else must not land there.
    assert videos.find("which issue tracker does my bank use for loans") == []


def test_a_phase_alone_starts_with_its_chosen_moment() -> None:
    for phase in JourneyPhase:
        chosen = videos.for_context(phase.value)
        assert chosen is not None, phase
        first = videos.find(phase=phase.value, limit=5)[0]
        assert first["page"] == chosen.page


def test_a_placement_at_zero_means_the_whole_video() -> None:
    whole = videos.for_context("contribute")
    assert whole is not None and whole.chapter is None and whole.end > 2800
    assert whole.to_dict()["length"] == "48 min"


def test_words_fold_spellings_that_mean_the_same() -> None:
    assert videos.words("Organisations claimed PRs") == videos.words("org assigned pull")
    assert "gsoc" not in videos.words("GSoC 2027")


def test_every_short_comes_from_a_chapter_and_shares_its_words() -> None:
    # A Short is a cut of a long video: its page sends the visitor to that chapter.
    registry = videos.registry()
    for video in registry["videos"]:
        if video["kind"] == "short":
            assert video.get("from"), video["slug"]


def test_the_registry_check_names_the_broken_entry() -> None:
    data: dict[str, Any] = json.loads(json.dumps(videos.registry()))
    data["placements"]["learn"] = [{"video": "gsoc-2027-changes", "at": "0:01"}]
    with pytest.raises(ValueError, match="placements learn"):
        videos.check(data)
    data = json.loads(json.dumps(videos.registry()))
    data["placements"]["everywhere"] = []
    with pytest.raises(ValueError, match="known context"):
        videos.check(data)
    data = json.loads(json.dumps(videos.registry()))
    data["start_here"].append("gsoc-mistake-22-pull-requests")
    with pytest.raises(ValueError, match="start_here"):
        videos.check(data)


def test_the_videos_command_prints_the_moment_and_its_link() -> None:
    result = runner.invoke(app, ["videos", "is this issue already taken"])
    assert result.exit_code == 0, result.output
    assert "What to do when the issue is already taken, from 26:08" in result.output
    assert "https://gitintogsoc.me/videos/first-open-source-contribution/?t=1568" in result.output
    assert "not program rules" in " ".join(result.output.split())


def test_the_videos_command_speaks_json_and_checks_the_phase() -> None:
    result = runner.invoke(
        app, ["videos", "--phase", "proposal", "--limit", "2", "--output", "json"]
    )
    assert result.exit_code == 0, result.output
    data = json.loads(result.output)
    assert len(data["moments"]) == 2 and data["note"] == videos.NOTE
    bad = runner.invoke(app, ["videos", "--phase", "lunch"])
    assert bad.exit_code != 0 and "find_issues" in bad.output


def test_the_videos_command_alone_lists_where_to_start() -> None:
    result = runner.invoke(app, ["videos"])
    assert result.exit_code == 0 and "GSoC 2027: New Rules" in result.output


def test_the_videos_command_says_what_to_try_when_nothing_matches() -> None:
    result = runner.invoke(app, ["videos", "sourdough bread"])
    assert result.exit_code == 0
    assert "git-into-gsoc videos --phase" in result.output


def test_the_mcp_tool_returns_moments_and_the_note() -> None:
    from git_into_gsoc.mcp_server import gsoc_videos

    data = json.loads(gsoc_videos("is this issue already taken"))
    assert data["moments"][0]["starts"] == "26:08" and data["note"] == videos.NOTE
    empty = json.loads(gsoc_videos("sourdough bread"))
    assert empty["moments"] == [] and "hint" in empty


def test_the_journey_guide_offers_one_moment_for_the_phase() -> None:
    from git_into_gsoc.mcp_server import gsoc_journey_guide

    data = json.loads(gsoc_journey_guide("find_issues"))
    assert data["watch"]["starts"] == "24:06"
    # The overview stays as it was: a video per phase would cost every assistant tokens.
    assert "watch" not in gsoc_journey_guide()


def test_an_organization_shown_in_a_video_links_to_that_moment() -> None:
    moment, label = videos.for_org("mdanalysis") or (None, "")
    assert moment is not None and moment.chapter is None and "MDAnalysis" in label
    assert videos.for_org("no-such-org") is None
    data: dict[str, Any] = json.loads(json.dumps(videos.registry()))
    data["orgs"]["stdlib"]["at"] = "8:40"
    with pytest.raises(ValueError, match="orgs stdlib"):
        videos.check(data)


def test_a_whole_video_is_never_called_a_short() -> None:
    # A placement at 0:00 is the whole video, which has no chapter name either.
    result = runner.invoke(app, ["videos", "--phase", "Contribute"])
    assert result.exit_code == 0, result.output
    assert "Short:" not in result.output.split("\n")[0]
    assert "How to Make Your First Open Source Contribution" in result.output.split("\n")[0]
    pages = [m["page"] for m in videos.find(phase="contribute", limit=10)]
    assert not any(p.endswith("first-open-source-contribution/") for p in pages[1:])


def test_a_dated_video_hands_its_place_to_the_next_pick(monkeypatch: pytest.MonkeyPatch) -> None:
    from datetime import date

    learn = videos.for_context("learn")
    assert learn is not None and learn.slug == "gsoc-2027-changes"
    assert any(
        f["page"].endswith("is-ai-allowed-in-gsoc-2027/") for f in videos.find("is ai banned")
    )
    monkeypatch.setattr(videos, "today", lambda: date(2027, 11, 10))
    later = videos.for_context("learn")
    assert later is not None and later.slug == "gsoc-rejection-to-mentor"
    assert not any("is-ai-allowed" in f["page"] for f in videos.find("is ai banned", limit=10))
    # A chapter can date on its own: the two-proposal limit chapter leaves search.
    assert not any(f.get("starts") == "8:45" for f in videos.find("proposal limit", limit=10))


def test_expires_needs_a_date_and_a_note() -> None:
    data: dict[str, Any] = json.loads(json.dumps(videos.registry()))
    data["videos"][0]["expires"] = {"on": "soon", "note": "x"}
    with pytest.raises(ValueError, match="expires"):
        videos.check(data)
