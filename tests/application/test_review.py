"""Tests for the Review station (B70 to B74, README 99, 100).

The fake reviewer gives the scripted answers, the fake inspector and renderer make no real
pictures, and the scene times come from the real timeline builder.
"""

import json
from typing import cast

import pytest
from factory_line import FactoryLine, job_of

from reelfactory.adapters.fakes.art_reviewer import BROKEN_ANSWER
from reelfactory.application.review import ReviewStation
from reelfactory.domain.errors import ProfileWrongError, UnknownError
from reelfactory.domain.inspection import ContactTile
from reelfactory.domain.job import Job, Station, StationRecord
from reelfactory.domain.profile import Profile
from reelfactory.domain.project_layout import (
    review_answer_file,
    review_file,
    review_reference_sheet_file,
    review_sheet_file,
)

SCENES = ("One.|A ship", "Two.|A sea")
PARTS = ("variety", "subject", "craft", "life", "flow", "set", "text")


def answer_with(
    scores: int | dict[str, int] = 8,
    overall: float = 8,
    fixes: list[dict[str, object]] | None = None,
) -> str:
    """A reviewer's answer: one score for every part, as the profile names them."""
    given = scores if isinstance(scores, dict) else dict.fromkeys(PARTS, scores)
    return json.dumps(
        {"scores": given, "overall": overall, "best": "the light", "fixes": fixes or []}
    )


@pytest.fixture
def rendered(factory: FactoryLine) -> Job:
    return factory.render.run(factory.made_before_motion(job_of(*SCENES)))


def review_record(job: Job) -> StationRecord:
    record = job.record_for(None, Station.REVIEW)
    assert record is not None
    return record


def sheet_tiles(factory: FactoryLine) -> list[tuple[ContactTile, ...]]:
    return [
        cast("tuple[ContactTile, ...]", call.arguments[1])
        for call in factory.renderer.calls
        if call.method == "make_contact_sheet"
    ]


def test_b70_the_review_asks_with_the_video_sheet_beside_the_reference_sheet(
    factory: FactoryLine, rendered: Job
) -> None:
    factory.reviewer.answer_with(answer_with())

    factory.review.run(rendered)

    (call,) = factory.reviewer.calls
    folder = factory.video_folder
    assert call.arguments[0] == folder / review_sheet_file("demo", 1)
    assert call.arguments[1] == folder / review_reference_sheet_file()
    assert (folder / review_sheet_file("demo", 1)).parent.is_dir()


def test_b70_a_frame_sheet_has_one_frame_every_sheet_seconds_with_its_time(
    factory: FactoryLine, rendered: Job
) -> None:
    factory.inspector.seconds = 5
    factory.reviewer.answer_with(answer_with())

    factory.review.run(rendered)

    video_sheet, reference_sheet = sheet_tiles(factory)
    expected = ["0.0 s", "1.5 s", "3.0 s", "4.5 s"]
    assert [tile.caption for tile in video_sheet] == expected
    assert [tile.caption for tile in reference_sheet] == expected


def test_b71_the_prompt_lists_the_profiles_parts_and_the_scenes_with_their_times(
    factory: FactoryLine, rendered: Job
) -> None:
    factory.reviewer.answer_with(answer_with())

    factory.review.run(rendered)

    prompt = str(factory.reviewer.calls[0].arguments[2])
    assert "- variety: " in prompt
    assert "- text: " in prompt
    assert "#1  0.0-" in prompt
    assert "One." in prompt
    assert "Two." in prompt
    assert "{" not in prompt


def test_b71_ready_when_overall_and_every_part_reach_the_bar(
    factory: FactoryLine, rendered: Job
) -> None:
    factory.reviewer.answer_with(answer_with(scores=6, overall=7))

    record = review_record(factory.review.run(rendered))

    assert record.flags == ()
    assert record.result == review_file("demo", 1)


def test_b71_not_ready_when_the_overall_is_under_the_bar(
    factory: FactoryLine, rendered: Job
) -> None:
    factory.reviewer.answer_with(answer_with(scores=8, overall=6.5))

    record = review_record(factory.review.run(rendered))

    (flag,) = record.flags
    assert "not ready" in flag.what


def test_b71_not_ready_when_one_part_is_under_the_bar_even_with_a_high_overall(
    factory: FactoryLine, rendered: Job
) -> None:
    scores = {**dict.fromkeys(PARTS, 9), "life": 5}
    factory.reviewer.answer_with(answer_with(scores=scores, overall=9))

    record = review_record(factory.review.run(rendered))

    (flag,) = record.flags
    assert "life 5" in flag.what


def test_b71_a_low_score_for_a_part_the_profile_never_named_does_not_count(
    factory: FactoryLine, rendered: Job
) -> None:
    scores = {**dict.fromkeys(PARTS, 9), "music": 3}
    factory.reviewer.answer_with(answer_with(scores=scores, overall=9))

    record = review_record(factory.review.run(rendered))

    assert record.flags == ()


def test_b71_a_fix_without_a_scene_leaves_the_scene_out_of_the_reason(
    factory: FactoryLine, rendered: Job
) -> None:
    fix: dict[str, object] = {"time": "3.0 s", "problem": "flat", "fix": "closer"}
    factory.reviewer.answer_with(answer_with(overall=5, fixes=[fix]))

    record = review_record(factory.review.run(rendered))

    assert record.flags[0].reasons == ("3.0 s: flat -> closer",)


def test_b71_every_fix_keeps_its_time_scene_and_lesson_for_the_report(
    factory: FactoryLine, rendered: Job
) -> None:
    fix = {"time": "3.0 s", "scene": 2, "problem": "flat", "lesson": "L03", "fix": "closer"}
    factory.reviewer.answer_with(answer_with(overall=5, fixes=[fix]))

    record = review_record(factory.review.run(rendered))

    saved = json.loads((factory.video_folder / record.result).read_text(encoding="utf-8"))
    assert saved["fixes"] == [fix]
    assert record.flags[0].reasons == ("3.0 s #2: flat -> closer",)


def test_b72_a_not_ready_review_ends_the_job_normally_and_starts_no_rebuild(
    factory: FactoryLine,
) -> None:
    factory.write_brief(*SCENES)
    factory.reviewer.answer_with(answer_with(scores=3, overall=3))

    job = factory.run()

    assert job.record_for(None, Station.REPORT) is not None
    assert len(review_record(job).flags) == 1
    assert len(factory.renders) == 1


def test_b81_the_written_report_lists_the_verdict_and_every_review_fix(
    factory: FactoryLine,
) -> None:
    fix = {"time": "3.0 s", "scene": 2, "problem": "flat", "fix": "closer"}
    factory.write_brief(*SCENES)
    factory.reviewer.answer_with(answer_with(overall=5, fixes=[fix]))

    factory.run()

    report = (factory.video_folder / "report.md").read_text(encoding="utf-8")
    assert "art review: not ready" in report
    assert "- Fix, 3.0 s #2: flat. Fix: closer" in report


def test_b73_a_broken_answer_is_asked_once_more_and_gives_a_review(
    factory: FactoryLine, rendered: Job
) -> None:
    factory.reviewer.answer_with(BROKEN_ANSWER, answer_with())

    record = review_record(factory.review.run(rendered))

    assert len(factory.reviewer.calls) == 2
    assert record.result == review_file("demo", 1)
    assert record.flags == ()


def test_b73_the_raw_answers_are_kept_in_the_video_folder(
    factory: FactoryLine, rendered: Job
) -> None:
    factory.reviewer.answer_with(BROKEN_ANSWER, answer_with())

    factory.review.run(rendered)

    kept = (factory.video_folder / review_answer_file("demo", 1)).read_text(encoding="utf-8")
    assert BROKEN_ANSWER in kept
    assert '"overall"' in kept


@pytest.mark.parametrize("answers", [(BROKEN_ANSWER, BROKEN_ANSWER), (None, None), ()])
def test_b73_two_unreadable_answers_give_no_review_and_the_job_goes_on(
    factory: FactoryLine, rendered: Job, answers: tuple[str | None, ...]
) -> None:
    factory.reviewer.answer_with(*answers)

    record = review_record(factory.review.run(rendered))

    assert len(factory.reviewer.calls) == 2
    assert record.result == ""
    assert record.flags == ()
    assert (factory.video_folder / review_answer_file("demo", 1)).is_file()


def test_b74_another_profile_uses_its_own_reference_and_prompt(
    factory: FactoryLine, rendered: Job
) -> None:
    other = profile_with_reference(factory, "reference/other.mp4", "Own lessons.\n{parts}")
    own_video = factory.video_folder.parent.parent / "profiles/other/theme/reference/other.mp4"
    own_video.parent.mkdir(parents=True, exist_ok=True)
    own_video.write_bytes(b"another reference")
    factory.reviewer.answer_with(answer_with())

    station_for(factory, other).run(rendered)

    saved_from = [
        str(call.arguments[0]) for call in factory.inspector.calls if call.method == "save_frame"
    ]
    assert any(path.endswith("other.mp4") for path in saved_from)
    assert str(factory.reviewer.calls[0].arguments[2]).startswith("Own lessons.")


def test_b74_a_missing_reference_is_a_profile_error_naming_where_to_put_it(
    factory: FactoryLine, rendered: Job
) -> None:
    other = profile_with_reference(factory, "reference/absent.mp4", "x")

    with pytest.raises(ProfileWrongError, match=r"profiles/other/theme/reference/absent\.mp4"):
        station_for(factory, other).run(rendered)


def test_b90_station_side_the_review_is_skipped_while_nothing_it_depends_on_changed(
    factory: FactoryLine, rendered: Job
) -> None:
    factory.reviewer.answer_with(answer_with())
    first = factory.review.run(rendered)

    assert factory.review.run(first) == first
    assert len(factory.reviewer.calls) == 1


def test_a_review_before_the_render_is_an_unknown_error(factory: FactoryLine) -> None:
    with pytest.raises(UnknownError, match="rendered"):
        factory.review.run(job_of(*SCENES))


def test_the_review_station_uses_the_inspector_the_renderer_and_the_reviewer(
    factory: FactoryLine,
) -> None:
    assert factory.review.tools_used == (factory.inspector, factory.renderer, factory.reviewer)


def profile_with_reference(factory: FactoryLine, reference: str, prompt: str) -> Profile:
    base = factory.profile
    review = base.settings.review.model_copy(update={"reference": reference})
    settings = base.settings.model_copy(update={"review": review})
    return base.model_copy(update={"name": "other", "settings": settings, "review": prompt})


def station_for(factory: FactoryLine, profile: Profile) -> ReviewStation:
    return ReviewStation(
        factory.inspector,
        factory.renderer,
        factory.reviewer,
        profile,
        factory.video_folder,
        factory.files,
    )
