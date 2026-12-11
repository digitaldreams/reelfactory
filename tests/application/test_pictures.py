"""Tests for the Pictures station: B11-B14, B17, B19, B22, B23, B24, B90, B94 (station side)."""

from datetime import timedelta
from pathlib import Path

import pytest

from reelfactory.adapters.fakes import FakeImageGenerator, FakeProjectFiles, FakeVisionModel
from reelfactory.adapters.fakes.fake_tool import Call
from reelfactory.adapters.local_disk.project_files import LocalDiskProjectFiles
from reelfactory.application.brief_reader import read_brief
from reelfactory.application.intake import run_intake
from reelfactory.application.pictures import PicturesStation
from reelfactory.application.profile_loader import load_profile
from reelfactory.application.report import report_text
from reelfactory.application.station import StationRunner
from reelfactory.domain.errors import BriefWrongError, NothingUsableError
from reelfactory.domain.job import Job, PictureDescription, Station, StationRecord
from reelfactory.domain.picture_questions import QuestionKind
from reelfactory.domain.profile import PROFILE_FILES, Profile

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
        project = {
            root / "profiles" / "sample" / path: (SAMPLE / path).read_bytes()
            for path in PROFILE_FILES
        }
        project[root / "videos" / "demo" / "ship.jpg"] = b"ship"
        self.files = FakeProjectFiles(root, project)
        self.video_folder = root / "videos" / "demo"
        self.profile = load_profile("sample", self.files.read_profile("sample"))
        # The ranking tests name options by place (one of four passing ones); they assume this.
        assert self.profile.settings.pictures.options == 4
        self.shared_calls: list[Call] = []
        self.painter = FakeImageGenerator(shared_calls=self.shared_calls)
        self.checker = FakeVisionModel(shared_calls=self.shared_calls)

    def station(self, profile: Profile | None = None) -> PicturesStation:
        return PicturesStation(
            self.painter, self.checker, profile or self.profile, self.video_folder, self.files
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
    setup.files.files[setup.video_folder / "ship.jpg"] = b"a new ship"

    second = setup.station().run(first)

    assert second != first
    assert second.record_for(1, Station.PICTURES) != first.record_for(1, Station.PICTURES)


def test_a_supplied_image_that_is_nowhere_is_a_wrong_brief_like_validate_says(
    setup: Setup,
) -> None:
    with pytest.raises(BriefWrongError, match=r"scene 1: image 'gone\.jpg' was not found"):
        setup.station().run(run_intake(scenes("- Image: gone.jpg")))


def test_the_station_names_the_tools_it_used_and_releases_none(setup: Setup) -> None:
    station: StationRunner = setup.station()
    station.run(run_intake(after_the_hook("- Picture: A ship")))

    assert station.tools_used == (setup.painter, setup.checker)
    assert setup.painter.release_count == setup.checker.release_count == 0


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
    check = setup.profile.check_questions[0]
    setup.checker.say_no_to(picture(setup, 2, 1), check)

    result = setup.station().run(run_intake(after_the_hook("- Picture: A ship")))

    record = pictures_record(result)
    assert record.result == "pictures/scene-2-2.png"
    assert len(setup.painter.calls) == 2
    assert [option.passed for option in record.picture_options] == [False, True]
    assert record.flags == ()


def test_b24_all_paints_come_before_all_checks_in_a_round(setup: Setup) -> None:
    setup.station().run(run_intake(after_the_hook("- Picture: A ship", "- Picture: A boat")))

    methods = [call.method for call in setup.shared_calls]
    assert methods == ["generate", "generate", *["answer_yes_no"] * 4]  # 2 scenes x checks, facts


def test_b24_only_the_scenes_without_a_pass_are_painted_in_the_next_round(setup: Setup) -> None:
    check = setup.profile.check_questions[0]
    setup.checker.say_no_to(picture(setup, 3, 1), check)

    setup.station().run(run_intake(after_the_hook("- Picture: A ship", "- Picture: A boat")))

    painted = [call.arguments[2] for call in setup.painter.calls]
    assert painted == [picture(setup, 2, 1), picture(setup, 3, 1), picture(setup, 3, 2)]
    # Round 1: two paints, four checks. Round 2: one paint (scene 3 only), two checks.
    methods = [call.method for call in setup.shared_calls]
    assert methods == [
        *["generate"] * 2,
        *["answer_yes_no"] * 4,
        "generate",
        *["answer_yes_no"] * 2,
    ]


def test_b17_station_side_checks_and_facts_are_asked_in_separate_calls_with_the_description(
    setup: Setup,
) -> None:
    scene_text = after_the_hook("- Picture: A ship\n- Must show: A flag")
    setup.station().run(run_intake(scene_text))

    asked = setup.checker.calls
    assert [call.arguments[4] for call in asked] == [QuestionKind.CHECK, QuestionKind.FACT]
    assert asked[0].arguments[1] == ("A flag", *setup.profile.check_questions)
    assert asked[1].arguments[1] == setup.profile.fact_questions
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
    miss = setup.profile.check_questions[0]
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
    first, second = setup.profile.check_questions[:2]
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
    check = setup.profile.check_questions[0]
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
    check = setup.profile.check_questions[0]
    setup.painter.make_nothing_for(picture(setup, 2, 1))
    for number in range(2, setup.profile.settings.pictures.options + 1):
        setup.checker.say_no_to(picture(setup, 2, number), check)

    result = setup.station().run(run_intake(after_the_hook("- Picture: A ship")))

    (flag,) = pictures_record(result).flags
    assert "option 1 could not be painted" in flag.reasons


def test_a_changed_question_or_option_count_makes_the_picture_again(setup: Setup) -> None:
    first = setup.station().run(run_intake(after_the_hook("- Picture: A ship")))
    changed = setup.profile.model_copy(
        update={"check_questions": (*setup.profile.check_questions, "Is it new?")}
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

    setup.station(changed).run(first)
    assert len(setup.painter.calls) == 2
    setup.station(more_options).run(first)
    assert len(setup.painter.calls) == 3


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
    setup.checker.say_no_to(picture(setup, 1, 2), setup.profile.check_questions[0])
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
    check = setup.profile.check_questions[0]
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
    check = setup.profile.check_questions[0]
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
    check, other = setup.profile.check_questions[:2]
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
    check, other = setup.profile.check_questions[:2]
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
    check = setup.profile.check_questions[0]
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
    check = setup.profile.check_questions[0]
    for number in all_options(setup):
        setup.checker.say_no_to(picture(setup, 2, number), check)

    result = setup.station().run(run_intake(after_the_hook(WITH_FLAG_AND_BACKUP)))

    assert backup_picture(setup, 2, 1) in painted_files(setup)  # it went on to the backup
    assert pictures_record(result).result == "pictures/scene-2-backup-1.png"


def test_b13_one_missed_fact_is_not_a_near_pass(setup: Setup) -> None:
    fact = setup.profile.fact_questions[0]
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
    check = setup.profile.check_questions[0]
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
    check = setup.profile.check_questions[0]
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
    check = setup.profile.check_questions[0]
    for number in all_options(setup):
        setup.checker.say_no_to(picture(setup, 2, number), check)

    result = setup.station().run(run_intake(after_the_hook(WITH_FLAG_AND_BACKUP)))

    assert painted_files(setup)[-1] == backup_picture(setup, 2, 1)
    assert pictures_record(result).result == "pictures/scene-2-backup-1.png"


def test_b13_the_backup_text_is_part_of_what_a_picture_is_made_from(setup: Setup) -> None:
    first = setup.station().run(run_intake(after_the_hook(WITH_FLAG_AND_BACKUP)))
    changed = Job(brief=read_brief(scenes("- Image: ship.jpg", f"{WITH_FLAG}\n- Backup: A cat")))
    changed = changed.model_copy(update={"records": first.records})

    setup.station().run(changed)

    assert painted_files(setup).count(picture(setup, 2, 1)) == 2


def test_b13_backup_options_are_named_in_the_reasons(setup: Setup) -> None:
    check = setup.profile.check_questions[0]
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
