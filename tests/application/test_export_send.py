"""Sending a checked plan: each place alone, the record, the exit codes, the end message (B122)."""

import json
from datetime import datetime, timedelta

import pytest
from test_export_check import BUILD, FACEBOOK, FOLDER, NOW, PICTURE, YOUTUBE, Setup, local_text

from reelfactory.adapters.fakes import FakeChannel, FakeProgress
from reelfactory.application.export_send import refusal_outcome, send_plan, stopped_outcome
from reelfactory.application.outcome import RunOutcome
from reelfactory.domain.errors import BriefWrongError, ToolNotReadyError, UnknownError
from reelfactory.domain.exit_codes import ExitCode
from reelfactory.domain.post import Destination

EXPORTS = FOLDER / "exports.json"


def export(
    setup: Setup,
    places: tuple[Destination, ...] = (FACEBOOK, YOUTUBE),
    at: str | None = None,
    again: bool = False,
    opened: list[str] | None = None,
    progress: FakeProgress | None = None,
) -> RunOutcome:
    plan = setup.check(places, at, again)
    links = [] if opened is None else opened
    progress = progress or FakeProgress()
    return send_plan(plan, setup.channels, setup.files, setup.clock, progress, links.append)


def fake_for(setup: Setup, place: Destination) -> FakeChannel:
    channel = setup.channels[place]
    assert isinstance(channel, FakeChannel)
    return channel


def records_of(setup: Setup) -> list[dict[str, object]]:
    return json.loads(setup.files.files[EXPORTS])


def test_b122_one_place_arrives_as_a_draft_with_its_link_and_a_record() -> None:
    setup = Setup()

    outcome = export(setup, (YOUTUBE,))

    assert outcome.exit_code is ExitCode.BUILT_CLEAN
    assert "youtube: a draft: https://fake.example/video/1" in outcome.message
    [record] = records_of(setup)
    assert record["destination"] == "youtube"
    assert record["build"] == BUILD
    assert record["scheduled_for"] is None
    assert record["video_id"] == "fake-1"  # B129
    assert record["link"] == "https://fake.example/video/1"
    assert record["sent_at"] == "2026-12-28T12:00:00Z"
    assert len(fake_for(setup, YOUTUBE).sent) == 1


def test_b122_the_message_has_the_reminders_and_the_first_comment() -> None:
    outcome = export(Setup())

    assert "Before posting:\n- Turn on the AI label." in outcome.message
    assert "First comment, to paste by hand and pin:\nA comment" in outcome.message


def test_b122_a_scheduled_send_says_the_time_and_records_it() -> None:
    setup = Setup()
    at = NOW + timedelta(days=3)

    outcome = export(setup, (FACEBOOK,), local_text(at))

    assert f"scheduled for {local_text(at)}" in outcome.message
    scheduled_for = records_of(setup)[0]["scheduled_for"]
    assert isinstance(scheduled_for, str)
    assert datetime.fromisoformat(scheduled_for) == at


def test_b122_with_both_places_each_arrives_and_is_recorded() -> None:
    setup = Setup()

    outcome = export(setup)

    assert outcome.exit_code is ExitCode.BUILT_CLEAN
    assert [record["destination"] for record in records_of(setup)] == ["facebook", "youtube"]


def test_b122_one_place_failing_does_not_stop_the_other_and_exits_3() -> None:
    setup = Setup()
    failing = FakeChannel(fake_for(setup, FACEBOOK).account)
    failing.send_fails_with = ToolNotReadyError("the token ended", "run `reel connect` again")
    setup.channels[FACEBOOK] = failing

    outcome = export(setup)

    assert outcome.exit_code is ExitCode.STOPPED_BY_ERROR
    assert "facebook: did not arrive: the token ended (run `reel connect` again)" in outcome.message
    assert "youtube: a draft: https://fake.example/video/1" in outcome.message
    assert [record["destination"] for record in records_of(setup)] == ["youtube"]
    assert "First comment" in outcome.message  # one arrived, so the reminders still show


def test_b122_nothing_arrived_gives_no_reminders() -> None:
    setup = Setup()
    for place in (FACEBOOK, YOUTUBE):
        fake_for(setup, place).send_fails_with = UnknownError("down")

    outcome = export(setup)

    assert outcome.exit_code is ExitCode.STOPPED_BY_ERROR
    assert "First comment" not in outcome.message
    assert EXPORTS not in setup.files.files


def test_b122_the_first_place_is_kept_in_the_record_when_the_second_fails() -> None:
    setup = Setup()
    fake_for(setup, YOUTUBE).send_fails_with = UnknownError("boom")

    export(setup)

    assert [record["destination"] for record in records_of(setup)] == ["facebook"]


def test_b122_the_same_build_is_refused_next_time_and_again_records_it_again() -> None:
    setup = Setup()
    export(setup, (YOUTUBE,))

    with pytest.raises(BriefWrongError, match="already sent"):
        setup.check((YOUTUBE,))
    export(setup, (YOUTUBE,), again=True)

    assert len(records_of(setup)) == 2


def test_b122_a_failure_text_ending_in_a_full_stop_gets_no_second_one() -> None:
    setup = Setup()
    fake_for(setup, YOUTUBE).send_fails_with = UnknownError("it broke.")

    outcome = export(setup, (YOUTUBE,))

    assert "youtube: did not arrive: it broke." in outcome.message
    assert "it broke.." not in outcome.message


@pytest.mark.parametrize(
    ("leave_out", "missing"),
    [("reminders", "Before posting:"), ("first_comment", "First comment")],
)
def test_b122_a_post_without_reminders_or_first_comment_leaves_that_part_out(
    leave_out: str, missing: str
) -> None:
    setup = Setup()
    path = FOLDER / "post.toml"
    lines = setup.files.files[path].decode().splitlines()
    kept = [line for line in lines if not line.startswith(leave_out)]
    setup.files.files[path] = "\n".join(kept).encode()

    outcome = export(setup, (YOUTUBE,))

    assert outcome.exit_code is ExitCode.BUILT_CLEAN
    assert missing not in outcome.message


def test_b122_a_write_that_fails_is_reported_not_raised(monkeypatch: pytest.MonkeyPatch) -> None:
    setup = Setup()

    def refuse(*_args: object) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(setup.files, "write_text", refuse)

    outcome = export(setup, (YOUTUBE,))

    assert outcome.exit_code is ExitCode.STOPPED_BY_ERROR
    assert "record could not be written" in outcome.message
    assert "look at it before sending again" in outcome.message
    assert "https://fake.example/video/1" in outcome.message


def test_b136_both_videos_get_the_thumbnail_after_their_record_and_the_wait_is_said() -> None:
    setup = Setup()
    progress = FakeProgress()

    outcome = export(setup, progress=progress)

    assert outcome.exit_code is ExitCode.BUILT_CLEAN
    assert fake_for(setup, YOUTUBE).thumbnails == [("fake-1", FOLDER / PICTURE)]
    assert fake_for(setup, FACEBOOK).thumbnails == [("fake-1", FOLDER / PICTURE)]
    assert progress.lines == [
        "facebook: sending the video",
        "facebook: the video arrived; sending the thumbnail",
        "youtube: sending the video",
        "youtube: the video arrived; the thumbnail goes when YouTube has processed it "
        "(up to 10 minutes)",
    ]


def test_b137_a_facebook_thumbnail_that_fails_keeps_the_arrival_and_says_where_to_set_it() -> None:
    setup = Setup()
    fake_for(setup, FACEBOOK).thumbnail_fails_with = ToolNotReadyError("refused", "verify it")

    outcome = export(setup, (FACEBOOK,))

    assert outcome.exit_code is ExitCode.BUILT_WITH_THINGS_TO_LOOK_AT
    assert "facebook: a draft: https://fake.example/video/1" in outcome.message
    assert (
        "facebook: the thumbnail was not set: refused (verify it). "
        f"Set it by hand in Meta Business Suite: {FOLDER / PICTURE}"
    ) in outcome.message
    assert len(records_of(setup)) == 1


def test_b137_each_place_fails_its_thumbnail_alone() -> None:
    setup = Setup()
    fake_for(setup, FACEBOOK).thumbnail_fails_with = ToolNotReadyError("refused", "verify it")

    outcome = export(setup)

    assert outcome.exit_code is ExitCode.BUILT_WITH_THINGS_TO_LOOK_AT
    assert fake_for(setup, YOUTUBE).thumbnails == [("fake-1", FOLDER / PICTURE)]
    assert "youtube: the thumbnail was not set" not in outcome.message
    assert "facebook: the thumbnail was not set" in outcome.message
    assert len(records_of(setup)) == 2


def test_b137_the_facebook_thumbnail_goes_after_the_record_is_written(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    setup = Setup()

    def stopped_by_hand(*_args: object) -> None:
        raise KeyboardInterrupt

    monkeypatch.setattr(fake_for(setup, FACEBOOK), "set_thumbnail", stopped_by_hand)

    with pytest.raises(KeyboardInterrupt):
        export(setup, (FACEBOOK,))

    assert len(records_of(setup)) == 1


def test_b126_a_thumbnail_that_fails_keeps_the_arrival_and_exits_1() -> None:
    setup = Setup()
    fake_for(setup, YOUTUBE).thumbnail_fails_with = ToolNotReadyError("refused", "verify it")

    outcome = export(setup, (YOUTUBE,))

    assert outcome.exit_code is ExitCode.BUILT_WITH_THINGS_TO_LOOK_AT
    assert "youtube: a draft: https://fake.example/video/1" in outcome.message
    assert (
        "youtube: the thumbnail was not set: refused (verify it). "
        f"Set it by hand in YouTube Studio: {FOLDER / PICTURE}"
    ) in outcome.message
    assert len(records_of(setup)) == 1


def test_b126_the_record_is_written_before_the_thumbnail_is_waited_for(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    setup = Setup()

    def stopped_by_hand(*_args: object) -> None:
        raise KeyboardInterrupt

    monkeypatch.setattr(fake_for(setup, YOUTUBE), "set_thumbnail", stopped_by_hand)

    with pytest.raises(KeyboardInterrupt):
        export(setup, (YOUTUBE,))

    assert len(records_of(setup)) == 1


def test_b127_every_video_that_arrived_is_opened_and_a_failed_one_is_not() -> None:
    setup = Setup()
    fake_for(setup, FACEBOOK).send_fails_with = UnknownError("down")
    opened: list[str] = []

    export(setup, opened=opened)

    assert opened == ["https://fake.example/video/1"]


def test_b120_a_refusal_lists_every_problem_under_a_clear_heading() -> None:
    outcome = refusal_outcome(BriefWrongError(["one", "two"]))

    assert outcome.exit_code is ExitCode.BRIEF_WRONG
    assert outcome.message == "Nothing was sent:\n- one\n- two"


def test_b122_an_error_while_asking_the_login_stops_with_code_3() -> None:
    outcome = stopped_outcome(UnknownError("no connection"))

    assert outcome.exit_code is ExitCode.STOPPED_BY_ERROR
    assert outcome.message == "Nothing was sent: no connection"
