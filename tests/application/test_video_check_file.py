"""B62, B54: the video questions come from `prompts/video-check.md` (README 94, 30)."""

from pathlib import Path

import pytest
from sample_profile_files import sample_files

from reelfactory.application.profile_loader import load_profile
from reelfactory.domain.errors import ProfileWrongError
from reelfactory.domain.profile import PROFILE_FILES, VIDEO_CHECK_FILE, Profile


def profile_with_prompt(prompt: str) -> Profile:
    return load_profile("sample", {**sample_files(), VIDEO_CHECK_FILE: prompt})


def problems_of_prompt(prompt: str) -> tuple[str, ...]:
    with pytest.raises(ProfileWrongError) as caught:
        profile_with_prompt(prompt)
    return caught.value.problems


@pytest.mark.parametrize("name", ["sample", "demo"])
def test_b62_the_profiles_asks_scene_hook_and_whole_video_questions(name: str) -> None:
    folder = Path(__file__).parents[2] / "profiles" / name
    profile = load_profile(name, {path: (folder / path).read_text() for path in PROFILE_FILES})

    video_check = profile.video_check
    assert video_check.judging_prompt
    assert video_check.scene_questions
    assert video_check.hook_questions
    assert video_check.whole_video_questions
    assert "## " not in video_check.judging_prompt


@pytest.mark.parametrize("name", ["painted", "coffee-bd"])
def test_b62_the_painted_pages_leave_the_title_and_the_look_to_the_art_review(name: str) -> None:
    """README 115: Molmo is asked about the subject only; the review scores the rest."""
    folder = Path(__file__).parents[2] / "profiles" / name
    profile = load_profile(name, {path: (folder / path).read_text() for path in PROFILE_FILES})

    assert len(profile.video_check.scene_questions) == 1
    assert profile.video_check.hook_questions == ()
    assert profile.video_check.whole_video_questions == ()
    parts = profile.settings.review.parts
    assert "one consistent look" in parts["craft"]
    assert "titles and labels readable" in parts["text"]


def test_b62_the_three_headings_split_the_questions() -> None:
    video_check = profile_with_prompt(
        "J\n## Scene questions\n- S1?\n- S2?\n## Hook questions\n- H?\n"
        "## Whole video questions\n- W?\n"
    ).video_check

    assert video_check.judging_prompt == "J"
    assert tuple(q.text for q in video_check.scene_questions) == ("S1?", "S2?")
    assert tuple(q.text for q in video_check.hook_questions) == ("H?",)
    assert tuple(q.text for q in video_check.whole_video_questions) == ("W?",)


def test_a_missing_heading_asks_no_questions_of_that_part() -> None:
    video_check = profile_with_prompt("J\n## Hook questions\n- H?\n").video_check

    assert tuple(q.text for q in video_check.scene_questions) == ()
    assert tuple(q.text for q in video_check.whole_video_questions) == ()


def test_a_line_that_is_not_a_question_is_a_profile_error_naming_the_file() -> None:
    problems = problems_of_prompt("J\n## Scene questions\nstray words\n")

    assert len(problems) == 1
    assert "video-check.md" in problems[0]
    assert "stray words" in problems[0]


def test_the_picture_check_headings_mean_nothing_in_the_video_check() -> None:
    video_check = profile_with_prompt("J\n## Check questions\n- A?\n").video_check

    assert tuple(q.text for q in video_check.scene_questions) == ()
    assert "## Check questions" in video_check.judging_prompt


def test_the_same_heading_twice_is_a_profile_error() -> None:
    problems = problems_of_prompt("J\n## Hook questions\n- A?\n## Hook questions\n- B?\n")

    assert len(problems) == 1
    assert "appears twice" in problems[0]
