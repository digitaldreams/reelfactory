"""What `reel export` checks before it sends anything (B120, B121). No network, no real files."""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from factory_line import job_of
from sample_profile_files import sample_files

from reelfactory.adapters.fakes import FakeChannel, FakeClock, FakeJobStore, FakeProjectFiles
from reelfactory.application.export import ExportCheck
from reelfactory.application.made_from import digest_of_made_from, voice_key
from reelfactory.application.voice_take import TAKE_KEY
from reelfactory.domain.errors import BriefWrongError
from reelfactory.domain.export import Account, ExportPlan
from reelfactory.domain.job import Job, Station, StationRecord
from reelfactory.domain.post import Destination

ROOT = Path("/project")
FOLDER = ROOT / "videos" / "demo"
BUILD = "output/demo-1.mp4"
PICTURE = "pictures/scene-1-1.png"
NOW = datetime(2026, 12, 28, 12, 0, tzinfo=UTC)
YOUTUBE = Destination.YOUTUBE
FACEBOOK = Destination.FACEBOOK
BOTH = (FACEBOOK, YOUTUBE)  # the order of the Destination list, whatever order is asked

EXPORT_PART = """
[export]
ai_label = true
made_for_kids = false
youtube_channel_id = "UC1"
youtube_category = 27
facebook_page_id = "PG1"
"""
VOICE_TAKE_PART = """
[voice_take]
file = "input/voice.mp3"
quiet_level = 0.012
shortest_break_seconds = 0.6
length_tolerance = 0.3
kept_quiet_seconds = 0.15
"""
POST = """Before posting:
- Turn on the AI label.

## Facebook Reel

Text for Facebook.

## YouTube Short

**Title**

A title

**Description**

A description

**Tags**

one, two

## First comment (pin it, both places)

A comment
"""


def local_text(moment: datetime) -> str:
    """How a person writes a moment for `--at`: this Mac's time."""
    return f"{moment.astimezone():%Y-%m-%d %H:%M}"


class Setup:
    """A made-up project with one finished video, which a test then spoils in one way."""

    def __init__(self, settings_tail: str = EXPORT_PART) -> None:
        self.files = FakeProjectFiles(ROOT)
        self.store = FakeJobStore()
        self.clock = FakeClock(NOW)
        self.channels = {
            YOUTUBE: FakeChannel(Account(id="UC1", name="Coffee")),
            FACEBOOK: FakeChannel(Account(id="PG1", name="Coffee Page")),
        }
        for path, text in sample_files().items():
            if path == "settings.toml":
                text += settings_tail
            self.files.files[ROOT / "profiles" / "sample" / path] = text.encode()
        self.files.files[FOLDER / BUILD] = b"video"
        self.files.files[FOLDER / PICTURE] = b"picture"
        self.files.files[FOLDER / "post.md"] = POST.encode()
        self.save(self.finished_job())

    def finished_job(self, take: bool = True) -> Job:
        job = job_of("One two three.|A ship", "Four five.|A sea")
        voice_records = [self.voice_record(number, take) for number in (1, 2)]
        for record in voice_records:
            job = job.with_record(record)
        job = job.with_record(
            StationRecord(scene_number=1, station=Station.PICTURES, result=PICTURE, made_from={})
        )
        depends = {
            voice_key(number): digest_of_made_from(record.made_from)
            for number, record in zip((1, 2), voice_records, strict=True)
        }
        return job.with_record(
            StationRecord(station=Station.RENDER, result=BUILD, made_from=depends)
        )

    @staticmethod
    def voice_record(number: int, take: bool) -> StationRecord:
        made_from = {"scene.line": f"line {number}"}
        if take:
            made_from[TAKE_KEY] = "fingerprint"
        return StationRecord(
            scene_number=number,
            station=Station.VOICE,
            result=f"voice/{number}.wav",
            made_from=made_from,
        )

    def save(self, job: Job) -> None:
        self.store.save(FOLDER, job)

    def sent_before(self, destination: Destination, build: str = BUILD) -> None:
        record = {
            "destination": destination.value,
            "build": build,
            "sent_at": "2026-12-27T10:00:00+00:00",
            "scheduled_for": None,
            "link": "https://example.com/x",
        }
        self.files.files[FOLDER / "exports.json"] = json.dumps([record]).encode()

    def check(
        self,
        destinations: tuple[Destination, ...] = BOTH,
        at: str | None = None,
        again: bool = False,
        video_id: str = "demo",
    ) -> ExportPlan:
        checker = ExportCheck(self.files, self.store, self.clock, self.channels)
        return checker.check(video_id, destinations, at, again)


def problems_of(
    setup: Setup,
    destinations: tuple[Destination, ...] = BOTH,
    at: str | None = None,
    again: bool = False,
    video_id: str = "demo",
) -> str:
    with pytest.raises(BriefWrongError) as raised:
        setup.check(destinations, at, again, video_id)
    return "\n".join(raised.value.problems)


# --- the way through (B120) ---


def test_b120_a_finished_video_with_everything_right_is_a_draft_plan() -> None:
    plan = Setup().check()

    assert plan.video == FOLDER / BUILD
    assert plan.build == BUILD
    assert plan.destinations == BOTH
    assert plan.moment is None
    assert plan.is_draft()
    assert plan.post.facebook == "Text for Facebook."
    assert plan.post.first_comment == "A comment"
    assert plan.post.reminders == ("Turn on the AI label.",)


def test_b126_the_thumbnail_is_the_picture_of_the_first_scene() -> None:
    assert Setup().check((YOUTUBE,)).thumbnail == FOLDER / PICTURE


def test_b126_the_owners_own_thumbnail_wins() -> None:
    setup = Setup()
    setup.files.files[FOLDER / "input/thumbnail.png"] = b"own"

    assert setup.check((YOUTUBE,)).thumbnail == FOLDER / "input/thumbnail.png"


def test_b126_a_supplied_picture_is_found_where_assets_are() -> None:
    setup = Setup()
    del setup.files.files[FOLDER / PICTURE]
    supplied = ROOT / "shared" / PICTURE
    setup.files.files[supplied] = b"supplied"

    assert setup.check((YOUTUBE,)).thumbnail == supplied


def test_b126_no_picture_for_the_thumbnail_is_refused_and_says_where_to_save_one() -> None:
    setup = Setup()
    del setup.files.files[FOLDER / PICTURE]

    assert "save one as demo/input/thumbnail.png" in problems_of(setup, (YOUTUBE,))


def test_b126_facebook_alone_needs_no_thumbnail() -> None:
    setup = Setup()
    del setup.files.files[FOLDER / PICTURE]

    assert setup.check((FACEBOOK,)).thumbnail is None


def test_b120_a_time_ahead_is_kept_as_a_moment_in_this_macs_time() -> None:
    at = NOW + timedelta(days=3)

    plan = Setup().check(at=local_text(at))

    assert plan.moment == at.astimezone().replace(second=0, microsecond=0)
    assert plan.moment is not None
    assert plan.moment.tzinfo is not None


def test_b120_only_the_asked_place_is_looked_at() -> None:
    setup = Setup()
    setup.files.files[FOLDER / "post.md"] = POST.split("## YouTube Short")[0].encode()
    setup.channels[YOUTUBE].account = None

    plan = setup.check((FACEBOOK,))

    assert plan.destinations == (FACEBOOK,)


# --- the video ---


def test_b120_a_video_that_does_not_exist_is_refused() -> None:
    assert "no video folder" in problems_of(Setup(), video_id="nothing")


def test_b120_an_id_that_is_a_path_is_refused() -> None:
    setup = Setup()

    assert "plain name" in problems_of(setup, video_id="../demo")
    assert "plain name" in problems_of(setup, video_id="a/b")


def test_b120_a_video_without_a_job_says_make_first() -> None:
    setup = Setup()
    del setup.store.texts[FOLDER]

    assert "run `reel make` first" in problems_of(setup)


def test_b120_a_job_that_never_rendered_says_make_first() -> None:
    setup = Setup()
    setup.save(setup.finished_job().without_record(None, Station.RENDER))

    assert "run `reel make` first" in problems_of(setup)


def test_b120_a_video_file_that_is_gone_is_refused_naming_it() -> None:
    setup = Setup()
    del setup.files.files[FOLDER / BUILD]

    text = problems_of(setup)

    assert BUILD in text
    assert "run `reel make`" in text


# --- post.md ---


def test_b120_a_missing_post_md_is_refused() -> None:
    setup = Setup()
    del setup.files.files[FOLDER / "post.md"]

    assert "post.md" in problems_of(setup)


def test_b120_post_md_problems_join_the_list() -> None:
    setup = Setup()
    setup.files.files[FOLDER / "post.md"] = b"## Facebook Reel\n"

    text = problems_of(setup)

    assert "Facebook Reel" in text


# --- the page's export settings ---


def test_b120_a_page_without_an_export_part_cannot_export() -> None:
    assert "[export]" in problems_of(Setup(settings_tail=""))


def test_b120_an_empty_youtube_id_says_connect_first() -> None:
    setup = Setup(EXPORT_PART.replace('"UC1"', '""'))

    text = problems_of(setup, (YOUTUBE,))

    assert "run `reel connect --youtube` first" in text


def test_b120_an_empty_facebook_id_says_connect_first() -> None:
    setup = Setup(EXPORT_PART.replace('"PG1"', '""'))

    assert "run `reel connect --facebook` first" in problems_of(setup, (FACEBOOK,))


def test_b120_an_empty_id_of_a_place_not_asked_for_is_fine() -> None:
    setup = Setup(EXPORT_PART.replace('"PG1"', '""'))

    assert setup.check((YOUTUBE,)).destinations == (YOUTUBE,)


def test_b120_no_place_asked_is_refused() -> None:
    assert "--youtube" in problems_of(Setup(), ())


# --- the time ---


def test_b120_another_form_of_time_shows_the_form() -> None:
    text = problems_of(Setup(), at="5 January 2027")

    assert "YYYY-MM-DD HH:MM" in text


def test_b120_an_unpadded_time_is_another_form() -> None:
    assert "YYYY-MM-DD HH:MM" in problems_of(Setup(), at="2027-1-5 9:00")


def test_b120_a_time_in_the_past_is_refused() -> None:
    assert "in the past" in problems_of(Setup(), at=local_text(NOW - timedelta(days=1)))


def test_b120_a_time_sooner_than_15_minutes_is_refused() -> None:
    assert "15 minutes" in problems_of(Setup(), at=local_text(NOW + timedelta(minutes=10)))


def test_b120_a_time_15_minutes_ahead_is_enough() -> None:
    plan = Setup().check(at=local_text(NOW + timedelta(minutes=15)))

    assert plan.moment is not None


def test_b120_a_time_14_minutes_ahead_is_refused() -> None:
    assert "15 minutes" in problems_of(Setup(), at=local_text(NOW + timedelta(minutes=14)))


def test_b120_facebook_refuses_more_than_29_days_ahead() -> None:
    far = local_text(NOW + timedelta(days=30))

    assert "29 days" in problems_of(Setup(), (FACEBOOK,), at=far)


def test_b120_facebook_accepts_exactly_29_days_ahead() -> None:
    edge = local_text(NOW + timedelta(days=29))

    assert Setup().check((FACEBOOK,), at=edge).moment is not None


def test_b120_youtube_alone_may_schedule_further_than_29_days() -> None:
    far = local_text(NOW + timedelta(days=60))

    assert Setup().check((YOUTUBE,), at=far).moment is not None


def test_b120_the_time_is_read_from_the_clock_port() -> None:
    setup = Setup()
    at = local_text(NOW + timedelta(hours=1))
    setup.clock.wait_until(NOW + timedelta(hours=2))

    assert "in the past" in problems_of(setup, at=at)


# --- already sent ---


def test_b120_the_same_build_sent_to_the_same_place_is_refused() -> None:
    setup = Setup()
    setup.sent_before(YOUTUBE)

    text = problems_of(setup)

    assert "already sent to youtube" in text
    assert "--again" in text


def test_b120_again_allows_a_second_send() -> None:
    setup = Setup()
    setup.sent_before(YOUTUBE)

    assert setup.check(again=True).destinations == BOTH


def test_b120_the_same_build_sent_to_another_place_is_fine() -> None:
    setup = Setup()
    setup.sent_before(YOUTUBE)

    assert setup.check((FACEBOOK,)).destinations == (FACEBOOK,)


def test_b120_another_build_sent_before_is_fine() -> None:
    setup = Setup()
    setup.sent_before(YOUTUBE, build="output/demo-0.mp4")

    assert setup.check().destinations == BOTH


def test_b120_an_exports_file_that_cannot_be_read_is_a_problem_naming_it() -> None:
    setup = Setup()
    setup.files.files[FOLDER / "exports.json"] = b"{not a list"

    assert "exports.json" in problems_of(setup)


def test_b120_an_exports_file_that_cannot_be_read_stops_even_with_again() -> None:
    setup = Setup()
    setup.files.files[FOLDER / "exports.json"] = b"{not a list"

    with pytest.raises(BriefWrongError, match=r"exports\.json"):
        setup.check(again=True)


# --- the login ---


def test_b120_a_missing_login_is_refused_with_its_fix_hint() -> None:
    setup = Setup()
    setup.channels[YOUTUBE].account = None

    text = problems_of(setup)

    assert "reel connect" in text


def test_b120_a_login_for_another_channel_is_refused() -> None:
    setup = Setup()
    setup.channels[FACEBOOK].account = Account(id="OTHER", name="Someone Else")

    text = problems_of(setup)

    assert "Someone Else" in text
    assert "PG1" in text


def test_b120_login_problems_of_both_places_come_together() -> None:
    setup = Setup()
    setup.channels[YOUTUBE].account = None
    setup.channels[FACEBOOK].account = Account(id="OTHER", name="Someone Else")

    text = problems_of(setup)

    assert "youtube" in text
    assert "Someone Else" in text


def test_b120_nobody_is_asked_who_is_logged_in_while_a_local_check_fails() -> None:
    setup = Setup()
    del setup.files.files[FOLDER / "post.md"]
    asked: list[str] = []

    class Watching(FakeChannel):
        def who_is_logged_in(self) -> Account:
            asked.append("asked")
            return super().who_is_logged_in()

    setup.channels[YOUTUBE] = Watching(Account(id="UC1", name="Coffee"))

    problems_of(setup)

    assert asked == []


def test_b120_a_page_that_cannot_load_joins_the_problems_and_nobody_is_asked() -> None:
    setup = Setup()
    del setup.files.files[ROOT / "profiles" / "sample" / "settings.toml"]
    del setup.files.files[FOLDER / "post.md"]
    asked: list[str] = []

    class Watching(FakeChannel):
        def who_is_logged_in(self) -> Account:
            asked.append("asked")
            return super().who_is_logged_in()

    setup.channels[YOUTUBE] = Watching(Account(id="UC1", name="Coffee"))

    text = problems_of(setup)

    assert "settings.toml" in text
    assert "post.md" in text
    assert asked == []


def test_b120_every_local_problem_is_named_in_one_go() -> None:
    setup = Setup(settings_tail="")
    del setup.files.files[FOLDER / "post.md"]

    text = problems_of(setup, at="soon")

    assert "post.md" in text
    assert "[export]" in text
    assert "YYYY-MM-DD HH:MM" in text


# --- the voice (B121) ---


def test_b121_a_page_without_voice_take_does_not_care_how_the_voice_was_made() -> None:
    setup = Setup()
    setup.save(setup.finished_job(take=False))

    assert setup.check().destinations == BOTH


def test_b121_a_build_spoken_by_the_draft_voice_is_refused() -> None:
    setup = Setup(EXPORT_PART + VOICE_TAKE_PART)
    setup.save(setup.finished_job(take=False))

    text = problems_of(setup)

    assert "draft voice" in text
    assert "scenes 1, 2" in text
    assert "reel make" in text


def test_b121_a_build_made_from_the_recorded_take_passes() -> None:
    setup = Setup(EXPORT_PART + VOICE_TAKE_PART)

    assert setup.check().destinations == BOTH


def test_b121_trap_a_take_cut_after_the_render_is_refused() -> None:
    """The voice records hold the take, but the video was rendered from the draft voice."""
    setup = Setup(EXPORT_PART + VOICE_TAKE_PART)
    rendered_from_draft = setup.finished_job(take=False)
    render = rendered_from_draft.record_for(None, Station.RENDER)
    assert render is not None
    job = setup.finished_job(take=True).with_record(render)
    setup.save(job)

    text = problems_of(setup)

    assert "not made from the recorded voice" in text
    assert "run `reel make` again" in text


def test_b121_trap_one_scene_cut_again_after_the_render_is_refused() -> None:
    setup = Setup(EXPORT_PART + VOICE_TAKE_PART)
    job = setup.finished_job()
    newer = StationRecord(
        scene_number=2,
        station=Station.VOICE,
        result="voice/2.wav",
        made_from={"scene.line": "line changed", TAKE_KEY: "fingerprint"},
    )
    setup.save(job.with_record(newer))

    text = problems_of(setup)

    assert "scene 2" in text
    assert "not made from the recorded voice" in text


def test_b121_a_voice_record_that_is_gone_is_refused() -> None:
    setup = Setup(EXPORT_PART + VOICE_TAKE_PART)
    setup.save(setup.finished_job().without_record(1, Station.VOICE))

    assert "run `reel make` again" in problems_of(setup)


def test_b121_a_render_that_records_no_voice_is_refused() -> None:
    setup = Setup(EXPORT_PART + VOICE_TAKE_PART)
    job = setup.finished_job().with_record(
        StationRecord(station=Station.RENDER, result=BUILD, made_from={})
    )
    setup.save(job)

    assert "run `reel make` again" in problems_of(setup)
