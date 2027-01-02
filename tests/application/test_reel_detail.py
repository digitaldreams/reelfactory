"""The top of a reel's detail page (B138, B140): made-up videos, files only, no tools."""

import pytest
from detail_parts import (
    EXPORT_PART,
    FOLDER,
    MAKE,
    NOW,
    ROOT,
    SCENES,
    VOICE_TAKE_PART,
    Reel,
    finished_reel,
    flagged,
    kinds,
    record,
)
from export_parts import POST
from factory_line import brief_text_of

from reelfactory.adapters.fakes import FakeClock, FakeJobStore
from reelfactory.application.brief_reader import read_brief
from reelfactory.application.reel_detail import collect_reel_detail
from reelfactory.domain.errors import BriefWrongError, UnknownError
from reelfactory.domain.job import Job, Station
from reelfactory.domain.post import Destination
from reelfactory.domain.reel_detail import StepKind, StepName, VoiceLabel
from reelfactory.domain.validation import ValidationWarning

# --- where the reel is ---


def test_b138_a_reel_never_built_has_nothing_done_and_is_to_be_made() -> None:
    reel = Reel(EXPORT_PART)
    detail = collect_reel_detail("demo", reel.files, FakeJobStore(), FakeClock(NOW))

    assert detail.video_id == "demo"
    assert detail.title == "T"
    assert detail.written_at == NOW.astimezone().strftime("%Y-%m-%d %H:%M")
    assert kinds(detail)[StepName.SCRIPT] is StepKind.NOT_RUN
    assert detail.where.startswith("Never built")
    assert detail.next_step.command == MAKE
    assert detail.voice is None


def test_b138_the_steps_are_in_the_order_of_the_line() -> None:
    detail = Reel().detail()

    assert [state.step for state in detail.steps] == list(StepName)


def test_b138_a_run_stopped_after_the_voice_says_it_is_not_finished_and_no_reason() -> None:
    reel = Reel(EXPORT_PART)
    reel.make_until("voice")
    reel.write("error.log", "Traceback: old news")

    detail = reel.detail()

    assert kinds(detail)[StepName.VOICE] is StepKind.DONE
    assert kinds(detail)[StepName.VIDEO] is StepKind.NOT_RUN
    assert "Not finished" in detail.where
    assert "after the voice" in detail.where
    assert "No reason is saved" in detail.where
    assert "Traceback" not in detail.model_dump_json()
    assert detail.next_step.command == MAKE


def test_b138_a_step_half_made_is_not_run_yet() -> None:
    reel = Reel()
    reel.add(record(1, Station.PICTURES))

    assert kinds(reel.detail())[StepName.PICTURES] is StepKind.NOT_RUN


def test_b138_a_station_no_scene_asks_for_does_not_hold_pictures_back() -> None:
    reel = Reel()
    reel.make_until("pictures")  # no scene has a motion or a change

    assert kinds(reel.detail())[StepName.PICTURES] is StepKind.DONE


def test_b138_a_motion_a_scene_asks_for_holds_pictures_back() -> None:
    reel = Reel()
    reel.brief_text = brief_text_of("One two three.|A ship|mist drifts", SCENES[1])
    reel.job = Job(brief=read_brief(reel.brief_text))
    reel.make_until("pictures")

    assert kinds(reel.detail())[StepName.PICTURES] is StepKind.NOT_RUN


def test_b138_flags_are_counted_per_step_and_warnings_on_the_script() -> None:
    reel = Reel(EXPORT_PART)
    reel.make_until("report")
    weak_render = reel.render("r").model_copy(update={"flags": flagged(Station.RENDER).flags})
    reel.add(flagged(Station.CHECK), weak_render, flagged(Station.REVIEW))
    warning = ValidationWarning(check="c", message="m")
    reel.job = reel.job.model_copy(update={"warnings": (warning,)})

    detail = reel.detail()
    by_step = {state.step: state for state in detail.steps}

    assert by_step[StepName.SCRIPT].kind is StepKind.DONE_WITH_FLAGS
    assert by_step[StepName.SCRIPT].count == 1
    assert by_step[StepName.VIDEO].kind is StepKind.DONE_WITH_FLAGS
    assert by_step[StepName.VIDEO].count == 2
    assert by_step[StepName.REVIEW].count == 1
    assert by_step[StepName.PICTURES].count == 0


def test_b138_a_review_without_a_record_is_not_run_yet() -> None:
    """The reviewer is a required port of every page, so `not needed` needs no profile."""
    reel = Reel(EXPORT_PART)
    reel.make_until("video")

    assert kinds(reel.detail())[StepName.REVIEW] is StepKind.NOT_RUN


def test_b138_a_brief_changed_after_the_build_is_out_of_date() -> None:
    reel = finished_reel()
    reel.write("brief.md", brief_text_of("Changed words here.|A ship", SCENES[1]))

    detail = reel.detail()

    assert kinds(detail)[StepName.SCRIPT] is StepKind.OUT_OF_DATE
    assert kinds(detail)[StepName.VOICE] is StepKind.DONE
    assert "brief has changed" in detail.where
    assert detail.next_step.command == MAKE


def test_b138_a_video_older_than_its_voice_is_out_of_date_and_asks_for_a_make() -> None:
    """D16: the voice was cut from the take after the video was made."""
    reel = finished_reel(take=False)
    reel.add(reel.voice(2, take=True))

    detail = reel.detail()

    assert kinds(detail)[StepName.VIDEO] is StepKind.OUT_OF_DATE
    assert kinds(detail)[StepName.SCRIPT] is StepKind.DONE
    assert detail.where == "Finished, but the video was made from an older voice."
    assert detail.next_step.command == MAKE
    assert "older voice" in detail.next_step.sentence
    assert detail.voice is VoiceLabel.DRAFT


def test_b138_a_video_made_from_the_current_voice_is_not_out_of_date() -> None:
    detail = finished_reel().detail()

    assert kinds(detail)[StepName.VIDEO] is StepKind.DONE


def test_b138_a_stopped_run_with_a_new_voice_is_not_finished_and_the_video_is_out_of_date() -> None:
    reel = Reel(EXPORT_PART + VOICE_TAKE_PART)
    reel.make_until("video", take=False)
    reel.add(reel.voice(1, take=True))

    detail = reel.detail()

    assert kinds(detail)[StepName.VIDEO] is StepKind.OUT_OF_DATE
    assert detail.where.startswith("Not finished")


def test_b138_a_brief_and_a_voice_both_changed_names_the_voice_first() -> None:
    reel = finished_reel()
    reel.add(reel.voice(1, take=False))
    reel.write("brief.md", brief_text_of("Changed words here.|A ship", SCENES[1]))

    detail = reel.detail()

    assert kinds(detail)[StepName.SCRIPT] is StepKind.OUT_OF_DATE
    assert kinds(detail)[StepName.VIDEO] is StepKind.OUT_OF_DATE
    assert "older voice" in detail.where
    assert detail.next_step.command == MAKE


def test_b138_an_unchanged_brief_is_not_out_of_date() -> None:
    assert kinds(finished_reel().detail())[StepName.SCRIPT] is StepKind.DONE


# --- the voice ---


def test_b138_a_finished_reel_with_a_real_take_is_labelled_so() -> None:
    assert finished_reel().detail().voice is VoiceLabel.REAL_TAKE


def test_b138_a_draft_voice_is_labelled_and_asks_for_the_take_file() -> None:
    detail = finished_reel(take=False).detail()

    assert detail.voice is VoiceLabel.DRAFT
    assert detail.voice.value == "DRAFT VOICE (never post)"
    assert detail.next_step.sentence.startswith("Save the voice take as input/voice.mp3")
    assert detail.next_step.command == MAKE
    assert "never be posted" in detail.where


def test_b138_a_draft_voice_with_the_take_file_already_there_says_so() -> None:
    reel = finished_reel(take=False)
    reel.write("input/voice.mp3", "sound")

    detail = reel.detail()

    assert "input/voice.mp3 is there" in detail.next_step.sentence
    assert detail.next_step.command == MAKE


def test_b138_one_draft_scene_makes_the_whole_reel_a_draft() -> None:
    reel = Reel(VOICE_TAKE_PART)
    reel.add(reel.voice(1, take=True), reel.voice(2, take=False))

    assert reel.detail().voice is VoiceLabel.DRAFT


def test_b138_no_label_while_no_scene_has_a_voice() -> None:
    assert Reel(VOICE_TAKE_PART).detail().voice is None


def test_b138_no_label_when_only_some_scenes_have_a_voice_from_the_take() -> None:
    reel = Reel(VOICE_TAKE_PART)
    reel.add(reel.voice(1, take=True))

    assert reel.detail().voice is None


def test_b138_a_page_without_a_voice_take_has_no_label_even_with_a_voice() -> None:
    reel = finished_reel(EXPORT_PART, take=False)

    assert reel.detail().voice is None


# --- after the build ---


def test_b138_a_finished_reel_without_a_post_file_asks_for_one() -> None:
    detail = finished_reel().detail()

    assert kinds(detail)[StepName.POST] is StepKind.NOT_RUN
    assert "post.toml" in detail.next_step.sentence
    assert detail.next_step.command is None


def test_b138_a_finished_reel_not_sent_is_exported_to_the_places_with_an_id() -> None:
    reel = finished_reel()
    reel.write("post.toml", POST)

    detail = reel.detail()

    assert kinds(detail)[StepName.POST] is StepKind.DONE
    assert kinds(detail)[StepName.SENT] is StepKind.NOT_RUN
    assert detail.next_step.command == "uv run reel export demo --youtube --facebook"


def test_b138_only_the_places_the_page_has_an_id_for_are_named() -> None:
    tail = EXPORT_PART.replace('facebook_page_id = "PG1"', 'facebook_page_id = ""')
    reel = finished_reel(tail)
    reel.write("post.toml", POST)

    assert reel.detail().next_step.command == "uv run reel export demo --youtube"


def test_b138_sent_to_one_of_two_places_names_the_other() -> None:
    reel = finished_reel()
    reel.write("post.toml", POST)
    reel.sent_to(Destination.YOUTUBE)

    detail = reel.detail()

    assert kinds(detail)[StepName.SENT] is StepKind.DONE
    assert detail.next_step.command == "uv run reel export demo --facebook"
    assert "sent to YouTube" in detail.where
    assert "youtube" not in detail.where


def test_b138_sent_to_both_places_points_to_the_insights() -> None:
    reel = finished_reel()
    reel.write("post.toml", POST)
    reel.sent_to(Destination.YOUTUBE, Destination.FACEBOOK)

    assert "sent to YouTube, Facebook" in reel.detail().where

    assert reel.detail().next_step.command == "uv run reel insights demo"


def test_b138_a_record_of_an_older_build_is_not_a_send_of_this_one() -> None:
    reel = finished_reel()
    reel.write("post.toml", POST)
    reel.sent_to(Destination.YOUTUBE, Destination.FACEBOOK, build="output/demo-0.mp4")

    detail = reel.detail()

    assert kinds(detail)[StepName.SENT] is StepKind.NOT_RUN
    assert detail.next_step.command == "uv run reel export demo --youtube --facebook"


def test_b138_a_page_without_export_ends_at_finished() -> None:
    detail = finished_reel(VOICE_TAKE_PART).detail()

    assert kinds(detail)[StepName.POST] is StepKind.NOT_NEEDED
    assert kinds(detail)[StepName.SENT] is StepKind.NOT_NEEDED
    assert detail.next_step.command is None
    assert "finished" in detail.next_step.sentence


def test_b138_a_page_naming_no_channel_cannot_send() -> None:
    tail = EXPORT_PART.replace('youtube_channel_id = "UC1"', "").replace(
        'facebook_page_id = "PG1"', ""
    )
    reel = finished_reel(tail)
    reel.write("post.toml", POST)

    detail = reel.detail()

    assert detail.next_step.command is None
    assert "no channel" in detail.next_step.sentence


# --- files that cannot be read (B140) ---


@pytest.mark.parametrize("stage", ["finished", "out_of_date", "stopped"])
def test_b140_a_profile_that_cannot_be_read_is_told_and_the_rest_is_shown(stage: str) -> None:
    reel = finished_reel()
    if stage == "out_of_date":
        reel.write("brief.md", brief_text_of("Changed words here.|A ship", SCENES[1]))
    if stage == "stopped":
        reel = Reel(EXPORT_PART + VOICE_TAKE_PART)
        reel.make_until("voice")
    reel.files.files[ROOT / "profiles" / "sample" / "settings.toml"] = b"not = [valid"

    detail = reel.detail()

    assert detail.profile_problems
    assert detail.voice is None
    assert kinds(detail)[StepName.REVIEW] is StepKind.NOT_NEEDED
    assert kinds(detail)[StepName.POST] is StepKind.NOT_NEEDED
    assert kinds(detail)[StepName.SENT] is StepKind.NOT_NEEDED
    assert kinds(detail)[StepName.VOICE] is StepKind.DONE
    assert detail.title == "T"
    assert "finished" not in detail.where.lower().replace("not finished", "")
    assert detail.next_step.sentence.startswith("Fix the page's profile")
    assert detail.next_step.command == "uv run reel check videos/demo/brief.md"


def test_b140_the_value_carries_the_pages_language_or_none() -> None:
    reel = finished_reel()
    assert reel.detail().language == "en"
    reel.files.files[ROOT / "profiles" / "sample" / "settings.toml"] = b"not = [valid"

    assert reel.detail().language is None


def test_b140_a_missing_profile_is_told() -> None:
    reel = finished_reel()
    for path in list(reel.files.files):
        if "profiles" in path.parts:
            del reel.files.files[path]

    assert "does not exist" in reel.detail().profile_problems[0]


def test_b140_a_brief_that_cannot_be_read_is_told_and_the_job_still_shows() -> None:
    reel = finished_reel()
    reel.write("brief.md", "not a brief")

    detail = reel.detail()

    assert detail.script_problems
    assert kinds(detail)[StepName.SCRIPT] is StepKind.DONE
    assert kinds(detail)[StepName.VIDEO] is StepKind.DONE
    assert detail.voice is VoiceLabel.REAL_TAKE


def test_b140_a_missing_brief_is_told_too() -> None:
    reel = finished_reel()
    del reel.files.files[FOLDER / "brief.md"]
    # The fake lists a video folder only while some file is in it.
    reel.files.files[FOLDER / "other.txt"] = b"x"

    assert reel.detail().script_problems


def test_b140_a_reel_never_built_with_an_unreadable_brief_is_still_a_page() -> None:
    reel = Reel()
    reel.write("brief.md", "not a brief")
    reel.store = FakeJobStore()

    detail = collect_reel_detail("demo", reel.files, reel.store, FakeClock(NOW))

    assert detail.script_problems
    assert detail.title == ""
    assert detail.next_step.command == MAKE


def test_b140_a_broken_job_file_stops() -> None:
    reel = Reel()
    reel.store.texts[FOLDER] = "{not a job"

    with pytest.raises(UnknownError):
        collect_reel_detail("demo", reel.files, reel.store, FakeClock(NOW))


def test_b140_a_broken_post_file_is_told_and_the_rest_is_shown() -> None:
    reel = finished_reel()
    reel.write("post.toml", "title = [broken")

    detail = reel.detail()

    assert detail.post_problems
    assert detail.post_problems[0].startswith("post.toml")
    assert kinds(detail)[StepName.POST] is StepKind.NOT_RUN
    assert kinds(detail)[StepName.VIDEO] is StepKind.DONE
    assert detail.next_step.sentence.startswith("Fix post.toml")
    assert detail.next_step.command == "uv run reel check videos/demo/brief.md"


def test_b140_a_post_file_that_is_not_text_is_told_as_reel_check_tells_it() -> None:
    reel = finished_reel()
    reel.files.files[FOLDER / "post.toml"] = b"\xff\xfe"

    detail = reel.detail()

    assert detail.post_problems == ("post.toml cannot be read as text: fix it",)
    assert kinds(detail)[StepName.POST] is StepKind.NOT_RUN


def test_b140_a_broken_exports_file_is_told_and_the_rest_is_shown() -> None:
    reel = finished_reel()
    reel.write("post.toml", POST)
    reel.write("exports.json", "[{broken")

    detail = reel.detail()

    assert any("exports.json" in problem for problem in detail.post_problems)
    assert kinds(detail)[StepName.POST] is StepKind.DONE
    assert kinds(detail)[StepName.SENT] is StepKind.NOT_RUN
    assert detail.next_step.sentence.startswith("Fix exports.json")
    assert detail.next_step.command is None


def test_b138_no_such_video_is_a_clear_error() -> None:
    reel = Reel()

    with pytest.raises(BriefWrongError, match="no video folder videos/nope"):
        collect_reel_detail("nope", reel.files, reel.store, FakeClock(NOW))


def test_b138_bangla_title_passes_through_untouched() -> None:
    reel = Reel()
    reel.brief_text = reel.brief_text.replace('title = "T"', 'title = "কফির গল্প"')
    reel.write("brief.md", reel.brief_text)
    reel.job = Job(brief=read_brief(reel.brief_text))

    assert reel.detail().title == "কফির গল্প"
