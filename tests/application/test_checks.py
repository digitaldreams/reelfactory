"""Tests for the taste checks (B07): a brief triggers each, and the profile sets the limit."""

import pytest

from reelfactory.application.brief_reader import read_brief
from reelfactory.application.checks import (
    CHECKS,
    check_settings_problems,
    contains_inside_a_word,
    descriptions_of,
    run_checks,
    starts_a_word,
)
from reelfactory.domain.brief import Brief
from reelfactory.domain.profile import CheckSettings
from reelfactory.domain.validation import ValidationWarning

FRONT = '+++\nschema = 1\nid = "demo"\nprofile = "sample"\ntitle = "{title}"\n+++\n'
SCENE = "## Scene {n}\n- Line: {line}\n{extra}"
FACT = (
    "## Facts and sources\n| Claim | Source | Sure? |\n|---|---|---|\n| A | https://x.org | yes |\n"
)
PICTURE = "- Picture: A ship at sea\n- Backup: A boat\n"


def brief_of(
    *,
    title: str = "Coffee",
    lines: tuple[str, ...] = ("One two three four.",),
    extra: str = PICTURE,
) -> Brief:
    scenes = [SCENE.format(n=n, line=line, extra=extra) for n, line in enumerate(lines, start=1)]
    return read_brief(FRONT.format(title=title) + "\n" + "\n".join(scenes) + "\n" + FACT)


def warnings_of(brief: Brief, name: str, **settings: object) -> tuple[ValidationWarning, ...]:
    return run_checks(brief, {name: CheckSettings.model_validate(settings)})


def cameras_of(*moves: str | None) -> Brief:
    """A brief with one scene for each move; None is a scene with no Camera line."""
    lines = tuple("One." for _ in moves)
    scenes = [
        SCENE.format(n=n, line=line, extra=PICTURE + (f"- Camera: {move}\n" if move else ""))
        for n, (line, move) in enumerate(zip(lines, moves, strict=True), start=1)
    ]
    return read_brief(FRONT.format(title="Coffee") + "\n" + "\n".join(scenes) + "\n" + FACT)


# One brief for each check that makes it warn: "each check has a sample brief that triggers it".
TRIGGERS = [
    ("words_per_voice_line", brief_of(lines=("a b c d e f",)), {"max": 5}, 1),
    ("words_in_title", brief_of(title="A very long title"), {"max": 3}, None),
    ("shots_per_video", brief_of(lines=("One.", "Two.", "Three.")), {"max": 2}, None),
    ("labels_per_scene", brief_of(extra=PICTURE + "- Text: A\n- Text: B\n"), {"max": 1}, 1),
    (
        "must_show_per_picture",
        brief_of(extra=PICTURE + "- Must show: a?\n- Must show: b?\n"),
        {"max": 1},
        1,
    ),
    (
        "moving_scenes_per_video",
        brief_of(lines=("One.", "Two."), extra=PICTURE + "- Motion: mist\n"),
        {"max": 1},
        None,
    ),
    (
        "scenes_with_effects",
        brief_of(lines=("One.", "Two."), extra=PICTURE + "- Effect: steam (5, 5, 5)\n"),
        {"max": 1},
        None,
    ),
    (
        "effect_kinds_per_scene",
        brief_of(
            extra=PICTURE
            + "- Effect: steam (5, 5, 5)\n- Effect: light (5, 5) @ 1s\n- Effect: steam (9, 9, 9)\n"
        ),
        {"max": 1},
        1,
    ),
    (
        "scenes_with_changes",
        brief_of(lines=("One.", "Two."), extra=PICTURE + "- Change: the cup is full @ 1s\n"),
        {"max": 1},
        None,
    ),
    (
        "changing_scenes_in_a_row",
        brief_of(lines=("One.", "Two."), extra=PICTURE + "- Change: the cup is full @ 1s\n"),
        {"max": 1},
        None,
    ),
    (
        "changes_per_scene",
        brief_of(extra=PICTURE + "- Change: the cup is full @ 1s\n- Change: it is empty @ 2s\n"),
        {"max": 1},
        1,
    ),
    ("no_effect_change_or_sound", brief_of(extra=PICTURE + "- Camera: crane\n"), {}, None),
    ("effects_without_places", brief_of(extra=PICTURE + "- Effect: steam\n"), {}, 1),
    (
        "special_moves_per_video",
        cameras_of("pan left", "crane"),
        {"max": 1, "words": ["pan left", "crane"]},
        None,
    ),
    ("cranes_per_video", cameras_of("crane"), {"max": 0, "words": ["crane"]}, None),
    (
        "opposite_moves_in_a_row",
        cameras_of("pan left", "pan right"),
        {"words": ["pan left, pan right"]},
        2,
    ),
    ("picture_without_backup", brief_of(extra="- Picture: A ship\n"), {}, 1),
    ("flagged_words", brief_of(extra="- Picture: A NEON sign\n"), {"words": ["neon"]}, 1),
    (
        "question_words",
        brief_of(extra=PICTURE + "- Must show: How many beans are there?\n"),
        {"words": ["how many"]},
        1,
    ),
    (
        "printed_words",
        brief_of(extra="- Picture: A shop sign\n"),
        {"words": ["sign"]},
        1,
    ),
]


@pytest.mark.parametrize(("name", "brief", "settings", "scene"), TRIGGERS)
def test_b07_each_check_has_a_brief_that_triggers_it(
    name: str, brief: Brief, settings: dict[str, object], scene: int | None
) -> None:
    (warning,) = warnings_of(brief, name, **settings)
    assert warning.check == name
    assert warning.scene_number == scene


def test_b07_every_brief_check_the_engine_knows_is_in_the_trigger_table() -> None:
    brief_checks = {name for name, known in CHECKS.items() if known.on_brief is not None}
    assert {name for name, *_ in TRIGGERS} == brief_checks


@pytest.mark.parametrize(("name", "brief", "settings", "scene"), TRIGGERS)
def test_b07_a_check_that_is_off_gives_nothing(
    name: str, brief: Brief, settings: dict[str, object], scene: int | None
) -> None:
    assert warnings_of(brief, name, on=False, **settings) == ()


@pytest.mark.parametrize(
    ("name", "brief", "strict", "loose"),
    [
        ("words_per_voice_line", brief_of(lines=("a b c d e f",)), {"max": 5}, {"max": 30}),
        ("words_in_title", brief_of(title="A very long title"), {"max": 3}, {"max": 30}),
        ("shots_per_video", brief_of(lines=("One.", "Two.")), {"max": 1}, {"max": 9}),
        ("labels_per_scene", brief_of(extra=PICTURE + "- Text: A\n"), {"max": 0}, {"max": 4}),
        (
            "must_show_per_picture",
            brief_of(extra=PICTURE + "- Must show: a?\n"),
            {"max": 0},
            {"max": 4},
        ),
        (
            "moving_scenes_per_video",
            brief_of(extra=PICTURE + "- Motion: mist\n"),
            {"max": 0},
            {"max": 9},
        ),
        ("words_per_voice_line", brief_of(lines=("a b",)), {"min": 3}, {"min": 2}),
        ("words_in_title", brief_of(title="Coffee"), {"min": 2}, {"min": 1}),
        ("shots_per_video", brief_of(), {"min": 2}, {"min": 1}),
        ("labels_per_scene", brief_of(), {"min": 1}, {"min": 0}),
        ("must_show_per_picture", brief_of(), {"min": 1}, {"min": 0}),
    ],
)
def test_b07_changing_the_profile_limit_changes_the_result(
    name: str, brief: Brief, strict: dict[str, float], loose: dict[str, float]
) -> None:
    assert len(warnings_of(brief, name, **strict)) == 1
    assert warnings_of(brief, name, **loose) == ()


def test_b07_the_message_names_what_was_found_and_the_limit() -> None:
    (warning,) = warnings_of(brief_of(lines=("a b c d e f",)), "words_per_voice_line", max=5)
    assert warning.message == "6 words, the most is 5"
    (warning,) = warnings_of(brief_of(lines=("a b",)), "words_per_voice_line", min=3)
    assert warning.message == "2 words, the least is 3"


@pytest.mark.parametrize(
    "extra",
    [
        "- Sound: pour\n",
        "- Effect: steam\n",
        "- Change: the cup is full @ 1s\n",
        "- Motion: mist\n",
        "- Traveller: cup.png\n- Stop: A (5, 5) @ 0s\n- Stop: B (9, 9) @ 1s\n",
    ],
)
def test_b108_one_scene_where_something_happens_is_enough(extra: str) -> None:
    scenes = SCENE.format(n=1, line="One.", extra=PICTURE)
    scenes += "\n" + SCENE.format(n=2, line="Two.", extra=PICTURE + extra)
    brief = read_brief(FRONT.format(title="Coffee") + "\n" + scenes + "\n" + FACT)

    assert warnings_of(brief, "no_effect_change_or_sound") == ()


def test_b108_a_calm_reel_gets_one_reminder_for_the_whole_video() -> None:
    brief = brief_of(lines=("One.", "Two.", "Three."))
    (warning,) = warnings_of(brief, "no_effect_change_or_sound")
    assert warning.scene_number is None
    assert "leave it so" in warning.message


def test_b07_each_scene_is_judged_on_its_own() -> None:
    brief = brief_of(lines=("a b c d e f", "a", "a b c d e f g"))
    warnings = warnings_of(brief, "words_per_voice_line", max=5)
    assert [warning.scene_number for warning in warnings] == [1, 3]


def test_b07_bangla_words_are_counted_by_spaces() -> None:
    brief = brief_of(lines=("কফি আসে অনেক দূর থেকে",))
    (warning,) = warnings_of(brief, "words_per_voice_line", max=4)
    assert warning.message == "5 words, the most is 4"


def test_b07_flagged_words_match_a_phrase_and_a_backup_ignoring_case() -> None:
    brief = brief_of(extra="- Picture: A ship\n- Backup: Bright Neon Lights\n")
    (warning,) = warnings_of(brief, "flagged_words", words=["neon lights", "unicorn"])
    assert "neon lights" in warning.message


QUESTION = "- Must show: How many beans are there?\n"


def test_b07_question_words_name_the_question_and_the_word() -> None:
    brief = brief_of(extra=PICTURE + QUESTION)
    (warning,) = warnings_of(brief, "question_words", words=["HOW MANY"])
    assert warning.message == (
        "the must-show question 'How many beans are there?' has the word 'HOW MANY', "
        "which a picture checker cannot judge well"
    )


def test_b07_question_words_change_with_the_profile_words() -> None:
    brief = brief_of(extra=PICTURE + QUESTION)
    assert len(warnings_of(brief, "question_words", words=["how many"])) == 1
    assert warnings_of(brief, "question_words", words=["blur"]) == ()


def test_b07_question_words_read_only_the_questions_and_work_in_bangla() -> None:
    quiet = brief_of(extra="- Picture: How many beans\n- Backup: How many\n")
    assert warnings_of(quiet, "question_words", words=["how many"]) == ()
    bangla = brief_of(extra=PICTURE + "- Must show: কয়টি দানা আছে?\n")
    (warning,) = warnings_of(bangla, "question_words", words=["কয়টি"])
    assert "'কয়টি'" in warning.message


def test_b07_printed_words_read_the_picture_and_the_backup() -> None:
    brief = brief_of(extra="- Picture: A ship\n- Backup: A Newspaper on a table\n")
    (warning,) = warnings_of(brief, "printed_words", words=["newspaper", "logo"])
    assert warning.message == (
        "the picture description has the word 'newspaper', "
        "which a painter draws badly (text and printed things)"
    )


def test_b07_printed_words_change_with_the_profile_words_and_work_in_bangla() -> None:
    brief = brief_of(extra="- Picture: দোকানের সাইনবোর্ড\n- Backup: A boat\n")
    assert len(warnings_of(brief, "printed_words", words=["সাইনবোর্ড"])) == 1
    assert warnings_of(brief, "printed_words", words=["logo"]) == ()


@pytest.mark.parametrize("name", ["question_words", "printed_words"])
def test_b07_the_word_checks_need_a_list_of_words(name: str) -> None:
    problems = check_settings_problems({name: CheckSettings()})
    assert problems == [f"checks.{name}: needs a list of words"]


def library_warnings(
    scenes: set[int], count: int = 4, **settings: object
) -> tuple[tuple[int | None, str], ...]:
    brief = brief_of(lines=tuple("One." for _ in range(count)))
    checks = {"library_pictures": CheckSettings.model_validate(settings)}
    return tuple(
        (warning.scene_number, warning.message)
        for warning in run_checks(brief, checks, frozenset(scenes))
    )


def test_b07_library_pictures_over_the_max_warn_once_for_the_whole_video() -> None:
    assert library_warnings({2, 3, 4, 5}, count=5, max=3) == (
        (None, "4 scenes with a library picture, the most is 3"),
    )


def test_b07_library_pictures_in_scene_one_always_warn_even_under_the_max() -> None:
    (scene_number, message) = library_warnings({1}, max=3)[0]
    assert scene_number == 1
    assert message.startswith("the hook (scene 1) uses a library picture")


def test_b07_library_pictures_warn_for_both_when_both_happen() -> None:
    warnings = library_warnings({1, 2, 3, 4}, max=3)
    assert [scene_number for scene_number, _ in warnings] == [None, 1]


def test_b07_library_pictures_change_with_the_profile_max_and_off_gives_nothing() -> None:
    assert len(library_warnings({2, 3}, max=1)) == 1
    assert library_warnings({2, 3}, max=2) == ()
    assert library_warnings({1, 2, 3, 4}, on=False, max=1) == ()


SPECIAL = ["pan left", "pan right", "crane"]


def test_b52_too_many_special_moves_warn_with_the_count_the_max_and_the_scenes() -> None:
    brief = cameras_of("pan left", "crane", "slow push in", "pan right")
    (warning,) = warnings_of(brief, "special_moves_per_video", max=2, words=SPECIAL)
    assert warning.scene_number is None
    assert warning.message == "3 special camera moves, the most is 2 (scenes 1, 2, 4)"


def test_b52_a_calm_reel_gets_no_special_moves_warning() -> None:
    brief = cameras_of("pan left", "slow push in", None, "crane")
    assert warnings_of(brief, "special_moves_per_video", max=3, words=SPECIAL) == ()
    no_moves = cameras_of(None, None)
    assert warnings_of(no_moves, "special_moves_per_video", max=3, words=SPECIAL) == ()


def test_b52_more_than_one_crane_warns() -> None:
    brief = cameras_of("crane", "pan left", "crane")
    (warning,) = warnings_of(brief, "cranes_per_video", max=1, words=["crane"])
    assert warning.message == "2 crane moves, the most is 1 (scenes 1, 3)"


def test_b52_one_crane_is_fine() -> None:
    brief = cameras_of("crane", "pan left", "pan right")
    assert warnings_of(brief, "cranes_per_video", max=1, words=["crane"]) == ()


PAIRS = ["pan left, pan right", "tilt up, tilt down"]


@pytest.mark.parametrize(
    "moves",
    [
        ("pan left", "pan right"),
        ("pan right", "pan left"),
        ("tilt up", "tilt down"),
        ("tilt down", "tilt up"),
    ],
)
def test_b52_opposite_moves_in_a_row_warn_on_the_second_scene(moves: tuple[str, str]) -> None:
    brief = cameras_of("slow push in", *moves)
    (warning,) = warnings_of(brief, "opposite_moves_in_a_row", words=PAIRS)
    assert warning.scene_number == 3
    assert warning.message == f"'{moves[0]}' in scene 2 is followed by '{moves[1]}', its opposite"


@pytest.mark.parametrize(
    "moves",
    [
        ("pan left", "pan left"),
        ("pan left", "tilt down"),
        ("pan left", "slow push in", "pan right"),
        ("pan left", None, "pan right"),
        ("pan left",),
    ],
)
def test_b52_moves_that_are_not_opposites_one_after_another_give_no_warning(
    moves: tuple[str | None, ...],
) -> None:
    assert warnings_of(cameras_of(*moves), "opposite_moves_in_a_row", words=PAIRS) == ()


def test_b52_the_camera_checks_do_not_run_in_a_profile_that_does_not_name_them() -> None:
    brief = cameras_of("pan left", "pan right", "crane", "crane")
    assert run_checks(brief, {}) == ()


@pytest.mark.parametrize(
    ("name", "settings"),
    [
        ("special_moves_per_video", {"max": 1, "words": SPECIAL}),
        ("cranes_per_video", {"max": 1, "words": ["crane"]}),
        ("opposite_moves_in_a_row", {"words": PAIRS}),
    ],
)
def test_b52_a_camera_check_that_is_off_stays_silent_on_a_reel_that_breaks_it(
    name: str, settings: dict[str, object]
) -> None:
    brief = cameras_of("pan left", "pan right", "crane", "crane")
    assert warnings_of(brief, name, **settings) != ()
    assert warnings_of(brief, name, on=False, **settings) == ()


def test_b07_a_picture_that_is_an_image_file_needs_no_backup() -> None:
    assert warnings_of(brief_of(extra="- Image: ship.jpg\n"), "picture_without_backup") == ()


def test_b07_a_check_the_profile_does_not_list_does_not_run() -> None:
    assert run_checks(brief_of(extra="- Picture: A ship\n"), {}) == ()


def test_b07_warnings_follow_the_order_of_the_checks_table() -> None:
    brief = brief_of(title="A very long title", extra="- Picture: A ship\n")
    checks = {
        "picture_without_backup": CheckSettings(),
        "words_in_title": CheckSettings(max=3),
    }
    assert [warning.check for warning in run_checks(brief, checks)] == [
        "words_in_title",
        "picture_without_backup",
    ]


def test_b07_a_check_with_a_wrong_setting_is_named_in_the_problem() -> None:
    problems = check_settings_problems({"words_in_title": CheckSettings(min=5, max=3)})
    assert problems == ["checks.words_in_title: min is more than max"]


@pytest.mark.parametrize(
    ("name", "settings", "expected"),
    [
        ("picture_without_backup", {"max": 3}, "this check takes no min or max"),
        ("flagged_words", {"words": ["a"], "min": 1}, "this check takes no min or max"),
        ("words_in_title", {"min": 5, "max": 3}, "min is more than max"),
        ("flagged_words", {"words": ["neon", " "]}, "words must not hold a blank entry"),
    ],
)
def test_b07_settings_a_check_cannot_use_are_profile_problems(
    name: str, settings: dict[str, object], expected: str
) -> None:
    problems = check_settings_problems({name: CheckSettings.model_validate(settings)})
    assert f"checks.{name}: {expected}" in problems


def test_b07_library_pictures_take_only_a_max() -> None:
    problems = check_settings_problems({"library_pictures": CheckSettings(min=2, max=3)})

    assert problems == ["checks.library_pictures: this check takes only a max"]


def description_of(text: str) -> str:
    return descriptions_of(brief_of(extra=f"- Picture: {text}\n").scenes[0])


@pytest.mark.parametrize(
    ("text", "word"),
    [
        ("Two hands on a cup", "hand"),
        ("The People's market", "people"),
        ("Pickers, men and a Woman.", "woman"),
        ("মানুষের হাত", "মানুষ"),
        ("A big crowd of people", "crowd of"),
        ("A boat\u2014man at the oars", "man"),
        ("\u00abমানুষ\u00bb", "মানুষ"),
        ("hand/face", "face"),
    ],
)
def test_b43_a_people_word_matches_at_the_start_of_a_word(text: str, word: str) -> None:
    assert starts_a_word(description_of(text), word)


@pytest.mark.parametrize(
    ("text", "word"),
    [
        ("A rough surface", "face"),
        ("Germany in spring", "man"),
        ("A chandelier", "hand"),
        ("A crowd", "crowd of"),
    ],
)
def test_b43_a_people_word_does_not_match_inside_a_word(text: str, word: str) -> None:
    assert not starts_a_word(description_of(text), word)


def test_the_warning_match_still_finds_a_word_inside_a_longer_word() -> None:
    assert contains_inside_a_word(description_of("A rough surface"), "face")
