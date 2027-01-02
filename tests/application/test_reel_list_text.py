"""What `reel list` prints: rows, dates, numbers, the next reel and the cache lines (B147)."""

from pathlib import Path

import pytest
from detail_parts import NOW, VOICE_TAKE_PART
from list_parts import FACEBOOK, YOUTUBE, ListProject, cached

from reelfactory.adapters.fakes import FakeClock
from reelfactory.application.outcome import RunOutcome
from reelfactory.application.reel_list_run import ReelListRun, combined_outcome
from reelfactory.domain.errors import UnknownError
from reelfactory.domain.exit_codes import ExitCode
from reelfactory.domain.insights import VideoState

BARE_EXPORT_PART = "\n[export]\nai_label = true\nmade_for_kids = false\nyoutube_category = 27\n"


def shown(project: ListProject) -> str:
    outcome = ReelListRun(project.files, project.store, FakeClock(NOW)).run()
    assert outcome.exit_code is ExitCode.BUILT_CLEAN
    return outcome.message


def line_with(text: str, word: str) -> list[str]:
    """The cells of the first line of the text that holds the word."""
    line = next(line for line in text.splitlines() if word in line)
    return line.split()


@pytest.mark.usefixtures("dhaka_time")
def test_b147_a_published_reel_shows_its_date_in_this_macs_time_and_its_numbers() -> None:
    project = ListProject()
    project.add("01-a")
    project.send("01-a", YOUTUBE, "yt1")
    project.save_cache(youtube=[cached("yt1", views=120)])

    cells = line_with(shown(project), "01-a")

    # 2026-12-20 08:30 UTC is 14:30 in Dhaka; likes are not given, comments are 2.
    assert cells == ["1", "01-a", "youtube", "published", "2026-12-20", "14:30", "120", "-", "2"]


def test_b147_a_missing_number_is_a_dash_and_a_real_zero_stays_zero() -> None:
    project = ListProject()
    project.add("01-a")
    project.send("01-a", YOUTUBE, "yt1")
    project.save_cache(youtube=[cached("yt1", views=0)])

    cells = line_with(shown(project), "01-a")

    assert cells[-3:] == ["0", "-", "2"]


def test_b147_a_video_with_no_date_shows_a_dash_not_a_date() -> None:
    project = ListProject()
    project.add("01-a")
    project.send("01-a", YOUTUBE, "yt1", found=True)

    cells = line_with(shown(project), "01-a")

    assert cells[:5] == ["1", "01-a", "youtube", "published", "-"]


def test_b147_a_reel_on_both_places_has_a_line_for_each_and_no_total() -> None:
    project = ListProject()
    project.add("01-a")
    project.send("01-a", YOUTUBE, "yt1")
    project.send("01-a", FACEBOOK, "fb1")
    project.save_cache(
        youtube=[cached("yt1", views=10)],
        facebook=[cached("fb1", state=VideoState.DRAFT, views=5, published_at=None)],
    )

    text = shown(project)

    lines = [line for line in text.splitlines() if "01-a" in line]
    assert [line.split()[2] for line in lines] == ["youtube", "facebook"]
    assert all(line.split()[-3] != "15" for line in lines)
    assert "15" not in text.split()


@pytest.mark.usefixtures("dhaka_time")
def test_b147_a_scheduled_reel_shows_its_time_in_this_macs_time() -> None:
    project = ListProject()
    project.add("01-a")
    project.send("01-a", YOUTUBE, "yt1", scheduled_for="2027-01-05T13:00:00+00:00")
    project.save_cache(youtube=[cached("yt1", state=VideoState.SCHEDULED, published_at=None)])

    cells = line_with(shown(project), "01-a")

    assert cells[3:6] == ["scheduled", "2027-01-05", "19:00"]


def test_b147_a_reel_on_no_place_shows_what_it_needs() -> None:
    project = ListProject()
    project.add("03-a", take=False)

    cells = line_with(shown(project), "03-a")

    assert cells[:6] == ["3", "03-a", "-", "needs", "voice", "take"]


def test_b147_a_number_with_several_folders_shows_each_one_and_says_to_choose() -> None:
    project = ListProject()
    project.add("01-a", post=False)
    project.add("01-b", post=False)

    text = shown(project)

    assert text.count("choose one folder") == 2
    assert "Keep post.toml in that one only" in text


def test_b147_folders_left_out_are_named_in_one_line() -> None:
    project = ListProject()
    project.add("01-a")
    project.add("01-b", post=False)
    project.add("02-c")
    project.add("02-d", post=False)

    text = shown(project)

    assert "Left out: 01-b (#1), 02-d (#2)" in text


def test_b147_a_ready_next_reel_names_the_export_command_for_the_places_and_ends_in_show() -> None:
    project = ListProject()
    project.add("01-a")

    text = shown(project)

    assert "Next: #1 01-a, ready: uv run reel export next --youtube --facebook --show" in text


def test_b147_a_next_reel_that_is_not_ready_says_what_it_needs_and_names_the_first_ready() -> None:
    project = ListProject()
    project.add("01-a", take=False)
    project.add("02-b")

    lines = shown(project).splitlines()

    start = next(i for i, line in enumerate(lines) if line.startswith("Next: #1 01-a: "))
    assert lines[start + 1].strip().startswith("uv run reel")
    assert lines[start + 2] == "First ready after it: #2 02-b"


def test_b148_when_every_reel_is_on_a_place_nothing_is_left_to_publish() -> None:
    project = ListProject()
    project.add("01-a")
    project.send("01-a", YOUTUBE, "yt1", found=True)

    assert "Next: nothing left to publish." in shown(project)


def test_b147_the_cache_lines_say_when_a_place_was_read_and_when_it_was_not() -> None:
    project = ListProject()
    project.add("01-a")
    project.save_cache(youtube=[])

    text = shown(project)

    assert "youtube: read 2026-12-29 " in text
    assert "facebook: not read yet: run uv run reel sync" in text


def test_b147_a_cache_that_cannot_be_read_is_told_without_being_made_again() -> None:
    project = ListProject()
    project.add("01-a")
    project.files.write_channels_cache("{broken")

    text = shown(project)

    assert "channels.json could not be read: run `uv run reel sync` to make it again" in text
    assert project.files.read_channels_cache() == "{broken"


def test_b147_with_no_export_anywhere_it_is_said_and_a_lone_folder_is_still_named() -> None:
    project = ListProject(settings_tail="")
    project.write("notes-only", "readme.txt", "x")

    text = shown(project)

    assert "No page has [export]" in text
    assert "Not in the list: notes-only (" in text


def test_b147_a_folder_with_no_number_and_no_page_is_named_next_to_the_list() -> None:
    project = ListProject()
    project.add("01-a")
    project.write("notes-only", "readme.txt", "x")

    assert "Not in the list: notes-only (" in shown(project)


def test_b147_a_reading_that_stops_ends_with_3_and_the_words(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = ListProject()
    project.add("01-a")

    def fail() -> list[Path]:
        raise UnknownError("the disk is gone")

    monkeypatch.setattr(project.files, "list_video_folders", fail)
    outcome = ReelListRun(project.files, project.store, FakeClock(NOW)).run()

    assert outcome.exit_code is ExitCode.STOPPED_BY_ERROR
    assert "the disk is gone" in outcome.message


def test_b147_the_sync_code_comes_first_and_the_list_is_still_shown() -> None:
    sync = RunOutcome(ExitCode.STOPPED_BY_ERROR, "facebook: not read")
    listing = RunOutcome(ExitCode.BUILT_CLEAN, "the list")

    combined = combined_outcome(sync, listing)

    assert combined.exit_code is ExitCode.STOPPED_BY_ERROR
    assert combined.message == "facebook: not read\n\nthe list"
    assert combined_outcome(RunOutcome(ExitCode.BUILT_CLEAN, "ok"), listing).exit_code == 0


def test_b147_a_page_that_names_no_channel_gets_no_export_command_and_no_cache_line() -> None:
    tail = BARE_EXPORT_PART + VOICE_TAKE_PART
    project = ListProject(tail)
    project.add("01-a")

    text = shown(project)

    assert "Next: #1 01-a, ready, but the page names no channel" in text
    assert "youtube_channel_id or facebook_page_id" in text
    assert "export next" not in text
    assert "not read yet" not in text


def test_b147_a_page_with_only_unnumbered_folders_on_no_place_says_no_reels_yet() -> None:
    project = ListProject()
    project.add("draft-a")

    assert "No reels yet." in shown(project)


def test_b147_the_cache_lines_come_in_the_export_order_youtube_then_facebook() -> None:
    project = ListProject()
    project.add("01-a")

    text = shown(project)

    assert text.index("youtube: not read yet") < text.index("facebook: not read yet")
