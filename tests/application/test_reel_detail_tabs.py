"""The Script, Video, Review and Post tabs of a reel's detail page (B138, B140): made-up videos."""

import json

import pytest
from detail_parts import (
    BUILD,
    FOLDER,
    MAKE,
    ROOT,
    VOICE_TAKE_PART,
    Reel,
    finished_reel,
    record,
)
from detail_tab_parts import BANGLA, PLAIN, add_files, collect, reel_of
from export_parts import POST

from reelfactory.application.profile_loader import load_profile_named_by_brief
from reelfactory.domain.art_review import ArtReview, ReviewFix
from reelfactory.domain.job import Station, StationRecord, WeakResultFlag
from reelfactory.domain.post import Destination
from reelfactory.domain.reel_detail import StepKind, StepName
from reelfactory.domain.validation import ValidationWarning

# --- the Script tab ---


def test_b138_the_script_tab_has_every_line_one_after_the_other_and_no_other_field() -> None:
    extra = "- Picture: A ship\n- Mood: curious\n- Camera: slow push in\n- Sound: birds"
    reel = reel_of(extra, PLAIN[1])

    script = reel.detail().script

    assert [(line.number, line.text) for line in script.lines] == [(1, BANGLA), (2, BANGLA)]
    assert script.title == "T"
    assert script.profile == "sample"
    assert [(f.claim, f.sure) for f in script.facts] == [("Coffee grows in hills.", "yes")]


def test_b138_the_script_tab_shows_brief_md_and_says_the_build_used_an_older_copy() -> None:
    reel = finished_reel()
    reel.write("brief.md", reel.brief_text.replace("One two three.", "Changed words here."))
    warning = ValidationWarning(check="c", scene_number=2, message="too long")
    reel.job = reel.job.model_copy(update={"warnings": (warning,)})

    script = reel.detail().script

    assert script.lines[0].text == "Changed words here."
    assert script.note == "The last build used an older copy of this brief."
    assert [(w.scene_number, w.message) for w in script.warnings] == [(2, "too long")]


def test_b138_the_script_tab_shows_the_jobs_copy_when_brief_md_cannot_be_read() -> None:
    reel = finished_reel()
    reel.write("brief.md", "not a brief")

    detail = reel.detail()

    assert detail.script.lines[0].text == "One two three."
    assert detail.script.note is not None
    assert "cannot be read" in detail.script.note
    assert detail.script_problems


def test_b138_a_reel_with_no_brief_and_no_job_has_an_empty_script_tab() -> None:
    reel = Reel()
    reel.write("brief.md", "not a brief")

    empty = collect(reel).script.empty

    assert empty is not None
    assert empty.command == "uv run reel check videos/demo/brief.md"


# --- the Video and Review tabs ---


def test_b138_the_video_tab_names_the_build_its_sheets_and_the_flags_of_render_and_check() -> None:
    reel = reel_of(*PLAIN)
    flag = WeakResultFlag(scene_number=None, station=Station.CHECK, what="a dark frame")
    reel.add(reel.render("output/demo-3.mp4"))
    reel.add(StationRecord(station=Station.CHECK, result="r", flags=(flag,)))
    add_files(reel, "output/demo-3.mp4", "output/demo-3-look.png", "preview.png")

    video = reel.detail().video_tab

    assert video.build_number == 3
    assert video.video is not None
    assert (video.video.address, video.video.is_there) == ("output/demo-3.mp4", True)
    assert video.look_sheet is not None
    assert video.look_sheet.is_there is True
    assert video.check_sheet is not None
    assert (video.check_sheet.address, video.check_sheet.is_there) == (
        "output/demo-3-check.png",
        False,
    )
    assert video.preview is not None
    assert video.preview.is_there is True
    assert [f.what for f in video.flags] == ["a dark frame"]


def test_b138_a_build_file_that_is_gone_is_told_and_nothing_else_is_hidden() -> None:
    reel = finished_reel()

    detail = reel.detail()

    assert detail.video_tab.video is not None
    assert detail.video_tab.video.is_there is False
    assert detail.storyboard.can_jump is False
    assert detail.script.lines


def test_b138_a_build_without_a_number_has_no_sheets() -> None:
    reel = reel_of(*PLAIN)
    reel.add(reel.render("output/demo.mp4"))

    video = reel.detail().video_tab

    assert (video.build_number, video.look_sheet, video.check_sheet) == (None, None, None)


def review_reel(overall: float, part: float) -> Reel:
    reel = reel_of(*PLAIN)
    names = load_profile_named_by_brief(reel.job.brief, reel.files).settings.review.parts
    review = ArtReview(
        scores={name: part for name in names},
        overall=overall,
        best="the light",
        fixes=(ReviewFix(time="0:02", problem="flat", fix="add depth"),),
    )
    reel.add(reel.render("output/demo-2.mp4"))
    reel.add(
        StationRecord(station=Station.REVIEW, result="output/demo-2-review.json", art_review=review)
    )
    return reel


def test_b138_a_review_that_reaches_the_bar_is_ready() -> None:
    review = review_reel(8.0, 7.0).detail().review

    assert review.ready is True
    assert review.overall == 8.0
    assert review.best == "the light"
    assert [(f.where, f.fix) for f in review.fixes] == [("0:02", "add depth")]
    assert review.sheet is not None
    assert review.sheet.address == "output/demo-2-review-sheet.png"
    assert review.text is not None
    assert review.text.address == "output/demo-2-review.txt"


def test_b138_a_review_under_the_bar_is_not_ready_and_says_so_calmly() -> None:
    review = review_reel(8.0, 4.0).detail().review

    assert review.ready is False
    assert review.verdict is not None
    assert review.verdict.startswith("Not ready yet")
    assert "7 overall" in review.verdict


def test_b138_a_review_answer_that_could_not_be_read_is_told() -> None:
    reel = reel_of(*PLAIN)
    reel.add(reel.render("output/demo-2.mp4"))
    reel.add(record(None, Station.REVIEW, ""))

    review = reel.detail().review

    assert review.overall is None
    assert review.ready is None
    assert review.verdict is not None
    assert review.text is not None


def test_b138_a_review_with_an_unreadable_profile_is_not_judged() -> None:
    reel = review_reel(8.0, 7.0)
    reel.files.files[ROOT / "profiles" / "sample" / "settings.toml"] = b"not = [valid"

    review = reel.detail().review

    assert review.ready is None
    assert review.overall == 8.0


def test_b138_a_review_that_scores_none_of_the_pages_parts_is_not_judged() -> None:
    """The profile's `[review] parts` changed after the review was made."""
    reel = review_reel(8.0, 7.0)
    made = reel.job.record_for(None, Station.REVIEW)
    assert made is not None
    assert made.art_review is not None
    old_parts = made.art_review.model_copy(update={"scores": {"old part": 9.0}})
    reel.add(made.model_copy(update={"art_review": old_parts}))

    review = reel.detail().review

    assert review.ready is None
    assert review.verdict is not None
    assert "none of the page's parts" in review.verdict


# --- the Post tab (B140) ---


def sent_reel() -> Reel:
    reel = finished_reel()
    reel.write("post.toml", POST)
    reel.sent_to(Destination.YOUTUBE, build="output/demo-0.mp4")
    records = json.loads(reel.files.files[FOLDER / "exports.json"])
    records += [
        {
            "destination": "facebook",
            "build": BUILD,
            "sent_at": "2026-12-28T09:00:00+00:00",
            "scheduled_for": "2026-12-30T08:00:00+00:00",
            "video_id": "fb1",
            "link": "https://example.com/fb1",
        }
    ]
    reel.write("exports.json", json.dumps(records))
    return reel


def insight(place: str, day: str, views: int | None) -> dict[str, object]:
    return {
        "place": place,
        "video_id": "x" if place == "youtube" else "fb1",
        "day": day,
        "read_at": f"{day}T10:00:00+00:00",
        "state": "public",
        "numbers": {"views": views, "likes": 0, "average_watch_seconds": 3.5},
    }


def test_b140_the_post_tab_holds_the_text_and_the_sends_of_every_build() -> None:
    post = sent_reel().detail().post

    assert post.post is not None
    assert post.post.youtube is not None
    assert post.post_note is None
    older, current = post.sends
    assert (older.place, older.is_current_build) == (Destination.YOUTUBE, False)
    assert (current.place, current.is_current_build, current.video_id) == (
        Destination.FACEBOOK,
        True,
        "fb1",
    )
    assert current.sent_at is not None
    assert current.sent_at.endswith(":00")
    assert current.scheduled_for is not None
    assert post.sends_note is None


def test_b140_the_newest_numbers_of_each_place_and_video_and_none_stays_none() -> None:
    reel = sent_reel()
    entries = [
        insight("youtube", "2026-12-27", 5),
        insight("youtube", "2026-12-28", None),
        insight("facebook", "2026-12-28", 9),
    ]
    reel.write("insights.json", json.dumps(entries))

    insights = reel.detail().post.insights

    assert [(i.place, i.day, i.views) for i in insights] == [
        (Destination.FACEBOOK, "2026-12-28", 9),
        (Destination.YOUTUBE, "2026-12-28", None),
    ]
    assert insights[1].likes == 0
    assert insights[1].shares is None
    assert insights[1].average_watch_seconds == 3.5


@pytest.mark.parametrize("broken", ["post.toml", "exports.json", "insights.json"])
def test_b140_a_broken_file_is_told_in_the_post_tab_and_hides_nothing_else(broken: str) -> None:
    reel = sent_reel()
    reel.write("insights.json", json.dumps([insight("youtube", "2026-12-28", 5)]))
    reel.write(broken, "[{broken")

    detail = reel.detail()

    assert any(problem.startswith(broken) for problem in detail.post_problems)
    assert detail.script.lines
    assert detail.video_tab.video is not None
    assert detail.storyboard.cards
    assert detail.review.verdict is not None
    if broken != "post.toml":
        assert detail.post.post is not None
    if broken != "exports.json":
        assert detail.post.sends
    if broken != "insights.json":
        assert detail.post.insights


def test_b140_a_missing_file_is_a_sentence_not_a_problem() -> None:
    post = finished_reel().detail().post

    assert post.post is None
    assert post.post_note is not None
    assert post.post_note.command == "uv run reel check videos/demo/brief.md"
    assert post.sends_note is not None
    assert post.insights_note is not None
    assert finished_reel().detail().post_problems == ()


def test_b140_an_insights_file_that_is_not_text_is_told() -> None:
    reel = finished_reel()
    reel.files.files[FOLDER / "insights.json"] = b"\xff\xfe"

    detail = reel.detail()

    assert detail.post_problems == ("insights.json cannot be read as the numbers kept: fix it",)
    assert detail.post.insights_note is not None


# --- empty tabs ---


def test_b138_every_empty_tab_has_one_sentence_and_the_command_that_fills_it() -> None:
    reel = reel_of(*PLAIN)
    detail = collect(reel)

    make = "uv run reel make videos/demo/brief.md"
    pictures = "uv run reel make --pictures-only videos/demo/brief.md"
    assert detail.storyboard.pictures_note is not None
    assert detail.storyboard.pictures_note.command == pictures
    for empty in (detail.storyboard.voice_note, detail.video_tab.empty, detail.review.empty):
        assert empty is not None
        assert empty.command == make
        assert empty.sentence.endswith(".")
    assert detail.script.empty is None
    assert detail.post.sends_note is not None
    assert detail.post.sends_note.command is None
    assert detail.post.insights_note is not None
    assert detail.post.insights_note.sentence == "No numbers yet: the reel has not been sent."


def test_b138_a_page_that_does_not_export_has_one_sentence_in_the_post_tab() -> None:
    post = finished_reel(VOICE_TAKE_PART).detail().post

    assert post.empty is not None
    assert "does not export" in post.empty.sentence
    assert post.post is None
    assert post.sends == ()


def test_b138_a_sent_reel_without_numbers_points_to_reel_insights() -> None:
    reel = finished_reel()
    reel.write("post.toml", POST)
    reel.sent_to(Destination.YOUTUBE, Destination.FACEBOOK)

    note = reel.detail().post.insights_note

    assert note is not None
    assert note.command == "uv run reel insights demo"


def test_b138_a_reel_not_sent_names_the_export_command_in_the_sends_note() -> None:
    reel = finished_reel()
    reel.write("post.toml", POST)

    note = reel.detail().post.sends_note

    assert note is not None
    assert note.command == "uv run reel export demo --youtube --facebook"


def test_b138_the_next_step_is_still_make_for_an_unbuilt_reel() -> None:
    reel = reel_of(*PLAIN)

    assert collect(reel).next_step.command == MAKE


# --- a video found on the channel (B145) ---


def found_reel() -> Reel:
    reel = finished_reel()
    reel.write("post.toml", POST)
    record = {
        "destination": "youtube",
        "found_at": "2027-01-02T10:00:00+00:00",
        "video_id": "yt9",
        "link": "https://example.com/yt9",
    }
    reel.write("exports.json", json.dumps([record]))
    return reel


def test_b145_a_found_record_counts_as_sent_and_says_it_was_found() -> None:
    detail = found_reel().detail()

    (found,) = detail.post.sends
    assert found.build is None
    assert found.sent_at is None
    assert found.found_at is not None
    assert not found.is_current_build
    assert detail.post.sends_note is None
    assert [step.kind for step in detail.steps if step.step is StepName.SENT] == [StepKind.DONE]


def test_b145_no_export_command_is_offered_for_the_place_where_it_was_found() -> None:
    detail = found_reel().detail()

    command = detail.next_step.command
    assert command is None or "--youtube" not in command
    assert detail.post.sends_note is None
