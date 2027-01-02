"""`reel insights`: the rows, the kept numbers and the exit codes (B130, B131, B132). No network."""

import json
from collections.abc import Mapping, Sequence
from datetime import timedelta
from pathlib import Path

import pytest
from insights_parts import BUILD, FACEBOOK, REEL_SECONDS, YOUTUBE, Setup, public

from reelfactory.adapters.fakes import FakeInsights
from reelfactory.application.insights import stopped_outcome
from reelfactory.application.insights_table import share_of_reel
from reelfactory.domain.errors import TemporaryError, UnknownError
from reelfactory.domain.exit_codes import ExitCode
from reelfactory.domain.export import Account
from reelfactory.domain.insights import VideoNumbers, VideoReading, VideoState

NO_LOGIN_PART = "\n[export]\nai_label = true\nmade_for_kids = false\nyoutube_category = 27\n"


class ShortAnswerInsights(FakeInsights):
    """A place that leaves the first id it was asked about out of its answer."""

    def read_numbers(self, video_ids: Sequence[str]) -> Mapping[str, VideoReading]:
        answers = super().read_numbers(video_ids)
        return {video_id: answers[video_id] for video_id in video_ids[1:]}


def cells_of(message: str) -> list[list[str]]:
    return [line.split() for line in message.splitlines()]


def row_of(message: str, place: str) -> list[str]:
    return next(cells for cells in cells_of(message) if place in cells[:2])


# --- B130: only our ids, one row per place, a missing number is missing ---


def test_b130_only_the_exported_ids_are_asked(tmp_path: Path) -> None:
    setup = Setup(tmp_path)
    setup.add_reel("other", [])  # never exported: its folder is not asked about

    setup.run()

    assert setup.places[YOUTUBE].asked == [("yt1",)]
    assert setup.places[FACEBOOK].asked == [("fb1",)]


def test_b130_a_place_with_no_record_is_not_asked_at_all(tmp_path: Path) -> None:
    setup = Setup(tmp_path)
    setup.write_exports("demo", [(YOUTUBE, "yt1")])

    setup.run()

    assert setup.places[FACEBOOK].asked == []


def test_b130_each_place_has_its_own_row_and_there_is_no_total(tmp_path: Path) -> None:
    setup = Setup(tmp_path)
    setup.places[YOUTUBE].readings["yt1"] = public(views=10)
    setup.places[FACEBOOK].readings["fb1"] = public(views=5)

    message = setup.run().message

    assert row_of(message, "youtube")[3] == "10"
    assert row_of(message, "facebook")[3] == "5"
    assert len(cells_of(message)) == 3  # the header and two rows, no total


def test_b130_a_missing_number_is_a_dash_and_a_real_zero_is_zero(tmp_path: Path) -> None:
    setup = Setup(tmp_path)
    setup.places[YOUTUBE].readings["yt1"] = public(views=0, likes=2)

    row = row_of(setup.run().message, "youtube")

    assert row[3] == "0"  # views
    assert row[4] == "-"  # average watch time
    assert row[5] == "-"  # share of the reel
    assert row[6] == "2"  # likes
    assert row[7:] == ["-", "-", "-"]  # comments, shares, new followers


def test_b130_the_share_of_the_reel_is_worked_out_and_may_pass_100(tmp_path: Path) -> None:
    setup = Setup(tmp_path)
    setup.places[YOUTUBE].readings["yt1"] = public(average_watch_seconds=REEL_SECONDS / 2)
    setup.places[FACEBOOK].readings["fb1"] = public(average_watch_seconds=REEL_SECONDS * 1.5)

    message = setup.run().message

    assert row_of(message, "youtube")[4:6] == ["10.0", "50%"]
    assert row_of(message, "facebook")[4:6] == ["30.0", "150%"]


def test_b130_the_share_is_missing_when_the_build_file_is_gone(tmp_path: Path) -> None:
    setup = Setup(tmp_path)
    setup.places[YOUTUBE].readings["yt1"] = public(average_watch_seconds=4)
    del setup.files.files[setup.folder("demo") / BUILD]

    row = row_of(setup.run().message, "youtube")

    assert row[4:6] == ["4.0", "-"]


def test_b130_a_reel_sent_twice_gives_a_row_for_each_video_id(tmp_path: Path) -> None:
    setup = Setup(tmp_path)
    setup.write_exports("demo", [(YOUTUBE, "yt1"), (YOUTUBE, "yt2")])
    setup.places[YOUTUBE].readings["yt1"] = public(views=1)
    setup.places[YOUTUBE].readings["yt2"] = public(views=2)

    message = setup.run().message

    assert [cells[3] for cells in cells_of(message)[1:]] == ["1", "2"]
    assert setup.places[YOUTUBE].asked == [("yt1", "yt2")]


def test_b130_rows_follow_the_reels_in_order(tmp_path: Path) -> None:
    setup = Setup(tmp_path)
    setup.add_reel("alpha", [(YOUTUBE, "ya")])
    setup.places[YOUTUBE].readings["ya"] = public(views=9)

    message = setup.run().message

    assert [cells[0] for cells in cells_of(message)[1:]] == ["alpha", "demo", "demo"]


def test_b130_the_rows_are_lined_up_under_a_header(tmp_path: Path) -> None:
    lines = Setup(tmp_path).run().message.splitlines()

    assert lines[0].startswith("reel")
    assert {line.index("youtube") for line in lines[1:] if "youtube" in line} == {
        lines[0].index("place")
    }


def test_b130_one_reel_asked_for_shows_only_that_reel(tmp_path: Path) -> None:
    setup = Setup(tmp_path)
    setup.add_reel("alpha", [(YOUTUBE, "ya")])

    message = setup.run("alpha").message

    assert [cells[0] for cells in cells_of(message)[1:]] == ["alpha"]
    assert setup.places[YOUTUBE].asked == [("ya",)]
    assert setup.places[FACEBOOK].asked == []


def test_b132_nothing_exported_says_so_and_asks_no_place(tmp_path: Path) -> None:
    setup = Setup(tmp_path)
    del setup.files.files[setup.folder("demo") / "exports.json"]

    outcome = setup.run()

    assert outcome.exit_code is ExitCode.BUILT_CLEAN
    assert "Nothing was exported" in outcome.message
    assert setup.places[YOUTUBE].asked == []
    assert setup.places[FACEBOOK].asked == []


def test_b132_a_reel_that_was_not_exported_says_so_and_exits_0(tmp_path: Path) -> None:
    setup = Setup(tmp_path)
    setup.add_reel("other", [])

    outcome = setup.run("other")

    assert outcome.exit_code is ExitCode.BUILT_CLEAN
    assert "other was not exported" in outcome.message
    assert setup.places[YOUTUBE].asked == []


def test_b132_all_read_is_exit_0(tmp_path: Path) -> None:
    assert Setup(tmp_path).run().exit_code is ExitCode.BUILT_CLEAN


# --- B131: kept ---


def test_b131_the_numbers_are_kept_one_entry_per_place_video_and_day(tmp_path: Path) -> None:
    setup = Setup(tmp_path)
    setup.places[YOUTUBE].readings["yt1"] = public(views=10)

    setup.run()

    entries = {(entry["place"], entry["video_id"]): entry for entry in setup.kept()}
    assert set(entries) == {("youtube", "yt1"), ("facebook", "fb1")}
    youtube = entries[("youtube", "yt1")]
    assert youtube["day"] == setup.clock.now().astimezone().date().isoformat()
    assert youtube["state"] == "public"
    assert youtube["numbers"] == {
        "views": 10,
        "average_watch_seconds": None,
        "likes": None,
        "comments": None,
        "shares": None,
        "new_followers": None,
    }


def test_b131_a_second_run_on_one_day_replaces_the_entry(tmp_path: Path) -> None:
    setup = Setup(tmp_path)
    setup.places[YOUTUBE].readings["yt1"] = public(views=10)
    setup.run()
    setup.places[YOUTUBE].readings["yt1"] = public(views=12)
    setup.clock.wait_until(setup.clock.now() + timedelta(minutes=5))

    setup.run()

    youtube = [entry for entry in setup.kept() if entry["place"] == "youtube"]
    assert len(youtube) == 1
    numbers = youtube[0]["numbers"]
    assert isinstance(numbers, dict)
    assert numbers["views"] == 12


def test_b131_a_run_on_another_day_adds_an_entry(tmp_path: Path) -> None:
    setup = Setup(tmp_path)
    setup.run()
    setup.clock.wait_until(setup.clock.now() + timedelta(days=2))

    setup.run()

    youtube_days = {entry["day"] for entry in setup.kept() if entry["place"] == "youtube"}
    assert len(youtube_days) == 2


def test_b131_a_deleted_youtube_video_loses_its_kept_youtube_numbers(tmp_path: Path) -> None:
    setup = Setup(tmp_path)
    setup.run()
    setup.clock.wait_until(setup.clock.now() + timedelta(days=1))
    setup.run()
    setup.places[YOUTUBE].readings["yt1"] = VideoReading(state=VideoState.DELETED)
    setup.clock.wait_until(setup.clock.now() + timedelta(days=1))

    outcome = setup.run()

    kept = setup.kept()
    assert [entry for entry in kept if entry["place"] == "youtube"] == []
    assert len([entry for entry in kept if entry["place"] == "facebook"]) == 3
    assert "deleted" in row_of(outcome.message, "youtube")


def test_b131_a_deleted_facebook_video_keeps_its_entries_and_adds_a_deleted_one(
    tmp_path: Path,
) -> None:
    setup = Setup(tmp_path)
    setup.run()
    setup.places[FACEBOOK].readings["fb1"] = VideoReading(state=VideoState.DELETED)
    setup.clock.wait_until(setup.clock.now() + timedelta(days=1))

    setup.run()

    facebook = [entry for entry in setup.kept() if entry["place"] == "facebook"]
    assert [entry["state"] for entry in facebook] == ["public", "deleted"]


def test_b131_a_failed_place_changes_nothing_of_its_entries(tmp_path: Path) -> None:
    setup = Setup(tmp_path)
    setup.run()
    setup.places[YOUTUBE].readings["yt1"] = VideoReading(state=VideoState.DELETED)
    setup.places[YOUTUBE].read_fails_with = TemporaryError("lost connection")
    setup.clock.wait_until(setup.clock.now() + timedelta(days=1))

    setup.run()

    kept = setup.kept()
    assert len([entry for entry in kept if entry["place"] == "youtube"]) == 1  # not removed
    assert len([entry for entry in kept if entry["place"] == "facebook"]) == 2  # still read


def test_b131_an_ended_login_removes_nothing_and_writes_nothing(tmp_path: Path) -> None:
    setup = Setup(tmp_path)
    setup.write_exports("demo", [(YOUTUBE, "yt1")])
    setup.run()
    path = setup.folder("demo") / "insights.json"
    before = setup.files.files[path]
    setup.places[YOUTUBE].account = None

    outcome = setup.run()

    assert outcome.exit_code is ExitCode.STOPPED_BY_ERROR
    assert setup.files.files[path] == before


def test_b131_an_unreadable_insights_file_stops_and_is_never_written_over(
    tmp_path: Path,
) -> None:
    setup = Setup(tmp_path)
    path = setup.folder("demo") / "insights.json"
    setup.files.files[path] = b"{ not json"

    outcome = setup.run()

    assert outcome.exit_code is ExitCode.BRIEF_WRONG
    assert "demo/insights.json cannot be read" in outcome.message
    assert setup.files.files[path] == b"{ not json"
    assert setup.places[YOUTUBE].asked == []


# --- B132: the files first, then each place alone ---


def test_b132_a_reel_id_that_is_not_there_is_exit_2_and_no_place_is_asked(tmp_path: Path) -> None:
    setup = Setup(tmp_path)

    outcome = setup.run("missing")

    assert outcome.exit_code is ExitCode.BRIEF_WRONG
    assert "videos/missing/" in outcome.message
    assert setup.places[YOUTUBE].asked == []


def test_b132_an_unreadable_exports_file_is_exit_2(tmp_path: Path) -> None:
    setup = Setup(tmp_path)
    setup.files.files[setup.folder("demo") / "exports.json"] = b"[{}]"

    outcome = setup.run()

    assert outcome.exit_code is ExitCode.BRIEF_WRONG
    assert "demo/exports.json cannot be read" in outcome.message
    assert setup.places[FACEBOOK].asked == []


def test_b132_a_page_without_an_export_part_is_exit_2(tmp_path: Path) -> None:
    setup = Setup(tmp_path, settings_tail="")

    outcome = setup.run()

    assert outcome.exit_code is ExitCode.BRIEF_WRONG
    assert "no [export] part" in outcome.message
    assert setup.places[YOUTUBE].asked == []


def test_b132_an_empty_id_for_a_place_sent_to_is_exit_2_naming_that_place(tmp_path: Path) -> None:
    setup = Setup(tmp_path, settings_tail=NO_LOGIN_PART)

    outcome = setup.run()

    assert outcome.exit_code is ExitCode.BRIEF_WRONG
    assert "names no youtube id" in outcome.message
    assert "names no facebook id" in outcome.message
    assert "reel connect --facebook" in outcome.message


def test_b132_every_file_problem_is_named_in_one_go(tmp_path: Path) -> None:
    setup = Setup(tmp_path)
    setup.add_reel("alpha", [(YOUTUBE, "ya")])
    setup.files.files[setup.folder("demo") / "exports.json"] = b"nonsense"
    setup.files.files[setup.folder("alpha") / "insights.json"] = b"nonsense"

    message = setup.run().message

    assert "demo/exports.json" in message
    assert "alpha/insights.json" in message


def test_b132_a_place_that_fails_does_not_stop_the_other(tmp_path: Path) -> None:
    setup = Setup(tmp_path)
    setup.places[YOUTUBE].read_fails_with = TemporaryError("the connection was lost")
    setup.places[FACEBOOK].readings["fb1"] = public(views=5)

    outcome = setup.run()

    assert outcome.exit_code is ExitCode.STOPPED_BY_ERROR
    assert "youtube: not read: the connection was lost" in outcome.message
    assert row_of(outcome.message, "facebook")[3] == "5"
    assert [entry["place"] for entry in setup.kept()] == ["facebook"]


def test_b132_no_login_stops_only_that_place_and_gives_its_hint(tmp_path: Path) -> None:
    setup = Setup(tmp_path)
    setup.places[FACEBOOK].account = None

    outcome = setup.run()

    assert outcome.exit_code is ExitCode.STOPPED_BY_ERROR
    assert "facebook: not read: nobody is logged in" in outcome.message
    assert "run `reel connect` first" in outcome.message
    assert "youtube" in row_of(outcome.message, "youtube")
    assert setup.places[FACEBOOK].asked == []


def test_b132_a_login_for_another_channel_is_refused_and_not_read(tmp_path: Path) -> None:
    setup = Setup(tmp_path)
    setup.places[YOUTUBE].account = Account(id="UC-OTHER", name="Someone")

    outcome = setup.run()

    assert outcome.exit_code is ExitCode.STOPPED_BY_ERROR
    assert "the youtube login belongs to Someone (UC-OTHER)" in outcome.message
    assert "reel connect --youtube" in outcome.message
    assert setup.places[YOUTUBE].asked == []
    assert setup.places[FACEBOOK].asked == [("fb1",)]


def test_b132_a_failure_wins_over_nothing_wrong(tmp_path: Path) -> None:
    setup = Setup(tmp_path)
    setup.places[YOUTUBE].account = None
    setup.places[FACEBOOK].account = None

    outcome = setup.run()

    assert outcome.exit_code is ExitCode.STOPPED_BY_ERROR
    assert "youtube: not read" in outcome.message
    assert "facebook: not read" in outcome.message


def test_b132_an_unreadable_file_never_says_to_take_it_away(tmp_path: Path) -> None:
    setup = Setup(tmp_path)
    setup.files.files[setup.folder("demo") / "exports.json"] = b"nonsense"
    setup.files.files[setup.folder("demo") / "insights.json"] = b"nonsense"

    message = setup.run().message

    assert "take it away" not in message
    assert "demo/exports.json cannot be read: fix it" in message


def test_b132_an_exports_file_that_is_not_utf8_is_exit_2_and_left_alone(tmp_path: Path) -> None:
    setup = Setup(tmp_path)
    path = setup.folder("demo") / "exports.json"
    setup.files.files[path] = b"\xff\xfe"

    outcome = setup.run()

    assert outcome.exit_code is ExitCode.BRIEF_WRONG
    assert "demo/exports.json cannot be read" in outcome.message
    assert setup.files.files[path] == b"\xff\xfe"


def test_b131_an_insights_file_that_is_not_utf8_is_never_written_over(tmp_path: Path) -> None:
    setup = Setup(tmp_path)
    path = setup.folder("demo") / "insights.json"
    setup.files.files[path] = b"\xff\xfe"

    outcome = setup.run()

    assert outcome.exit_code is ExitCode.BRIEF_WRONG
    assert setup.files.files[path] == b"\xff\xfe"
    assert setup.places[YOUTUBE].asked == []


def test_b132_an_exported_reel_without_a_job_is_exit_2_and_no_place_is_asked(
    tmp_path: Path,
) -> None:
    setup = Setup(tmp_path)
    del setup.store.texts[setup.folder("demo")]

    outcome = setup.run()

    assert outcome.exit_code is ExitCode.BRIEF_WRONG
    assert "demo has no job" in outcome.message
    assert setup.places[YOUTUBE].asked == []


def test_b132_an_exported_reel_with_a_broken_job_is_exit_2_and_no_place_is_asked(
    tmp_path: Path,
) -> None:
    setup = Setup(tmp_path)
    setup.store.texts[setup.folder("demo")] = "not a job"

    outcome = setup.run()

    assert outcome.exit_code is ExitCode.BRIEF_WRONG
    assert "demo: its job cannot be read" in outcome.message
    assert setup.places[FACEBOOK].asked == []


def test_b132_a_page_whose_profile_is_missing_is_exit_2_and_no_place_is_asked(
    tmp_path: Path,
) -> None:
    setup = Setup(tmp_path)
    for path in [path for path in setup.files.files if "profiles" in path.parts]:
        del setup.files.files[path]

    outcome = setup.run()

    assert outcome.exit_code is ExitCode.BRIEF_WRONG
    assert "does not exist" in outcome.message
    assert setup.places[YOUTUBE].asked == []


def test_b131_a_short_answer_is_not_a_reading_and_changes_nothing(tmp_path: Path) -> None:
    setup = Setup(tmp_path)
    setup.run()
    before = setup.kept()
    setup.places[YOUTUBE] = ShortAnswerInsights(
        Account(id="UC1", name="Coffee"), {"yt1": public(views=99)}
    )
    setup.clock.wait_until(setup.clock.now() + timedelta(days=1))

    outcome = setup.run()

    assert outcome.exit_code is ExitCode.STOPPED_BY_ERROR
    assert "youtube: not read: youtube gave no answer for yt1" in outcome.message
    assert [e for e in setup.kept() if e["place"] == "youtube"] == [
        e for e in before if e["place"] == "youtube"
    ]


def test_b130_a_build_sent_to_both_places_is_measured_once(tmp_path: Path) -> None:
    setup = Setup(tmp_path)
    setup.places[YOUTUBE].readings["yt1"] = public(average_watch_seconds=5)
    setup.places[FACEBOOK].readings["fb1"] = public(average_watch_seconds=5)

    setup.run()

    assert [call.method for call in setup.inspector.calls] == ["measure"]


def test_b132_an_error_of_the_inspector_stops_before_any_place_is_asked(tmp_path: Path) -> None:
    setup = Setup(tmp_path)
    setup.inspector.fail_next(TemporaryError("ffprobe is busy"))

    with pytest.raises(TemporaryError):
        setup.run()

    assert setup.places[YOUTUBE].asked == []
    assert setup.places[FACEBOOK].asked == []
    assert setup.kept() == []


@pytest.mark.parametrize("reel_seconds", [0.0, -1.0])
def test_b130_a_reel_of_no_length_has_no_share(reel_seconds: float) -> None:
    assert share_of_reel(5.0, reel_seconds) is None


def test_b132_a_stopping_error_is_one_line_with_exit_3() -> None:
    outcome = stopped_outcome(UnknownError("ffmpeg could not read the video"))

    assert outcome.exit_code is ExitCode.STOPPED_BY_ERROR
    assert outcome.message.startswith("Insights stopped:")
    assert "ffmpeg could not read the video" in outcome.message
    assert "\n" not in outcome.message


# --- a record found on the channel (B145) ---


def found_exports(setup: Setup) -> None:
    record = {
        "destination": "youtube",
        "found_at": "2027-01-02T10:00:00+00:00",
        "video_id": "yt1",
        "link": "https://example.com/yt1",
    }
    setup.files.files[setup.folder("demo") / "exports.json"] = json.dumps([record]).encode()


def test_b145_a_found_record_has_its_numbers_read_and_kept_and_its_share_missing(
    tmp_path: Path,
) -> None:
    setup = Setup(tmp_path)
    found_exports(setup)
    setup.places[YOUTUBE].readings["yt1"] = VideoReading(
        state=VideoState.PUBLIC,
        numbers=VideoNumbers(views=9, average_watch_seconds=10.0),
    )

    message = setup.run().message

    assert setup.places[YOUTUBE].asked == [("yt1",)]
    assert '"views": 9' in json.dumps(setup.kept())
    row = row_of(message, "youtube")
    assert row[3] == "9"
    assert row[5] == "-"  # the share column: no build is known
    assert setup.inspector.calls == []
