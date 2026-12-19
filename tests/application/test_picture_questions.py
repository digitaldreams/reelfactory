"""B15, B16: the picture questions come from the profile's picture-check prompt."""

import pytest
from sample_profile_files import SAMPLE_FOLDER, sample_files

from reelfactory.application.profile_loader import load_profile
from reelfactory.application.scene_questions import questions_for_scene
from reelfactory.domain.brief import Scene
from reelfactory.domain.errors import ProfileWrongError
from reelfactory.domain.picture_questions import PictureQuestion
from reelfactory.domain.profile import PICTURE_CHECK_FILE, Profile


def profile_with_prompt(prompt: str) -> Profile:
    return load_profile("sample", {**sample_files(), PICTURE_CHECK_FILE: prompt})


def problems_of_prompt(prompt: str) -> tuple[str, ...]:
    with pytest.raises(ProfileWrongError) as caught:
        profile_with_prompt(prompt)
    return caught.value.problems


def texts(questions: tuple[PictureQuestion, ...]) -> tuple[str, ...]:
    return tuple(question.text for question in questions)


def scene(*must_show: str) -> Scene:
    return Scene(number=1, line="Hello.", picture="a cup", must_show=must_show)


def test_b15_the_sample_profile_asks_the_standard_questions() -> None:
    profile = load_profile("sample", sample_files())
    joined = " ".join(texts(profile.check_questions)).lower()
    for idea in ("readable words", "every edge", "hands", "lived-in room"):
        assert idea in joined
    assert len(profile.fact_questions) == 1


def test_b15_changing_the_prompt_file_changes_the_questions() -> None:
    profile = profile_with_prompt(
        "Judge.\n\n## Check questions\n\n- Q one?\n- Q two?\n\n## Fact questions\n- F?\n"
    )
    assert texts(profile.check_questions) == ("Q one?", "Q two?")
    assert texts(profile.fact_questions) == ("F?",)
    assert profile.picture_check == "Judge."


def test_b15_checks_are_the_must_show_questions_then_the_profiles() -> None:
    profile = profile_with_prompt("J\n## Check questions\n- Standard?\n## Fact questions\n- Fact?")
    questions = questions_for_scene(scene("Cup shown?", "Steam shown?"), profile)
    assert texts(questions.checks) == ("Cup shown?", "Steam shown?", "Standard?")
    assert texts(questions.facts) == ("Fact?",)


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
    assert texts(profile.check_questions) == checks
    assert texts(profile.fact_questions) == facts
    questions = questions_for_scene(scene(), profile)
    assert texts(questions.checks) == checks
    assert texts(questions.facts) == facts


def test_the_demo_profile_has_no_questions() -> None:
    demo = SAMPLE_FOLDER.parent / "demo" / PICTURE_CHECK_FILE
    files = {**sample_files(), PICTURE_CHECK_FILE: demo.read_text(encoding="utf-8")}
    profile = load_profile("sample", files)
    assert texts(profile.check_questions) == ()
    assert texts(profile.fact_questions) == ()


def test_b16_the_judging_wording_lives_in_the_profile() -> None:
    profile = load_profile("sample", sample_files())
    assert "phone" in profile.picture_check
    assert "## Check questions" not in profile.picture_check
    assert profile.check_questions[0].text not in profile.picture_check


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
    assert texts(profile.check_questions) == ("A?",)
    assert profile.picture_check == "J\n## Notes\nSome notes."


def test_question_problems_come_with_the_other_profile_problems() -> None:
    files = {**sample_files(), PICTURE_CHECK_FILE: "J\n## Fact questions\nstray\n"}
    del files["guide.md"]
    with pytest.raises(ProfileWrongError) as caught:
        load_profile("sample", files)
    assert len(caught.value.problems) == 2


def test_a_question_may_have_no_as_its_good_answer() -> None:
    profile = profile_with_prompt("J\n## Check questions\n- Any words? (good answer: no)\n")
    (question,) = profile.check_questions
    assert question == PictureQuestion(text="Any words?", good_answer=False)
    assert question.shown == question.line == "Any words? (good answer: no)"


def test_a_question_may_wait_for_the_yes_of_another() -> None:
    line = 'If yes to "Is a hand visible?": Is it badly drawn? (good answer: no)'
    (question,) = profile_with_prompt(f"J\n## Fact questions\n- {line}\n").fact_questions
    assert question == PictureQuestion(
        text="Is it badly drawn?", good_answer=False, only_if="Is a hand visible?"
    )
    assert question.line == line


@pytest.mark.parametrize("line", ["If yes to Is a hand visible?: Fine?", 'If yes to "A hand?":'])
def test_a_waiting_question_written_wrong_is_a_profile_error(line: str) -> None:
    problems = problems_of_prompt(f"J\n## Check questions\n- {line}\n")
    assert len(problems) == 1
    assert 'If yes to "first question?": second question?' in problems[0]


def test_a_good_answer_without_a_question_is_an_empty_question() -> None:
    (problem,) = problems_of_prompt("J\n## Check questions\n- (good answer: no)\n")
    assert "empty question" in problem
