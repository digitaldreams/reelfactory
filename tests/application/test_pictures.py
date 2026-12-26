"""Tests for the Pictures station: B11-B14, B17, B19, B22, B23, B24, B90, B94 (station side)."""

from collections.abc import Callable
from datetime import timedelta
from pathlib import Path

import pytest

from reelfactory.adapters.fakes import (
    FakeImageGenerator,
    FakePictureInspector,
    FakeProgress,
    FakeVisionModel,
)
from reelfactory.adapters.fakes.fake_tool import Call
from reelfactory.adapters.local_disk.project_files import LocalDiskProjectFiles
from reelfactory.application.brief_reader import read_brief
from reelfactory.application.intake import run_intake
from reelfactory.application.pictures import EDGE_QUESTION, PicturesStation
from reelfactory.application.profile_loader import load_profile
from reelfactory.application.report import report_text
from reelfactory.application.station import StationRunner
from reelfactory.domain.errors import BriefWrongError, NothingUsableError, TemporaryError
from reelfactory.domain.job import Job, PictureDescription, Station, StationRecord
from reelfactory.domain.picture_questions import PictureQuestion, QuestionKind
from reelfactory.domain.profile import PROFILE_FILES, Profile, ToolPort

SAMPLE = Path(__file__).parents[2] / "profiles" / "sample"
FRONT = '+++\nschema = 1\nid = "demo"\nprofile = "sample"\ntitle = "T"\n+++\n\n'


def scenes(*picture_lines: str) -> str:
    return FRONT + "".join(
        f"## Scene {number}\n- Line: Line {number}.\n{picture_line}\n"
        for number, picture_line in enumerate(picture_lines, start=1)
    )


def after_the_hook(*picture_lines: str) -> str:
    """Scene 1 is the hook and paints every option (B12); ordinary scenes start at scene 2."""
    return scenes("- Image: ship.jpg", *picture_lines)


class Setup:
    """A project in a temporary folder, a profile and the fake painter the station uses."""

    def __init__(self, root: Path) -> None:
        # The fake painter writes real files, so the files port is the disk one (README 114).
        for path in PROFILE_FILES:
            target = root / "profiles" / "sample" / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((SAMPLE / path).read_bytes())
        (root / "videos" / "demo").mkdir(parents=True)
        (root / "videos" / "demo" / "ship.jpg").write_bytes(b"ship")
        self.files = LocalDiskProjectFiles(root)
        self.video_folder = root / "videos" / "demo"
        self.profile = load_profile("sample", self.files.read_profile("sample"))
        # The ranking tests name options by place (one of four passing ones); they assume this.
        assert self.profile.settings.pictures.options == 4
        self.shared_calls: list[Call] = []
        self.painter = FakeImageGenerator(shared_calls=self.shared_calls)
        self.checker = FakeVisionModel(shared_calls=self.shared_calls)
        self.inspector = FakePictureInspector()
        self.progress = FakeProgress()

    def station(self, profile: Profile | None = None) -> PicturesStation:
        return PicturesStation(
            self.painter,
            self.checker,
            self.inspector,
            profile or self.profile,
            self.video_folder,
            self.files,
            self.progress,
        )


@pytest.fixture
def setup(tmp_path: Path) -> Setup:
    return Setup(tmp_path)


def test_b23_a_brief_with_only_supplied_images_makes_no_image_generator_call(
    setup: Setup,
) -> None:
    job = run_intake(scenes("- Image: ship.jpg", "- Image: ship.jpg"))

    result = setup.station().run(job)

    assert setup.painter.calls == []
    record = result.record_for(1, Station.PICTURES)
    assert record is not None
    assert record.result == "ship.jpg"
    assert "file.ship.jpg" in record.made_from


def test_a_description_makes_one_picture_the_asset_lookup_finds(
    setup: Setup, tmp_path: Path
) -> None:
    result = setup.station().run(run_intake(after_the_hook("- Picture: A ship")))

    assert len(setup.painter.calls) == 1
    call = setup.painter.calls[0]
    assert call.arguments == (
        "A ship",
        setup.profile.picture_style,
        setup.video_folder / "pictures" / "scene-2-1.png",
    )
    record = result.record_for(2, Station.PICTURES)
    assert record is not None
    assert record.result == "pictures/scene-2-1.png"
    on_disk = LocalDiskProjectFiles(tmp_path)
    found = on_disk.find_asset(record.result, setup.video_folder, "sample")
    assert found == setup.video_folder / record.result


def test_b90_station_side_the_second_run_on_the_same_job_calls_no_tool(setup: Setup) -> None:
    job = run_intake(after_the_hook("- Picture: A ship", "- Image: ship.jpg"))
    first = setup.station().run(job)
    calls_after_first = len(setup.painter.calls)

    second = setup.station().run(first)

    assert len(setup.painter.calls) == calls_after_first == 1
    assert second == first


def test_b90_station_side_a_changed_description_makes_only_that_picture_again(
    setup: Setup,
) -> None:
    first = setup.station().run(
        run_intake(after_the_hook("- Picture: A ship", "- Picture: A boat"))
    )
    changed = Job(brief=read_brief(after_the_hook("- Picture: A ship", "- Picture: A big boat")))
    changed = changed.model_copy(update={"records": first.records})

    setup.station().run(changed)

    assert [call.arguments[0] for call in setup.painter.calls] == ["A ship", "A boat", "A big boat"]


def test_b90_station_side_a_changed_style_prompt_makes_the_picture_again(setup: Setup) -> None:
    job = setup.station().run(run_intake(after_the_hook("- Picture: A ship")))
    new_style = setup.profile.model_copy(update={"picture_style": "Oil paint, dark."})

    setup.station(new_style).run(job)

    assert [call.arguments[1] for call in setup.painter.calls] == [
        setup.profile.picture_style,
        "Oil paint, dark.",
    ]


def test_b90_station_side_a_changed_supplied_file_is_seen(setup: Setup) -> None:
    first = setup.station().run(run_intake(scenes("- Image: ship.jpg")))
    (setup.video_folder / "ship.jpg").write_bytes(b"a new ship")

    second = setup.station().run(first)

    assert second != first
    assert second.record_for(1, Station.PICTURES) != first.record_for(1, Station.PICTURES)


def test_a_supplied_image_that_is_nowhere_is_a_wrong_brief_like_validate_says(
    setup: Setup,
) -> None:
    with pytest.raises(BriefWrongError, match=r"scene 1: image 'gone\.jpg' was not found"):
        setup.station().run(run_intake(scenes("- Image: gone.jpg")))


def test_the_station_names_the_tools_it_used_and_releases_only_its_painter(setup: Setup) -> None:
    station: StationRunner = setup.station()
    station.run(run_intake(after_the_hook("- Picture: A ship")))

    assert station.tools_used == (setup.painter, setup.checker)
    assert setup.painter.release_count == 1  # before the one round of checks (B24)
    assert setup.checker.release_count == 0  # the pipeline releases it (B97)


def picture(setup: Setup, scene: int, option: int) -> Path:
    return setup.video_folder / "pictures" / f"scene-{scene}-{option}.png"


def pictures_record(job: Job, scene: int = 2) -> StationRecord:
    record = job.record_for(scene, Station.PICTURES)
    assert record is not None
    return record


def test_b11_a_pass_on_option_1_paints_one_picture(setup: Setup) -> None:
    result = setup.station().run(run_intake(after_the_hook("- Picture: A ship")))

    assert len(setup.painter.calls) == 1
    record = pictures_record(result)
    assert record.result == "pictures/scene-2-1.png"
    assert [option.passed for option in record.picture_options] == [True]
    assert record.flags == ()


def test_b11_a_failed_option_is_followed_by_the_next_until_one_passes(setup: Setup) -> None:
    check = setup.profile.check_questions[0].text
    setup.checker.say_no_to(picture(setup, 2, 1), check)

    result = setup.station().run(run_intake(after_the_hook("- Picture: A ship")))

    record = pictures_record(result)
    assert record.result == "pictures/scene-2-2.png"
    assert len(setup.painter.calls) == 2
    assert [option.passed for option in record.picture_options] == [False, True]
    assert record.flags == ()


def test_b24_all_paints_come_before_the_release_and_all_checks_in_a_round(setup: Setup) -> None:
    setup.station().run(run_intake(after_the_hook("- Picture: A ship", "- Picture: A boat")))

    methods = [call.method for call in setup.shared_calls]
    assert methods == [
        "generate",
        "generate",
        "release",
        *["answer_yes_no"] * 4,  # 2 scenes x checks, facts
    ]
    assert setup.shared_calls[2].arguments == ("FakeImageGenerator",)


def test_b24_the_painter_is_released_once_per_round_and_never_the_checker(setup: Setup) -> None:
    check = setup.profile.check_questions[0].text
    setup.checker.say_no_to(picture(setup, 2, 1), check)

    setup.station().run(run_intake(after_the_hook("- Picture: A ship")))

    assert setup.painter.release_count == 2  # round 1 and round 2, each before its checks
    assert setup.checker.release_count == 0


def test_b24_a_round_with_nothing_to_check_does_not_release_the_painter(setup: Setup) -> None:
    setup.painter.make_nothing_next(setup.profile.settings.pictures.options)

    with pytest.raises(NothingUsableError):
        setup.station().run(run_intake(after_the_hook("- Picture: A ship")))

    assert setup.painter.release_count == 0
    assert "release" not in [call.method for call in setup.shared_calls]


def test_b24_only_the_scenes_without_a_pass_are_painted_in_the_next_round(setup: Setup) -> None:
    check = setup.profile.check_questions[0].text
    setup.checker.say_no_to(picture(setup, 3, 1), check)

    setup.station().run(run_intake(after_the_hook("- Picture: A ship", "- Picture: A boat")))

    painted = [call.arguments[2] for call in setup.painter.calls]
    assert painted == [picture(setup, 2, 1), picture(setup, 3, 1), picture(setup, 3, 2)]
    # Round 1: two paints, release, four checks.
    # Round 2: one paint (scene 3 only), release, two checks.
    methods = [call.method for call in setup.shared_calls]
    assert methods == [
        *["generate"] * 2,
        "release",
        *["answer_yes_no"] * 4,
        "generate",
        "release",
        *["answer_yes_no"] * 2,
    ]
    released = [call.arguments for call in setup.shared_calls if call.method == "release"]
    assert released == [("FakeImageGenerator",)] * 2


def test_b17_station_side_checks_and_facts_are_asked_in_separate_calls_with_the_description(
    setup: Setup,
) -> None:
    scene_text = after_the_hook("- Picture: A ship\n- Must show: A flag")
    setup.station().run(run_intake(scene_text))

    asked = setup.checker.calls
    assert [call.arguments[4] for call in asked] == [QuestionKind.CHECK, QuestionKind.FACT]
    assert asked[0].arguments[1] == ("A flag", *(q.text for q in setup.profile.check_questions))
    assert asked[1].arguments[1] == tuple(q.text for q in setup.profile.fact_questions)
    assert all(call.arguments[3] == "A ship" for call in asked)


def test_b19_station_side_a_paint_that_makes_nothing_skips_that_option(setup: Setup) -> None:
    setup.painter.make_nothing_for(picture(setup, 2, 1))

    result = setup.station().run(run_intake(after_the_hook("- Picture: A ship")))

    record = pictures_record(result)
    assert record.result == "pictures/scene-2-2.png"
    first = record.picture_options[0]
    assert (first.file, first.painted, first.answers) == ("pictures/scene-2-1.png", False, ())
    assert record.picture_options[1].passed
    assert len(setup.checker.calls) == 2  # option 1 was never checked
    (flag,) = record.flags
    assert flag.what == "the picture passed, but another option had a problem"
    assert flag.reasons == ("option 1 could not be painted",)


def test_b94_a_skipped_option_does_not_stop_the_other_scenes(setup: Setup) -> None:
    setup.painter.make_nothing_for(picture(setup, 2, 1))

    result = setup.station().run(
        run_intake(after_the_hook("- Picture: A ship", "- Picture: A boat"))
    )

    assert pictures_record(result, 2).result == "pictures/scene-2-2.png"
    assert pictures_record(result, 3).result == "pictures/scene-3-1.png"


def test_b94_a_scene_where_every_option_made_nothing_is_nothing_usable(setup: Setup) -> None:
    options = setup.profile.settings.pictures.options
    for number in range(1, options + 1):
        setup.painter.make_nothing_for(picture(setup, 2, number))

    with pytest.raises(NothingUsableError, match=f"scene 2.*{options} options"):
        setup.station().run(run_intake(after_the_hook("- Picture: A ship")))


def test_b22_every_option_and_every_answer_is_in_the_job_with_the_chosen_one_marked(
    setup: Setup,
) -> None:
    options = setup.profile.settings.pictures.options
    miss = setup.profile.check_questions[0].text
    for number in range(1, options):
        setup.checker.say_no_to(picture(setup, 2, number), miss)

    result = setup.station().run(run_intake(after_the_hook("- Picture: A ship")))

    record = pictures_record(result)
    assert [option.file for option in record.picture_options] == [
        f"pictures/scene-2-{number}.png" for number in range(1, options + 1)
    ]
    assert all(picture(setup, 2, number).is_file() for number in range(1, options + 1))
    first = record.picture_options[0]
    assert (miss, QuestionKind.CHECK, False) in [
        (answer.question, answer.kind, answer.answer) for answer in first.answers
    ]
    assert record.result == record.picture_options[-1].file
    assert record.picture_options[-1].passed


def test_a_scene_with_no_passing_option_takes_the_closest_and_is_flagged(setup: Setup) -> None:
    first, second = (q.text for q in setup.profile.check_questions[:2])
    options = setup.profile.settings.pictures.options
    for number in range(1, options + 1):
        setup.checker.say_no_to(picture(setup, 2, number), first)
    setup.checker.say_no_to(picture(setup, 2, 1), second)  # option 1 misses two, the rest one

    result = setup.station().run(run_intake(after_the_hook("- Picture: A ship")))

    record = pictures_record(result)
    assert len(record.picture_options) == options
    assert record.result == "pictures/scene-2-2.png"  # fewest misses; a tie goes to the earlier
    (flag,) = record.flags
    assert flag.what == "no option passed; the closest one was used"
    assert flag.reasons == (f"missed: {first}",)


def test_a_checker_with_no_answer_is_not_a_pass_and_the_flag_names_the_likely_cause(
    setup: Setup,
) -> None:
    for number in range(1, setup.profile.settings.pictures.options + 1):
        setup.checker.no_answer_for(picture(setup, 2, number))

    result = setup.station().run(run_intake(after_the_hook("- Picture: A ship")))

    record = pictures_record(result)
    assert record.result == "pictures/scene-2-1.png"
    assert all(answer.answer is None for answer in record.picture_options[0].answers)
    (flag,) = record.flags
    assert not any(reason.startswith("missed") for reason in flag.reasons)
    assert "option 1: the checker could not answer the check questions" in flag.reasons[0]
    assert "[adapters.vision_model]" in flag.reasons[0]
    assert any("the fact questions" in reason for reason in flag.reasons)


def test_an_option_the_checker_could_not_answer_is_flagged_even_when_the_next_passes(
    setup: Setup,
) -> None:
    setup.checker.no_answer_for(picture(setup, 2, 1))

    result = setup.station().run(run_intake(after_the_hook("- Picture: A ship")))

    record = pictures_record(result)
    assert record.result == "pictures/scene-2-2.png"
    (flag,) = record.flags
    assert flag.what == "the picture passed, but another option had a problem"
    assert all(
        reason.startswith("option 1: the checker could not answer") for reason in flag.reasons
    )
    assert len(flag.reasons) == 2  # the check questions and the fact questions


def test_an_unanswered_option_and_a_miss_in_the_chosen_one_are_both_in_the_flag(
    setup: Setup,
) -> None:
    check = setup.profile.check_questions[0].text
    setup.checker.no_answer_for(picture(setup, 2, 1))
    for number in range(2, setup.profile.settings.pictures.options + 1):
        setup.checker.say_no_to(picture(setup, 2, number), check)

    result = setup.station().run(run_intake(after_the_hook("- Picture: A ship")))

    record = pictures_record(result)
    assert record.result == "pictures/scene-2-2.png"  # one miss beats all unanswered
    (flag,) = record.flags
    assert flag.reasons[0] == f"missed: {check}"
    assert any(reason.startswith("option 1: the checker could not") for reason in flag.reasons)


def test_unanswered_with_only_fact_questions_names_only_the_fact_questions(
    setup: Setup,
) -> None:
    no_checks = setup.profile.model_copy(update={"check_questions": ()})
    setup.checker.no_answer_for(picture(setup, 2, 1))

    result = setup.station(no_checks).run(run_intake(after_the_hook("- Picture: A ship")))

    (flag,) = pictures_record(result).flags
    assert len(flag.reasons) == 1
    assert "the fact questions" in flag.reasons[0]


def test_a_flag_also_lists_an_option_that_could_not_be_painted(setup: Setup) -> None:
    check = setup.profile.check_questions[0].text
    setup.painter.make_nothing_for(picture(setup, 2, 1))
    for number in range(2, setup.profile.settings.pictures.options + 1):
        setup.checker.say_no_to(picture(setup, 2, number), check)

    result = setup.station().run(run_intake(after_the_hook("- Picture: A ship")))

    (flag,) = pictures_record(result).flags
    assert "option 1 could not be painted" in flag.reasons


def test_a_changed_question_or_option_count_checks_again_without_painting(
    setup: Setup,
) -> None:
    """README 114 changes this: the kept painting is reused, only the check is asked again."""
    first = setup.station().run(run_intake(after_the_hook("- Picture: A ship")))
    changed = setup.profile.model_copy(
        update={
            "check_questions": (*setup.profile.check_questions, PictureQuestion(text="Is it new?"))
        }
    )
    more_options = setup.profile.model_copy(
        update={
            "settings": setup.profile.settings.model_copy(
                update={
                    "pictures": setup.profile.settings.pictures.model_copy(update={"options": 2})
                }
            )
        }
    )

    asked_before = len(setup.checker.calls)

    setup.station(changed).run(first)
    setup.station(more_options).run(first)

    assert len(setup.painter.calls) == 1
    assert len(setup.checker.calls) > asked_before


def test_a_profile_without_fact_questions_asks_no_fact_call(setup: Setup) -> None:
    no_facts = setup.profile.model_copy(update={"fact_questions": ()})

    setup.station(no_facts).run(run_intake(after_the_hook("- Picture: A ship")))

    assert [call.arguments[4] for call in setup.checker.calls] == [QuestionKind.CHECK]


# --- The hook, the near pass and the backup (T3.3c: B12, B13, B14) ---

FLAG = "Is there a flag?"
WITH_FLAG = f"- Picture: A ship\n- Must show: {FLAG}"
WITH_FLAG_AND_BACKUP = f"{WITH_FLAG}\n- Backup: A boat"


def backup_picture(setup: Setup, scene: int, option: int) -> Path:
    return setup.video_folder / "pictures" / f"scene-{scene}-backup-{option}.png"


def painted_files(setup: Setup) -> list[Path]:
    return [Path(str(call.arguments[2])) for call in setup.painter.calls]


def all_options(setup: Setup) -> range:
    return range(1, setup.profile.settings.pictures.options + 1)


def last_option(setup: Setup) -> int:
    return setup.profile.settings.pictures.options


def test_b12_the_hook_paints_every_option_even_after_a_pass(setup: Setup) -> None:
    setup.station().run(run_intake(scenes("- Picture: A ship")))

    assert painted_files(setup) == [picture(setup, 1, number) for number in all_options(setup)]


def test_b12_the_vision_model_ranks_the_passing_hook_options_and_the_first_is_taken(
    setup: Setup,
) -> None:
    setup.checker.say_no_to(picture(setup, 1, 2), setup.profile.check_questions[0].text)
    setup.checker.rank_as((2, 0, 1))  # of the passing options 1, 3, 4 the third is best

    result = setup.station().run(run_intake(scenes("- Picture: A ship")))

    (rank_call,) = [call for call in setup.checker.calls if call.method == "rank"]
    assert rank_call.arguments == (
        (picture(setup, 1, 1), picture(setup, 1, 3), picture(setup, 1, 4)),
        setup.profile.picture_rank,
    )
    assert pictures_record(result, 1).result == "pictures/scene-1-4.png"
    assert setup.shared_calls[-1].method == "rank"  # ranking comes after all checking


def test_b12_one_passing_hook_option_is_taken_without_a_ranking(setup: Setup) -> None:
    check = setup.profile.check_questions[0].text
    for number in all_options(setup)[:-1]:
        setup.checker.say_no_to(picture(setup, 1, number), check)

    result = setup.station().run(run_intake(scenes("- Picture: A ship")))

    assert pictures_record(result, 1).result == f"pictures/scene-1-{last_option(setup)}.png"
    assert all(call.method != "rank" for call in setup.checker.calls)


def test_b12_a_scene_after_the_hook_is_never_ranked(setup: Setup) -> None:
    setup.station().run(run_intake(after_the_hook("- Picture: A ship")))

    assert all(call.method != "rank" for call in setup.checker.calls)


def test_b12_a_hook_with_no_pass_follows_the_near_pass_rules(setup: Setup) -> None:
    for number in all_options(setup):
        setup.checker.say_no_to(picture(setup, 1, number), FLAG)

    result = setup.station().run(run_intake(scenes(WITH_FLAG)))

    record = pictures_record(result, 1)
    assert record.result == "pictures/scene-1-1.png"
    assert all(call.method != "rank" for call in setup.checker.calls)
    (flag,) = record.flags
    assert flag.what == "near pass: the closest option missed one must-show question"


def test_b12_the_hook_made_from_has_the_rank_prompt_and_other_scenes_do_not(
    setup: Setup,
) -> None:
    result = setup.station().run(run_intake(scenes("- Picture: A ship", "- Picture: A boat")))

    assert "prompt.picture-rank" in pictures_record(result, 1).made_from
    assert "prompt.picture-rank" not in pictures_record(result, 2).made_from


def test_b13_path_1_one_missed_must_show_is_a_near_pass_and_no_backup_is_painted(
    setup: Setup,
) -> None:
    for number in all_options(setup):
        setup.checker.say_no_to(picture(setup, 2, number), FLAG)

    result = setup.station().run(run_intake(after_the_hook(WITH_FLAG_AND_BACKUP)))

    record = pictures_record(result)
    assert painted_files(setup) == [picture(setup, 2, number) for number in all_options(setup)]
    assert record.result == "pictures/scene-2-1.png"  # a tie goes to the earlier option
    (flag,) = record.flags
    assert flag.what == "near pass: the closest option missed one must-show question"
    assert flag.reasons == (f"missed: {FLAG}",)


def test_b13_path_2_a_scene_that_misses_more_goes_to_its_backup_and_a_pass_there_is_taken(
    setup: Setup,
) -> None:
    check = setup.profile.check_questions[0].text
    for number in all_options(setup):
        setup.checker.say_no_to(picture(setup, 2, number), FLAG)
        setup.checker.say_no_to(picture(setup, 2, number), check)  # every main option misses two
    setup.checker.say_no_to(backup_picture(setup, 2, 1), check)

    result = setup.station().run(run_intake(after_the_hook(WITH_FLAG_AND_BACKUP)))

    record = pictures_record(result)
    main_paints = setup.profile.settings.pictures.options
    assert painted_files(setup)[main_paints:] == [
        backup_picture(setup, 2, 1),
        backup_picture(setup, 2, 2),
    ]
    assert record.result == "pictures/scene-2-backup-2.png"
    assert record.flags == ()
    chosen = record.picture_options[-1]
    assert (chosen.from_description, chosen.passed) == (PictureDescription.BACKUP, True)
    asked_about = [
        call.arguments[3]
        for call in setup.checker.calls
        if call.arguments[0] == backup_picture(setup, 2, 1)
    ]
    assert asked_about == ["A boat", "A boat"]  # the checks and the facts carry the backup text
    painted_from = [call.arguments[0] for call in setup.painter.calls]
    assert painted_from[main_paints:] == ["A boat", "A boat"]


def test_b13_path_3_after_the_backup_the_closest_of_all_is_taken_and_flagged(
    setup: Setup,
) -> None:
    check, other = (q.text for q in setup.profile.check_questions[:2])
    for number in all_options(setup):
        setup.checker.say_no_to(picture(setup, 2, number), check)
        setup.checker.say_no_to(backup_picture(setup, 2, number), check)
    setup.checker.say_no_to(picture(setup, 2, 1), other)  # main 1 misses two
    setup.checker.say_no_to(backup_picture(setup, 2, 1), other)  # backup 1 misses two

    result = setup.station().run(run_intake(after_the_hook(WITH_FLAG_AND_BACKUP)))

    record = pictures_record(result)
    assert len(record.picture_options) == 2 * setup.profile.settings.pictures.options
    assert record.result == "pictures/scene-2-2.png"  # one miss, and the earlier of the ties
    (flag,) = record.flags
    assert flag.what == "no option passed; the closest one was used"
    assert flag.reasons == (f"missed: {check}",)


def test_b13_path_3_the_closest_can_come_from_the_backup(setup: Setup) -> None:
    check, other = (q.text for q in setup.profile.check_questions[:2])
    for number in all_options(setup):
        setup.checker.say_no_to(picture(setup, 2, number), check)
        setup.checker.say_no_to(picture(setup, 2, number), other)
        setup.checker.say_no_to(backup_picture(setup, 2, number), check)
    setup.checker.say_no_to(backup_picture(setup, 2, 3), other)  # the backups miss one or two

    result = setup.station().run(run_intake(after_the_hook(WITH_FLAG_AND_BACKUP)))

    assert pictures_record(result).result == "pictures/scene-2-backup-1.png"


def test_b13_a_scene_with_no_backup_and_two_misses_takes_the_closest_without_more_paints(
    setup: Setup,
) -> None:
    check = setup.profile.check_questions[0].text
    for number in all_options(setup):
        setup.checker.say_no_to(picture(setup, 2, number), FLAG)
        setup.checker.say_no_to(picture(setup, 2, number), check)

    result = setup.station().run(run_intake(after_the_hook(WITH_FLAG)))

    record = pictures_record(result)
    assert len(setup.painter.calls) == setup.profile.settings.pictures.options
    (flag,) = record.flags
    assert flag.what == "no option passed; the closest one was used"
    assert flag.reasons == (f"missed: {FLAG}", f"missed: {check}")


def test_b13_one_missed_profile_check_is_not_a_near_pass(setup: Setup) -> None:
    check = setup.profile.check_questions[0].text
    for number in all_options(setup):
        setup.checker.say_no_to(picture(setup, 2, number), check)

    result = setup.station().run(run_intake(after_the_hook(WITH_FLAG_AND_BACKUP)))

    assert backup_picture(setup, 2, 1) in painted_files(setup)  # it went on to the backup
    assert pictures_record(result).result == "pictures/scene-2-backup-1.png"


def test_b13_one_missed_fact_is_not_a_near_pass(setup: Setup) -> None:
    fact = setup.profile.fact_questions[0].text
    for number in all_options(setup):
        setup.checker.say_no_to(picture(setup, 2, number), fact)

    setup.station().run(run_intake(after_the_hook(WITH_FLAG_AND_BACKUP)))

    assert backup_picture(setup, 2, 1) in painted_files(setup)  # it went on to the backup


def test_b13_an_unanswered_must_show_is_not_a_near_pass(setup: Setup) -> None:
    only_the_must_show = setup.profile.model_copy(
        update={"check_questions": (), "fact_questions": ()}
    )
    for number in all_options(setup):
        setup.checker.no_answer_for(picture(setup, 2, number))

    setup.station(only_the_must_show).run(run_intake(after_the_hook(WITH_FLAG_AND_BACKUP)))

    assert backup_picture(setup, 2, 1) in painted_files(setup)  # it went on to the backup


def test_b13_the_first_near_pass_is_taken_even_when_an_earlier_option_is_as_close(
    setup: Setup,
) -> None:
    check = setup.profile.check_questions[0].text
    setup.checker.say_no_to(picture(setup, 2, 1), check)  # one miss, but a profile check
    for number in range(2, last_option(setup) + 1):
        setup.checker.say_no_to(picture(setup, 2, number), FLAG)  # one miss, the must-show
    for number in range(3, last_option(setup) + 1):
        setup.checker.say_no_to(picture(setup, 2, number), check)  # two misses from option 3 on

    result = setup.station().run(run_intake(after_the_hook(WITH_FLAG)))

    record = pictures_record(result)
    assert record.result == "pictures/scene-2-2.png"
    (flag,) = record.flags
    assert flag.what == "near pass: the closest option missed one must-show question"


def test_b12_the_hook_in_the_backup_gets_every_option_and_only_those_are_ranked(
    setup: Setup,
) -> None:
    check = setup.profile.check_questions[0].text
    for number in all_options(setup):
        setup.checker.say_no_to(picture(setup, 1, number), FLAG)
        setup.checker.say_no_to(picture(setup, 1, number), check)  # every main option misses two
    setup.checker.say_no_to(backup_picture(setup, 1, 2), check)
    setup.checker.rank_as((2, 0, 1))  # of the passing backups 1, 3, 4 the third is best

    result = setup.station().run(run_intake(scenes(WITH_FLAG_AND_BACKUP)))

    options = setup.profile.settings.pictures.options
    every_backup = [backup_picture(setup, 1, number) for number in all_options(setup)]
    assert painted_files(setup)[options:] == every_backup
    (rank_call,) = [call for call in setup.checker.calls if call.method == "rank"]
    assert rank_call.arguments[0] == (
        backup_picture(setup, 1, 1),
        backup_picture(setup, 1, 3),
        backup_picture(setup, 1, 4),
    )
    assert pictures_record(result, 1).result == "pictures/scene-1-backup-4.png"


def test_b13_the_backup_rounds_stop_at_the_first_pass_and_no_scene_waits_for_a_human(
    setup: Setup,
) -> None:
    check = setup.profile.check_questions[0].text
    for number in all_options(setup):
        setup.checker.say_no_to(picture(setup, 2, number), check)

    result = setup.station().run(run_intake(after_the_hook(WITH_FLAG_AND_BACKUP)))

    assert painted_files(setup)[-1] == backup_picture(setup, 2, 1)
    assert pictures_record(result).result == "pictures/scene-2-backup-1.png"


def test_b13_the_backup_text_is_part_of_what_a_picture_is_made_from(setup: Setup) -> None:
    check = setup.profile.check_questions[0].text
    for number in all_options(setup):
        setup.checker.say_no_to(picture(setup, 2, number), FLAG)
        setup.checker.say_no_to(picture(setup, 2, number), check)
    first = setup.station().run(run_intake(after_the_hook(WITH_FLAG_AND_BACKUP)))
    changed = Job(brief=read_brief(scenes("- Image: ship.jpg", f"{WITH_FLAG}\n- Backup: A cat")))
    changed = changed.model_copy(update={"records": first.records})
    paints_before = len(setup.painter.calls)

    setup.station().run(changed)

    # README 114: the main pictures are kept; only the backup, whose text changed, is painted again.
    painted_again = setup.painter.calls[paints_before:]
    assert painted_again
    assert {call.arguments[0] for call in painted_again} == {"A cat"}
    assert all("backup" in Path(str(call.arguments[2])).name for call in painted_again)


def test_b13_backup_options_are_named_in_the_reasons(setup: Setup) -> None:
    check = setup.profile.check_questions[0].text
    for number in all_options(setup):
        setup.checker.say_no_to(picture(setup, 2, number), check)
    setup.painter.make_nothing_for(backup_picture(setup, 2, 1))

    result = setup.station().run(run_intake(after_the_hook(WITH_FLAG_AND_BACKUP)))

    (flag,) = pictures_record(result).flags
    assert flag.reasons == ("backup option 1 could not be painted",)


def test_b94_nothing_painted_in_the_main_or_the_backup_stops_the_run(setup: Setup) -> None:
    options = setup.profile.settings.pictures.options
    for number in all_options(setup):
        setup.painter.make_nothing_for(picture(setup, 2, number))
        setup.painter.make_nothing_for(backup_picture(setup, 2, number))

    with pytest.raises(NothingUsableError, match=f"scene 2.*{2 * options} options"):
        setup.station().run(run_intake(after_the_hook(WITH_FLAG_AND_BACKUP)))


def test_b14_the_report_lists_the_questions_a_near_pass_missed(setup: Setup) -> None:
    for number in all_options(setup):
        setup.checker.say_no_to(picture(setup, 2, number), FLAG)

    job = setup.station().run(run_intake(after_the_hook(WITH_FLAG)))

    text = report_text(job.model_copy(update={"started_at": None}), timedelta(minutes=1))
    assert "near pass: the closest option missed one must-show question" in text
    assert f"missed: {FLAG}" in text


# --- A painted picture is kept as soon as it is painted (T6.6, README 114) ---


def note_of(setup: Setup, scene: int, option: int) -> Path:
    return picture(setup, scene, option).with_name(f"scene-{scene}-{option}.png.json")


class StoppingPainter(FakeImageGenerator):
    """A painter that paints some pictures and then stops, as a crash in the middle would."""

    def __init__(self, paints_before_the_stop: int) -> None:
        super().__init__()
        self._paints_left = paints_before_the_stop

    def generate(self, description: str, style_prompt: str, output_path: Path) -> bool:
        if self._paints_left == 0:
            raise TemporaryError("the painter stopped")
        self._paints_left -= 1
        return super().generate(description, style_prompt, output_path)


THREE_SCENES = after_the_hook("- Picture: A ship", "- Picture: A boat", "- Picture: A sea")


def painted_descriptions(painter: FakeImageGenerator) -> list[object]:
    return [call.arguments[0] for call in painter.calls]


def start_a_new_painter(setup: Setup) -> None:
    """The next run has a painter that remembers nothing, as after a restart."""
    setup.painter = FakeImageGenerator()


def test_114_a_note_is_written_beside_each_painted_option(setup: Setup) -> None:
    setup.station().run(run_intake(after_the_hook("- Picture: A ship")))

    assert "A ship" in note_of(setup, 2, 1).read_text(encoding="utf-8")


def test_114_a_run_stopped_in_the_middle_of_painting_keeps_every_painted_picture(
    setup: Setup,
) -> None:
    setup.painter = StoppingPainter(paints_before_the_stop=2)
    with pytest.raises(TemporaryError):
        setup.station().run(run_intake(THREE_SCENES))
    start_a_new_painter(setup)

    result = setup.station().run(run_intake(THREE_SCENES))

    assert painted_descriptions(setup.painter) == ["A sea"]
    assert pictures_record(result, 4).result == "pictures/scene-4-1.png"
    assert pictures_record(result, 2).result == "pictures/scene-2-1.png"


def test_114_a_run_stopped_while_checking_keeps_every_painted_picture(setup: Setup) -> None:
    setup.checker.fail_next(TemporaryError("the vision model stopped"))
    with pytest.raises(TemporaryError):
        setup.station().run(run_intake(THREE_SCENES))
    start_a_new_painter(setup)

    result = setup.station().run(run_intake(THREE_SCENES))

    assert setup.painter.calls == []
    assert pictures_record(result, 3).result == "pictures/scene-3-1.png"


def test_114_a_changed_description_paints_that_option_again(setup: Setup) -> None:
    setup.station().run(run_intake(after_the_hook("- Picture: A ship", "- Picture: A boat")))
    start_a_new_painter(setup)

    setup.station().run(run_intake(after_the_hook("- Picture: A ship", "- Picture: A big boat")))

    assert painted_descriptions(setup.painter) == ["A big boat"]


def test_114_a_changed_style_paints_again(setup: Setup) -> None:
    setup.station().run(run_intake(after_the_hook("- Picture: A ship")))
    start_a_new_painter(setup)
    new_style = setup.profile.model_copy(update={"picture_style": "Oil paint, dark."})

    setup.station(new_style).run(run_intake(after_the_hook("- Picture: A ship")))

    assert painted_descriptions(setup.painter) == ["A ship"]


def test_114_a_changed_image_generator_option_paints_again(setup: Setup) -> None:
    setup.station().run(run_intake(after_the_hook("- Picture: A ship")))
    start_a_new_painter(setup)
    adapters = dict(setup.profile.settings.adapters)
    chosen = adapters[ToolPort.IMAGE_GENERATOR]
    adapters[ToolPort.IMAGE_GENERATOR] = chosen.model_copy(
        update={"options": {**chosen.options, "size": "bigger"}}
    )
    settings = setup.profile.settings.model_copy(update={"adapters": adapters})
    other = setup.profile.model_copy(update={"settings": settings})

    setup.station(other).run(run_intake(after_the_hook("- Picture: A ship")))

    assert painted_descriptions(setup.painter) == ["A ship"]


def test_114_a_changed_checker_checks_again_without_painting(setup: Setup) -> None:
    setup.station().run(run_intake(after_the_hook("- Picture: A ship")))
    start_a_new_painter(setup)
    checks_before = len(setup.checker.calls)
    changed = setup.profile.model_copy(update={"picture_check": "Be stricter."})

    setup.station(changed).run(run_intake(after_the_hook("- Picture: A ship")))

    assert setup.painter.calls == []
    assert len(setup.checker.calls) > checks_before


def damage_the_picture(setup: Setup) -> None:
    picture(setup, 2, 1).write_bytes(b"someone repainted it")


def cut_the_picture_short(setup: Setup) -> None:
    picture(setup, 2, 1).write_bytes(picture(setup, 2, 1).read_bytes()[:3])


def delete_the_picture(setup: Setup) -> None:
    picture(setup, 2, 1).unlink()


def delete_the_note(setup: Setup) -> None:
    note_of(setup, 2, 1).unlink()


def break_the_note(setup: Setup) -> None:
    note_of(setup, 2, 1).write_text("{not json", encoding="utf-8")


def reshape_the_note(setup: Setup) -> None:
    note_of(setup, 2, 1).write_text('{"fingerprint": 7}', encoding="utf-8")


def spoil_the_note_bytes(setup: Setup) -> None:
    note_of(setup, 2, 1).write_bytes(b"\xff\xfe\x00")


@pytest.mark.parametrize(
    "spoil",
    [
        damage_the_picture,
        cut_the_picture_short,
        delete_the_picture,
        delete_the_note,
        break_the_note,
        reshape_the_note,
        spoil_the_note_bytes,
    ],
)
def test_114_a_changed_or_missing_file_or_a_bad_note_paints_again(
    setup: Setup, spoil: Callable[[Setup], None]
) -> None:
    setup.station().run(run_intake(after_the_hook("- Picture: A ship")))
    spoil(setup)
    start_a_new_painter(setup)

    setup.station().run(run_intake(after_the_hook("- Picture: A ship")))

    assert painted_descriptions(setup.painter) == ["A ship"]


def test_114_an_old_note_never_matches_a_new_file_written_after_it(setup: Setup) -> None:
    """A repaint that is cut off leaves the old note beside a different file: it must not match."""
    setup.station().run(run_intake(after_the_hook("- Picture: A ship")))
    picture(setup, 2, 1).write_bytes(b"half of a new painting")
    start_a_new_painter(setup)

    setup.station().run(run_intake(after_the_hook("- Picture: A ship")))

    assert painted_descriptions(setup.painter) == ["A ship"]
    assert picture(setup, 2, 1).read_bytes() == b"A ship"


def test_114_main_and_backup_options_are_never_mixed_up(setup: Setup) -> None:
    check = setup.profile.check_questions[0].text
    for number in all_options(setup):
        setup.checker.say_no_to(picture(setup, 2, number), FLAG)
        setup.checker.say_no_to(picture(setup, 2, number), check)
    setup.station().run(run_intake(after_the_hook(WITH_FLAG_AND_BACKUP)))
    start_a_new_painter(setup)

    setup.station().run(run_intake(after_the_hook(WITH_FLAG_AND_BACKUP)))

    assert setup.painter.calls == []
    backup_note = picture(setup, 2, 1).with_name("scene-2-backup-1.png.json")
    assert "A boat" in backup_note.read_text(encoding="utf-8")
    assert "A ship" in note_of(setup, 2, 1).read_text(encoding="utf-8")
    # a main note carried over to the backup's place is not accepted for the backup
    backup_note.write_text(note_of(setup, 2, 1).read_text(encoding="utf-8"), encoding="utf-8")
    start_a_new_painter(setup)

    setup.station().run(run_intake(after_the_hook(WITH_FLAG_AND_BACKUP)))

    assert painted_descriptions(setup.painter) == ["A boat"]


def test_114_an_option_that_could_not_be_painted_is_asked_again(setup: Setup) -> None:
    setup.painter.make_nothing_for(picture(setup, 2, 1))
    setup.station().run(run_intake(after_the_hook("- Picture: A ship")))
    assert not note_of(setup, 2, 1).exists()
    start_a_new_painter(setup)

    result = setup.station().run(run_intake(after_the_hook("- Picture: A ship")))

    assert painted_descriptions(setup.painter) == ["A ship"]
    assert pictures_record(result).result == "pictures/scene-2-1.png"


def test_114_b23_supplied_images_get_no_note_and_are_left_alone(setup: Setup) -> None:
    setup.station().run(run_intake(scenes("- Image: ship.jpg", "- Image: ship.jpg")))

    assert setup.painter.calls == []
    assert list(setup.video_folder.rglob("*.json")) == []
    assert (setup.video_folder / "ship.jpg").read_bytes() == b"ship"


# --- A finished scene follows its picture file (README 114: delete the file to paint again) ---


def checked_files(setup: Setup, calls_before: int) -> set[object]:
    return {call.arguments[0] for call in setup.checker.calls[calls_before:]}


def test_114_a_deleted_chosen_picture_paints_that_scene_alone(setup: Setup) -> None:
    first = setup.station().run(run_intake(THREE_SCENES))
    picture(setup, 3, 1).unlink()
    start_a_new_painter(setup)
    checks_before = len(setup.checker.calls)

    second = setup.station().run(first)

    assert painted_descriptions(setup.painter) == ["A boat"]
    assert checked_files(setup, checks_before) == {picture(setup, 3, 1)}
    assert picture(setup, 3, 1).exists()
    assert pictures_record(second, 2) == pictures_record(first, 2)


def test_114_a_replaced_chosen_picture_is_painted_again(setup: Setup) -> None:
    first = setup.station().run(run_intake(THREE_SCENES))
    picture(setup, 3, 1).write_bytes(b"another file")
    start_a_new_painter(setup)

    second = setup.station().run(first)

    assert painted_descriptions(setup.painter) == ["A boat"]
    assert picture(setup, 3, 1).read_bytes() == b"A boat"
    assert pictures_record(second, 2) == pictures_record(first, 2)


def test_114_b90_an_unchanged_finished_run_paints_and_checks_nothing(setup: Setup) -> None:
    first = setup.station().run(run_intake(THREE_SCENES))
    start_a_new_painter(setup)
    checks_before = len(setup.checker.calls)

    second = setup.station().run(first)

    assert setup.painter.calls == []
    assert len(setup.checker.calls) == checks_before
    assert second == first


def test_114_the_record_holds_the_fingerprint_of_the_chosen_picture(setup: Setup) -> None:
    result = setup.station().run(run_intake(after_the_hook("- Picture: A ship")))

    record = pictures_record(result)
    assert f"file.{record.result}" in record.made_from


def test_114_an_unchosen_option_deleted_later_changes_nothing(setup: Setup) -> None:
    setup.checker.say_no_to(picture(setup, 2, 1), setup.profile.check_questions[0].text)
    first = setup.station().run(run_intake(after_the_hook("- Picture: A ship")))
    assert pictures_record(first).result == "pictures/scene-2-2.png"
    picture(setup, 2, 1).unlink()
    start_a_new_painter(setup)
    checks_before = len(setup.checker.calls)

    second = setup.station().run(first)

    assert setup.painter.calls == []
    assert len(setup.checker.calls) == checks_before
    assert second == first


def test_114_a_record_without_a_picture_fingerprint_is_worked_on_once_more(setup: Setup) -> None:
    first = setup.station().run(run_intake(after_the_hook("- Picture: A ship")))
    record = pictures_record(first)
    old_made_from = {
        key: value for key, value in record.made_from.items() if not key.startswith("file.")
    }
    old = first.with_record(record.model_copy(update={"made_from": old_made_from}))
    start_a_new_painter(setup)
    checks_before = len(setup.checker.calls)

    again = setup.station().run(old)

    assert setup.painter.calls == []  # the kept paintings still match their notes
    assert len(setup.checker.calls) > checks_before
    assert f"file.{pictures_record(again).result}" in pictures_record(again).made_from


def test_a_hook_that_is_not_ranked_stops_at_its_first_pass(setup: Setup) -> None:
    """README 115: `rank_hook = false` makes the hook an ordinary scene."""
    pictures = setup.profile.settings.pictures.model_copy(update={"rank_hook": False})
    settings = setup.profile.settings.model_copy(update={"pictures": pictures})
    profile = setup.profile.model_copy(update={"settings": settings})
    setup.checker.say_no_to(picture(setup, 1, 1), setup.profile.check_questions[0].text)

    result = setup.station(profile).run(run_intake(scenes("- Picture: A ship")))

    assert pictures_record(result, 1).result == "pictures/scene-1-2.png"
    assert len(setup.painter.calls) == 2
    assert all(call.method != "rank" for call in setup.checker.calls)


def with_paper(setup: Setup) -> Profile:
    pictures = setup.profile.settings.pictures.model_copy(update={"paper_colour": "#F5EAD6"})
    settings = setup.profile.settings.model_copy(update={"pictures": pictures})
    return setup.profile.model_copy(update={"settings": settings})


def test_a_painting_with_bare_paper_at_its_edges_does_not_pass(setup: Setup) -> None:
    """README 116: the next option is painted, as after any other bad answer."""
    setup.inspector.paint_flat(picture(setup, 2, 1), (245, 234, 214))

    result = setup.station(with_paper(setup)).run(run_intake(after_the_hook("- Picture: A ship")))

    record = pictures_record(result)
    assert record.result == "pictures/scene-2-2.png"
    assert [option.passed for option in record.picture_options] == [False, True]
    assert (EDGE_QUESTION, False) in [
        (answer.question, answer.answer) for answer in record.picture_options[0].answers
    ]
    assert record.made_from["pictures.paper_colour"] == "#F5EAD6"


def test_a_profile_that_names_no_paper_does_not_look_at_the_edges(setup: Setup) -> None:
    setup.inspector.paint_flat(picture(setup, 2, 1), (245, 234, 214))

    record = pictures_record(setup.station().run(run_intake(after_the_hook("- Picture: A ship"))))

    assert record.result == "pictures/scene-2-1.png"
    assert "pictures.paper_colour" not in record.made_from


def test_on_a_tie_the_closest_is_the_one_that_breaks_no_page_rule(setup: Setup) -> None:
    """README 118: a missing detail of the brief is better than, say, a face on a faceless page."""
    page_rule = setup.profile.check_questions[0].text
    for option in range(1, 5):
        setup.checker.say_no_to(picture(setup, 2, option), page_rule)
        backup = setup.video_folder / "pictures" / f"scene-2-backup-{option}.png"
        setup.checker.say_no_to(backup, "Is it pouring?")
    brief = after_the_hook("- Picture: A ship\n- Backup: A boat\n- Must show: Is it pouring?")

    record = pictures_record(setup.station().run(run_intake(brief)))

    assert record.result == "pictures/scene-2-backup-1.png"
    assert record.flags[0].what == "no option passed; the closest one was used"


# --- B110: each picture says what happened to it ---


def test_b110_a_picture_kept_from_an_earlier_stopped_run_says_kept(setup: Setup) -> None:
    """A fresh job (no records) after a run whose pictures were kept: nothing is painted again."""
    brief = run_intake(after_the_hook("- Picture: A ship"))
    setup.station().run(brief)
    setup.progress.lines.clear()

    setup.station().run(brief)

    assert setup.progress.lines == [
        "scene 2, option 1: kept from an earlier run (picture 1 of 1)",
        "checking 1 picture",
    ]


def test_b110_an_option_the_painter_could_not_make_says_so_and_is_not_checked(
    setup: Setup,
) -> None:
    setup.painter.make_nothing_for(picture(setup, 2, 1))

    setup.station().run(run_intake(after_the_hook("- Picture: A ship")))

    assert setup.progress.lines[:3] == [
        "scene 2, option 1: not made (picture 1 of 1)",
        "scene 2, option 2: painted (picture 1 of 1)",
        "checking 1 picture",
    ]


def test_b110_a_supplied_image_and_a_finished_scene_say_nothing(setup: Setup) -> None:
    job = setup.station().run(run_intake(after_the_hook("- Picture: A ship")))
    setup.progress.lines.clear()

    setup.station().run(job)

    assert setup.progress.lines == []


def test_b110_a_backup_round_says_backup_option_and_its_checking(setup: Setup) -> None:
    check = setup.profile.check_questions[0].text
    for number in all_options(setup):
        setup.checker.say_no_to(picture(setup, 2, number), check)
    setup.progress.lines.clear()

    setup.station().run(run_intake(after_the_hook(WITH_FLAG_AND_BACKUP)))

    lines = setup.progress.lines
    at = lines.index("scene 2, backup option 1: painted (picture 1 of 1)")
    assert lines[at + 1] == "checking 1 picture"
