"""Which reel `reel export next` picks, its refusals, and the words of `--show` (B149, B150)."""

from datetime import UTC, datetime
from pathlib import Path

from list_parts import FACEBOOK, YOUTUBE, ListProject, cached

from reelfactory.application.export_next import (
    SYNC_DID_NOT_END_WELL,
    ReelToSend,
    after_sync,
    choose_next,
    refuse_flags,
    refuse_no_place,
    shown_words,
    stop_for_bad_sync,
)
from reelfactory.application.outcome import RunOutcome
from reelfactory.domain.exit_codes import ExitCode
from reelfactory.domain.export import ExportPlan
from reelfactory.domain.insights import VideoState
from reelfactory.domain.post import PostText, YoutubeText

BOTH = [YOUTUBE, FACEBOOK]


def stop_of(choice: ReelToSend | RunOutcome) -> RunOutcome:
    assert isinstance(choice, RunOutcome)
    return choice


def test_b149_the_lowest_number_on_neither_place_is_chosen() -> None:
    project = ListProject()
    project.add("01-a")
    project.send("01-a", YOUTUBE, "yt1", found=True)
    project.add("02-b")
    project.add("03-c")

    choice = choose_next(project.lists(), BOTH)

    assert choice == ReelToSend("02-b", 2)


def test_b149_a_reel_on_one_asked_place_only_is_not_next_for_that_place() -> None:
    project = ListProject()
    project.add("01-a")
    project.send("01-a", YOUTUBE, "yt1", found=True)
    project.add("02-b")

    assert choose_next(project.lists(), [YOUTUBE]) == ReelToSend("02-b", 2)
    assert choose_next(project.lists(), [FACEBOOK]) == ReelToSend("01-a", 1)


def test_b149_a_next_reel_that_is_not_ready_stops_and_names_the_first_ready_one() -> None:
    project = ListProject()
    project.add("01-a", stage="pictures", post=False)
    project.add("02-b")

    stop = stop_of(choose_next(project.lists(), BOTH))

    assert stop.exit_code == ExitCode.BRIEF_WRONG
    assert stop.message.startswith("Next is #1 01-a: ")
    assert "The first ready one is #2 02-b: uv run reel export 02-b --youtube --facebook" in (
        stop.message
    )
    assert stop.message.endswith("Nothing was sent.")


def test_b149_a_next_reel_that_is_not_ready_and_no_ready_one_after_it_names_none() -> None:
    project = ListProject()
    project.add("01-a", stage=None, post=False)

    stop = stop_of(choose_next(project.lists(), BOTH))

    assert "Next is #1 01-a: " in stop.message
    assert "The first ready one" not in stop.message


def test_b149_a_number_with_two_folders_is_next_and_never_jumped_over() -> None:
    project = ListProject()
    project.add("05-a")
    project.add("05-b")
    project.add("06-c")

    stop = stop_of(choose_next(project.lists(), BOTH))

    assert stop.message.startswith("Next is #5: ")
    assert "05-a, 05-b" in stop.message
    assert "The first ready one is #6 06-c" in stop.message


def test_b149_nothing_left_to_publish_exits_0_and_sends_nothing() -> None:
    project = ListProject()
    project.add("01-a")
    project.send("01-a", YOUTUBE, "yt1", found=True)
    project.send("01-a", FACEBOOK, "fb1", found=True)
    project.save_cache(youtube=[cached("yt1")], facebook=[cached("fb1", VideoState.DRAFT)])

    stop = stop_of(choose_next(project.lists(), BOTH))

    assert stop.exit_code == ExitCode.BUILT_CLEAN
    assert stop.message == "Nothing left to publish on youtube and facebook."


def test_b149_no_page_that_names_every_asked_place_is_refused() -> None:
    project = ListProject(
        settings_tail=(
            '\n[export]\nai_label = true\nmade_for_kids = false\nyoutube_channel_id = "UC1"\n'
            "youtube_category = 27\n"
        )
    )
    project.add("01-a")

    stop = stop_of(choose_next(project.lists(), BOTH))

    assert stop.exit_code == ExitCode.BRIEF_WRONG
    assert stop.message == "no page names youtube and facebook in [export]"


def test_b149_more_than_one_page_that_exports_there_is_refused() -> None:
    project = ListProject()
    project.copy_page("other")
    project.add("01-a")
    project.add("02-b", stage=None)
    project.name_profile("02-b", "other")

    stop = stop_of(choose_next(project.lists(), BOTH))

    assert stop.exit_code == ExitCode.BRIEF_WRONG
    assert stop.message == "more than one page exports there: send the reel by its id"


def test_b149_b150_a_flag_that_does_not_fit_is_refused_with_exit_2() -> None:
    show_with_id = refuse_flags("01-a", show=True, again=False)
    again_with_next = refuse_flags("next", show=False, again=True)

    assert show_with_id is not None
    assert show_with_id.exit_code == ExitCode.BRIEF_WRONG
    assert show_with_id.message == "--show works only with `reel export next`"
    assert again_with_next is not None
    assert again_with_next.exit_code == ExitCode.BRIEF_WRONG
    assert "--again cannot be used with next" in again_with_next.message
    assert refuse_flags("next", show=True, again=False) is None
    assert refuse_flags("01-a", show=False, again=True) is None


def test_b120_no_place_asked_says_what_reel_export_says() -> None:
    refusal = refuse_no_place()

    assert refusal.exit_code == ExitCode.BRIEF_WRONG
    assert "say where to send it: add --youtube, --facebook or both" in refusal.message


# --- the words of --show ---


def plan_of(moment: datetime | None = None, facebook_text: str = "Hook line\nmore") -> ExportPlan:
    return ExportPlan(
        folder=Path("/p/videos/15-beaten-coffee"),
        video=Path("/p/videos/15-beaten-coffee/output/v.mp4"),
        build="output/v.mp4",
        post=PostText(
            facebook=facebook_text,
            youtube=YoutubeText(title="Beaten coffee", description="D", tags=("a",)),
        ),
        destinations=(YOUTUBE, FACEBOOK),
        moment=moment,
        thumbnail=Path("/p/videos/15-beaten-coffee/input/thumbnail.png"),
    )


NOW = datetime(2027, 1, 2, 9, 0, tzinfo=UTC)


def test_b150_show_words_name_the_reel_its_texts_the_places_and_that_it_is_a_draft() -> None:
    words = shown_words(plan_of(), 15, None, NOW)

    assert words.splitlines() == [
        "Next: #15 15-beaten-coffee",
        "YouTube title: Beaten coffee",
        "Facebook text starts: Hook line",
        "Places: youtube and facebook",
        "As a draft",
        "Thumbnail: /p/videos/15-beaten-coffee/input/thumbnail.png",
        "Nothing was sent. To send it: uv run reel export next --youtube --facebook",
    ]


def test_b150_show_words_for_a_scheduled_reel_repeat_the_time_in_the_command() -> None:
    moment = datetime(2027, 1, 5, 19, 0, tzinfo=UTC)

    words = shown_words(plan_of(moment), 15, "2027-01-05 19:00", NOW)

    assert "Scheduled for " in words
    assert words.endswith('--youtube --facebook --at "2027-01-05 19:00"')


def test_b149_a_thumbnail_less_plan_says_none() -> None:
    plan = ExportPlan(
        folder=Path("/p/videos/15-beaten-coffee"),
        video=Path("/p/videos/15-beaten-coffee/output/v.mp4"),
        build="output/v.mp4",
        post=PostText(facebook="Hook", youtube=None),
        destinations=(FACEBOOK,),
        moment=None,
        thumbnail=None,
    )

    assert "Thumbnail: none" in shown_words(plan, 15, None, NOW).splitlines()


# --- the sync's place in the outcome ---


def test_b149_a_sync_that_ended_with_0_does_not_stop_the_export() -> None:
    assert stop_for_bad_sync(RunOutcome(ExitCode.BUILT_CLEAN, "youtube: ok")) is None


def test_b149_a_sync_that_did_not_end_with_0_stops_with_its_code_and_words() -> None:
    stop = stop_for_bad_sync(RunOutcome(ExitCode.STOPPED_BY_ERROR, "youtube: login is old"))

    assert stop is not None
    assert stop.exit_code == ExitCode.STOPPED_BY_ERROR
    assert stop.message == f"youtube: login is old\n{SYNC_DID_NOT_END_WELL}"


def test_b149_the_sync_words_come_first_and_the_rest_decides_the_code() -> None:
    sync = RunOutcome(ExitCode.BUILT_CLEAN, "youtube: ok")

    joined = after_sync(sync, RunOutcome(ExitCode.BRIEF_WRONG, "refused"))

    assert joined.exit_code == ExitCode.BRIEF_WRONG
    assert joined.message == "youtube: ok\nrefused"


def test_b149_an_empty_sync_message_leaves_no_blank_line() -> None:
    joined = after_sync(
        RunOutcome(ExitCode.BUILT_CLEAN, ""), RunOutcome(ExitCode.BUILT_CLEAN, "sent")
    )

    assert joined.message == "sent"
