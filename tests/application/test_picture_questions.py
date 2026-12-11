"""B15, B16: the picture questions come from the profile's picture-check prompt."""

import pytest
from sample_profile_files import SAMPLE_FOLDER, sample_files

from reelfactory.application.profile_loader import load_profile
from reelfactory.application.scene_questions import questions_for_scene
from reelfactory.domain.brief import Scene
from reelfactory.domain.errors import ProfileWrongError
from reelfactory.domain.profile import PICTURE_CHECK_FILE, Profile


def profile_with_prompt(prompt: str) -> Profile:
    return load_profile("sample", {**sample_files(), PICTURE_CHECK_FILE: prompt})


def problems_of_prompt(prompt: str) -> tuple[str, ...]:
    with pytest.raises(ProfileWrongError) as caught:
        profile_with_prompt(prompt)
    return caught.value.problems


def scene(*must_show: str) -> Scene:
    return Scene(number=1, line="Hello.", picture="a cup", must_show=must_show)


def test_b15_the_sample_profile_asks_the_standard_questions() -> None:
    profile = load_profile("sample", sample_files())
    joined = " ".join(profile.check_questions).lower()
    for idea in ("readable words", "every edge", "hands", "lived-in room"):
        assert idea in joined
    assert len(profile.fact_questions) == 1


def test_b15_changing_the_prompt_file_changes_the_questions() -> None:
    profile = profile_with_prompt(
        "Judge.\n\n## Check questions\n\n- Q one?\n- Q two?\n\n## Fact questions\n- F?\n"
    )
    assert profile.check_questions == ("Q one?", "Q two?")
    assert profile.fact_questions == ("F?",)
    assert profile.picture_check == "Judge."


def test_b15_checks_are_the_must_show_questions_then_the_profiles() -> None:
    profile = profile_with_prompt("J\n## Check questions\n- Standard?\n## Fact questions\n- Fact?")
    questions = questions_for_scene(scene("Cup shown?", "Steam shown?"), profile)
    assert questions.checks == ("Cup shown?", "Steam shown?", "Standard?")
    assert questions.facts == ("Fact?",)


@pytest.mark.parametrize(
    ("prompt", "checks", "facts"),
    [
        ("Only a judging text.\n", (), ()),
        ("Judge.\n## Check questions\n- C?\n", ("C?",), ()),
        ("Judge.\n## Fact questions\n- F?\n", (), ("F?",)),
    ],
)
def test_b15_a_missing_heading_asks_no_questions_of_that_kind(
    prompt: str, checks: tuple[str, ...], facts: tuple[str, ...]
) -> None:
    profile = profile_with_prompt(prompt)
    assert profile.check_questions == checks
    assert profile.fact_questions == facts
    questions = questions_for_scene(scene(), profile)
    assert questions.checks == checks
    assert questions.facts == facts


def test_the_demo_profile_has_no_questions() -> None:
    demo = SAMPLE_FOLDER.parent / "demo" / PICTURE_CHECK_FILE
    files = {**sample_files(), PICTURE_CHECK_FILE: demo.read_text(encoding="utf-8")}
    profile = load_profile("sample", files)
    assert profile.check_questions == ()
    assert profile.fact_questions == ()


def test_b16_the_judging_wording_lives_in_the_profile() -> None:
    profile = load_profile("sample", sample_files())
    assert "phone" in profile.picture_check
    assert "## Check questions" not in profile.picture_check
    assert profile.check_questions[0] not in profile.picture_check


def test_a_line_that_is_not_a_question_is_a_profile_error() -> None:
    problems = problems_of_prompt("J\n## Check questions\n- Fine?\nstray words\n")
    assert len(problems) == 1
    assert "picture-check.md" in problems[0]
    assert "## Check questions" in problems[0]
    assert "stray words" in problems[0]


def test_an_empty_question_is_a_profile_error() -> None:
    problems = problems_of_prompt("J\n## Fact questions\n- \n")
    assert len(problems) == 1
    assert "empty question" in problems[0]


def test_the_same_heading_twice_is_a_profile_error() -> None:
    problems = problems_of_prompt("J\n## Check questions\n- A?\n## Check questions\n- B?\n")
    assert len(problems) == 1
    assert "appears twice" in problems[0]


def test_other_headings_end_a_section_and_stay_in_the_judging_prompt() -> None:
    profile = profile_with_prompt("J\n## Check questions\n- A?\n## Notes\nSome notes.\n")
    assert profile.check_questions == ("A?",)
    assert profile.picture_check == "J\n## Notes\nSome notes."


def test_question_problems_come_with_the_other_profile_problems() -> None:
    files = {**sample_files(), PICTURE_CHECK_FILE: "J\n## Fact questions\nstray\n"}
    del files["guide.md"]
    with pytest.raises(ProfileWrongError) as caught:
        load_profile("sample", files)
    assert len(caught.value.problems) == 2
