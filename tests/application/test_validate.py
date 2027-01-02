"""Tests for the Validate station: its errors (B02, B03, B04) and that it runs the checks (B07)."""

from pathlib import Path

import pytest

from reelfactory.adapters.fakes.project_files import FakeProjectFiles
from reelfactory.adapters.fakes.renderer import FakeRenderer
from reelfactory.application.brief_reader import read_brief
from reelfactory.application.profile_loader import load_profile, load_profile_named_by_brief
from reelfactory.application.validate import (
    FONT_CHECK,
    WIDTH_CHECK,
    ValidateStation,
    check_outcome,
    run_validate,
    validate_for_check,
)
from reelfactory.domain.brief import Brief
from reelfactory.domain.errors import BriefWrongError, ProfileWrongError
from reelfactory.domain.exit_codes import ExitCode
from reelfactory.domain.job import Job
from reelfactory.domain.profile import PROFILE_FILES, Profile
from reelfactory.domain.validation import ValidationWarning

ROOT = Path("/project")
SAMPLE = Path(__file__).parents[2] / "profiles" / "sample"
FACT = (
    "## Facts and sources\n| Claim | Source | Sure? |\n|---|---|---|\n"
    "| Coffee grows in hills. | https://example.com/coffee | yes |\n"
)
FACT_HEAD = "## Facts and sources\n| Claim | Source | Sure? |\n|---|---|---|\n"


def brief_text(
    brief_id: str = "demo",
    scene_lines: str = "- Picture: A ship\n",
    facts: str = FACT,
    line: str = "Most coffee in the shops comes from far away.",
) -> str:
    front = f'+++\nschema = 1\nid = "{brief_id}"\nprofile = "sample"\ntitle = "T"\n+++\n'
    scene = f"## Scene 1\n- Line: {line}\n{scene_lines}"
    return f"{front}\n{scene}\n{facts}"


def image_brief(name: str) -> Brief:
    return read_brief(brief_text(scene_lines=f"- Image: {name}\n"))


@pytest.fixture
def files() -> FakeProjectFiles:
    """A project with the sample profile, one `shared/` file and one file in the video's input."""
    project = {
        ROOT / "profiles" / "sample" / path: (SAMPLE / path).read_bytes() for path in PROFILE_FILES
    }
    project[ROOT / "shared" / "fonts" / "InterDisplay-Bold.ttf"] = b"font"
    project[ROOT / "shared" / "logo.png"] = b"logo"
    project[ROOT / "videos" / "demo" / "input" / "ship.jpg"] = b"ship"
    return FakeProjectFiles(ROOT, project)


@pytest.fixture
def video_folder() -> Path:
    return ROOT / "videos" / "demo"


def profile_with_facts(files: FakeProjectFiles, required: bool) -> Profile:
    texts = dict(files.read_profile("sample"))
    wanted = f"required = {str(required).lower()}"
    assert "required = true" in texts["settings.toml"]
    texts["settings.toml"] = texts["settings.toml"].replace("required = true", wanted)
    assert wanted in texts["settings.toml"]
    return load_profile("sample", texts)


def problems_of(
    brief: Brief, profile: Profile, folder: Path, files: FakeProjectFiles
) -> tuple[str, ...]:
    with pytest.raises(BriefWrongError) as caught:
        run_validate(brief, profile, folder, files, FakeRenderer())
    return caught.value.problems


def test_a_good_brief_passes_with_no_warnings(files: FakeProjectFiles, video_folder: Path) -> None:
    brief = read_brief(brief_text())
    profile = load_profile_named_by_brief(brief, files)
    assert run_validate(brief, profile, video_folder, files, FakeRenderer()) == ()


def test_b02_an_id_that_differs_from_the_folder_name_fails(
    files: FakeProjectFiles, video_folder: Path
) -> None:
    brief = read_brief(brief_text(brief_id="other"))
    profile = load_profile_named_by_brief(brief, files)
    (problem,) = problems_of(brief, profile, video_folder, files)
    assert "'other'" in problem
    assert "'demo'" in problem


def test_b03_an_image_that_is_nowhere_fails_naming_the_scene(
    files: FakeProjectFiles, video_folder: Path
) -> None:
    brief = image_brief("missing.png")
    profile = load_profile_named_by_brief(brief, files)
    (problem,) = problems_of(brief, profile, video_folder, files)
    assert "scene 1" in problem
    assert "missing.png" in problem
    assert "videos/demo/, profiles/sample/theme/, shared/" in problem


def test_a_camera_the_profile_does_not_name_fails_naming_the_scene_and_the_known_moves(
    files: FakeProjectFiles, video_folder: Path
) -> None:
    brief = read_brief(brief_text(scene_lines="- Picture: A ship\n- Camera: swoop\n"))
    profile = load_profile_named_by_brief(brief, files)

    (problem,) = problems_of(brief, profile, video_folder, files)

    assert "scene 1: camera 'swoop'" in problem
    assert "slow push in, still" in problem


def test_a_camera_the_profile_names_passes(files: FakeProjectFiles, video_folder: Path) -> None:
    brief = read_brief(brief_text(scene_lines="- Picture: A ship\n- Camera: still\n"))
    profile = load_profile_named_by_brief(brief, files)

    assert run_validate(brief, profile, video_folder, files, FakeRenderer()) == ()


def moving_problems(scene_lines: str, files: FakeProjectFiles, folder: Path) -> tuple[str, ...]:
    brief = read_brief(brief_text(scene_lines=f"- Picture: A ship\n{scene_lines}"))
    profile = load_profile_named_by_brief(brief, files)
    return problems_of(brief, profile, folder, files)


def test_b43_a_moving_scene_that_names_a_camera_move_fails(
    files: FakeProjectFiles, video_folder: Path
) -> None:
    (problem,) = moving_problems("- Motion: mist\n- Camera: slow push in\n", files, video_folder)

    assert problem == (
        "scene 1: a moving scene has no camera move, but it names camera 'slow push in'"
    )


def test_b43_a_profile_with_no_still_move_cannot_have_a_moving_scene(
    files: FakeProjectFiles, video_folder: Path
) -> None:
    brief = read_brief(brief_text(scene_lines="- Picture: A ship\n- Motion: mist\n"))
    texts = dict(files.read_profile("sample"))
    still = "[camera.moves.still]\nzoom_from = 1.0\nzoom_to = 1.0"
    assert still in texts["settings.toml"]
    texts["settings.toml"] = texts["settings.toml"].replace(
        still, still.replace("zoom_to = 1.0", "zoom_to = 1.3")
    )
    profile = load_profile("sample", texts)
    assert profile.settings.camera.still_move_name() is None

    (problem,) = problems_of(brief, profile, video_folder, files)

    assert problem == ("scene 1: a moving scene needs a still camera move, the profile has none")


def test_b43_a_moving_scene_may_name_the_still_camera(
    files: FakeProjectFiles, video_folder: Path
) -> None:
    brief = read_brief(
        brief_text(scene_lines="- Picture: A ship\n- Motion: mist\n- Camera: still\n")
    )
    profile = load_profile_named_by_brief(brief, files)

    assert run_validate(brief, profile, video_folder, files, FakeRenderer()) == ()


def test_a_camera_move_on_a_scene_without_motion_is_still_fine(
    files: FakeProjectFiles, video_folder: Path
) -> None:
    brief = read_brief(brief_text(scene_lines="- Picture: A ship\n- Camera: slow push in\n"))
    profile = load_profile_named_by_brief(brief, files)

    assert run_validate(brief, profile, video_folder, files, FakeRenderer()) == ()


@pytest.mark.parametrize("cue", ["@ coffee", "@ 0.5s"])
def test_b43_a_moving_scene_with_a_timing_cue_on_a_text_fails(
    cue: str, files: FakeProjectFiles, video_folder: Path
) -> None:
    (problem,) = moving_problems(f"- Motion: mist\n- Text: Hills {cue}\n", files, video_folder)

    assert problem == "scene 1: a moving scene has no timing cues, but 'Hills' has one"


def test_b43_a_moving_scene_with_a_text_and_no_cue_passes(
    files: FakeProjectFiles, video_folder: Path
) -> None:
    brief = read_brief(brief_text(scene_lines="- Picture: A ship\n- Motion: mist\n- Text: Hills\n"))
    profile = load_profile_named_by_brief(brief, files)

    assert run_validate(brief, profile, video_folder, files, FakeRenderer()) == ()


def test_124_a_moving_scene_with_an_image_fails_because_it_is_filmed_from_words(
    files: FakeProjectFiles, video_folder: Path
) -> None:
    brief = read_brief(brief_text(scene_lines="- Image: input/a.png\n- Motion: mist\n"))
    profile = load_profile_named_by_brief(brief, files)

    assert (
        "scene 1: a moving scene is filmed from words, so it needs a Picture description, "
        "not an Image"
    ) in problems_of(brief, profile, video_folder, files)


def test_124_a_moving_scene_in_a_style_that_cannot_be_filmed_fails(
    files: FakeProjectFiles, video_folder: Path
) -> None:
    brief = read_brief(brief_text(scene_lines="- Picture: A ship\n- Motion: mist\n"))
    profile = load_profile_named_by_brief(brief, files).model_copy(update={"can_be_filmed": False})

    (problem,) = problems_of(brief, profile, video_folder, files)

    assert problem.startswith("scene 1: this picture style cannot be filmed")


def test_b43_a_people_word_in_the_picture_or_the_backup_fails(
    files: FakeProjectFiles, video_folder: Path
) -> None:
    lines = "- Motion: mist\n- Backup: A Woman on the shore\n"
    brief = read_brief(brief_text(scene_lines=f"- Picture: A man on a ship\n{lines}"))
    profile = load_profile_named_by_brief(brief, files)

    problems = problems_of(brief, profile, video_folder, files)

    assert problems == (
        "scene 1: a moving scene has no people, but its picture description has the word 'man'",
        "scene 1: a moving scene has no people, but its picture description has the word 'woman'",
    )


def test_b43_a_people_word_is_fine_in_a_scene_that_does_not_move(
    files: FakeProjectFiles, video_folder: Path
) -> None:
    brief = read_brief(brief_text(scene_lines="- Picture: A man on a ship\n"))
    profile = load_profile_named_by_brief(brief, files)

    assert run_validate(brief, profile, video_folder, files, FakeRenderer()) == ()


def test_b43_every_problem_of_a_moving_scene_is_reported_together(
    files: FakeProjectFiles, video_folder: Path
) -> None:
    lines = "- Motion: mist\n- Camera: slow push in\n- Text: Hills @ 0.5s\n"
    brief = read_brief(brief_text(scene_lines=f"- Picture: A child\n{lines}"))
    profile = load_profile_named_by_brief(brief, files)

    problems = problems_of(brief, profile, video_folder, files)

    assert len(problems) == 3
    assert all(problem.startswith("scene 1:") for problem in problems)


def sound_brief(name: str) -> Brief:
    return read_brief(brief_text(scene_lines=f"- Picture: A ship\n- Sound: {name}\n"))


def test_b55_a_sound_that_is_nowhere_fails_naming_the_scene_and_the_sound(
    files: FakeProjectFiles, video_folder: Path
) -> None:
    brief = sound_brief("birds")
    profile = load_profile_named_by_brief(brief, files)

    (problem,) = problems_of(brief, profile, video_folder, files)

    assert "scene 1: sound 'sounds/birds.wav' was not found" in problem
    assert "videos/demo/, profiles/sample/theme/, shared/" in problem


def test_b55_a_sound_in_shared_passes(files: FakeProjectFiles, video_folder: Path) -> None:
    files.files[ROOT / "shared" / "sounds" / "birds.wav"] = b"birds"
    brief = sound_brief("birds")
    profile = load_profile_named_by_brief(brief, files)

    assert run_validate(brief, profile, video_folder, files, FakeRenderer()) == ()


@pytest.mark.parametrize("name", ["../../x", "a/b", "a\\b", ".."])
def test_b55_a_sound_that_leaves_the_project_folders_fails(
    files: FakeProjectFiles, video_folder: Path, name: str
) -> None:
    brief = sound_brief(name)
    profile = load_profile_named_by_brief(brief, files)

    (problem,) = problems_of(brief, profile, video_folder, files)

    assert problem == f"scene 1: sound '{name}' leaves the project folders"


def test_an_end_card_that_is_nowhere_is_a_profile_error(
    files: FakeProjectFiles, video_folder: Path
) -> None:
    texts = dict(files.read_profile("sample"))
    texts["settings.toml"] += '\n[end_card]\nfile = "end.png"\nseconds = 2\n'
    profile = load_profile("sample", texts)

    with pytest.raises(ProfileWrongError, match=r"end card 'end\.png' was not found"):
        run_validate(read_brief(brief_text()), profile, video_folder, files, FakeRenderer())


def test_a_font_that_is_nowhere_is_a_profile_error(
    files: FakeProjectFiles, video_folder: Path
) -> None:
    del files.files[ROOT / "shared" / "fonts" / "InterDisplay-Bold.ttf"]
    profile = load_profile("sample", dict(files.read_profile("sample")))

    with pytest.raises(ProfileWrongError) as raised:
        run_validate(read_brief(brief_text()), profile, video_folder, files, FakeRenderer())

    assert raised.value.problems == (
        "profile 'sample': the font 'fonts/InterDisplay-Bold.ttf' was not found",
    )


def test_a_missing_font_and_end_card_are_reported_together(
    files: FakeProjectFiles, video_folder: Path
) -> None:
    del files.files[ROOT / "shared" / "fonts" / "InterDisplay-Bold.ttf"]
    texts = dict(files.read_profile("sample"))
    texts["settings.toml"] += '\n[end_card]\nfile = "end.png"\nseconds = 2\n'

    with pytest.raises(ProfileWrongError) as raised:
        run_validate(
            read_brief(brief_text()),
            load_profile("sample", texts),
            video_folder,
            files,
            FakeRenderer(),
        )

    assert len(raised.value.problems) == 2


def test_an_end_card_in_shared_passes(files: FakeProjectFiles, video_folder: Path) -> None:
    files.files[ROOT / "shared" / "end.png"] = b"card"
    texts = dict(files.read_profile("sample"))
    texts["settings.toml"] += '\n[end_card]\nfile = "end.png"\nseconds = 2\n'
    profile = load_profile("sample", texts)

    assert (
        run_validate(read_brief(brief_text()), profile, video_folder, files, FakeRenderer()) == ()
    )


@pytest.mark.parametrize(
    ("name", "expected_checks"), [("logo.png", ["library_pictures"]), ("input/ship.jpg", [])]
)
def test_b03_an_image_in_shared_or_the_video_folder_passes(
    files: FakeProjectFiles, video_folder: Path, name: str, expected_checks: list[str]
) -> None:
    brief = image_brief(name)
    profile = load_profile_named_by_brief(brief, files)
    warnings = run_validate(brief, profile, video_folder, files, FakeRenderer())
    # A library picture in scene 1 only warns (B07); it is never an error.
    assert [warning.check for warning in warnings] == expected_checks


def library_warnings_of(
    files: FakeProjectFiles, video_folder: Path, images: list[str]
) -> list[tuple[str, int | None]]:
    """Validate a brief whose scenes use these images, in order, and list (check, scene)."""
    scenes = "".join(
        f"## Scene {number}\n- Line: Most coffee in the shops comes from far away.\n"
        f"- Image: {name}\n"
        for number, name in enumerate(images, start=1)
    )
    front = '+++\nschema = 1\nid = "demo"\nprofile = "sample"\ntitle = "T"\n+++\n'
    brief = read_brief(f"{front}\n{scenes}\n{FACT}")
    profile = load_profile_named_by_brief(brief, files)
    warnings = run_validate(brief, profile, video_folder, files, FakeRenderer())
    return [(warning.check, warning.scene_number) for warning in warnings]


def test_b07_more_theme_pictures_than_the_max_warn_once_for_the_whole_video(
    files: FakeProjectFiles, video_folder: Path
) -> None:
    for number in range(4):
        files.files[ROOT / "profiles" / "sample" / "theme" / f"t{number}.png"] = b"theme"
    images = ["input/ship.jpg", "t0.png", "t1.png", "t2.png", "t3.png"]

    assert library_warnings_of(files, video_folder, images) == [("library_pictures", None)]


def test_b07_a_theme_picture_in_scene_one_warns_for_the_hook(
    files: FakeProjectFiles, video_folder: Path
) -> None:
    files.files[ROOT / "profiles" / "sample" / "theme" / "t0.png"] = b"theme"

    assert library_warnings_of(files, video_folder, ["t0.png"]) == [("library_pictures", 1)]


def test_b07_a_picture_in_the_video_folder_is_never_a_library_picture(
    files: FakeProjectFiles, video_folder: Path
) -> None:
    images = ["input/ship.jpg"] * 5

    assert library_warnings_of(files, video_folder, images) == []


def test_b07_pictures_in_shared_count_as_library_pictures(
    files: FakeProjectFiles, video_folder: Path
) -> None:
    images = ["input/ship.jpg", "logo.png", "logo.png", "logo.png", "logo.png"]

    assert library_warnings_of(files, video_folder, images) == [("library_pictures", None)]


@pytest.mark.parametrize("name", ["../secret.png", "/etc/passwd"])
def test_b03_an_image_that_leaves_the_project_folders_fails(
    files: FakeProjectFiles, video_folder: Path, name: str
) -> None:
    brief = image_brief(name)
    profile = load_profile_named_by_brief(brief, files)
    (problem,) = problems_of(brief, profile, video_folder, files)
    assert "scene 1" in problem
    assert name in problem
    assert "leaves the project folders" in problem


def test_b04_facts_without_a_link_fail_when_the_profile_asks_for_facts(
    files: FakeProjectFiles, video_folder: Path
) -> None:
    facts = FACT_HEAD + "| Coffee grows in hills. | a book | yes |\n"
    brief = read_brief(brief_text(facts=facts))
    profile = profile_with_facts(files, required=True)
    (problem,) = problems_of(brief, profile, video_folder, files)
    assert "Coffee grows in hills." in problem


def test_b04_a_brief_without_facts_fails_when_the_profile_asks_for_facts(
    files: FakeProjectFiles, video_folder: Path
) -> None:
    brief = read_brief(brief_text(facts=""))
    profile = profile_with_facts(files, required=True)
    (problem,) = problems_of(brief, profile, video_folder, files)
    assert "facts" in problem


def test_b04_a_fiction_profile_accepts_no_facts_and_facts_without_a_link(
    files: FakeProjectFiles, video_folder: Path
) -> None:
    fiction = profile_with_facts(files, required=False)
    no_facts = read_brief(brief_text(facts=""))
    no_link = read_brief(brief_text(facts=FACT_HEAD + "| A dragon lives here. | | |\n"))
    assert run_validate(no_facts, fiction, video_folder, files, FakeRenderer()) == ()
    assert run_validate(no_link, fiction, video_folder, files, FakeRenderer()) == ()


def test_several_problems_come_back_at_once(files: FakeProjectFiles, video_folder: Path) -> None:
    text = brief_text(brief_id="other", scene_lines="- Image: missing.png\n", facts="")
    brief = read_brief(text)
    profile = load_profile_named_by_brief(brief, files)
    assert len(problems_of(brief, profile, video_folder, files)) == 3


def test_b07_warnings_are_returned_and_never_raised(
    files: FakeProjectFiles, video_folder: Path
) -> None:
    brief = read_brief(brief_text(line="Too short."))  # the sample wants eight words or more
    profile = load_profile_named_by_brief(brief, files)
    (warning,) = run_validate(brief, profile, video_folder, files, FakeRenderer())
    assert warning.check == "words_per_voice_line"
    assert warning.scene_number == 1


def test_b07_errors_still_raise_when_there_are_warnings_too(
    files: FakeProjectFiles, video_folder: Path
) -> None:
    brief = read_brief(brief_text(brief_id="other", line="Too short."))
    profile = load_profile_named_by_brief(brief, files)
    assert len(problems_of(brief, profile, video_folder, files)) == 1


def test_the_validate_station_keeps_warnings_in_the_job_and_uses_the_renderer(
    files: FakeProjectFiles, video_folder: Path
) -> None:
    brief = read_brief(brief_text(line="Too short."))
    profile = load_profile_named_by_brief(brief, files)
    renderer = FakeRenderer()
    station = ValidateStation(profile, video_folder, files, renderer)

    job = station.run(Job(brief=brief))

    assert [warning.check for warning in job.warnings] == ["words_per_voice_line"]
    assert station.tools_used == (renderer,)


def test_the_validate_station_raises_on_errors(files: FakeProjectFiles, video_folder: Path) -> None:
    brief = read_brief(brief_text(brief_id="other"))
    profile = load_profile_named_by_brief(brief, files)

    with pytest.raises(BriefWrongError):
        ValidateStation(profile, video_folder, files, FakeRenderer()).run(Job(brief=brief))


def labelled_brief(title: str, *labels: str) -> Brief:
    """A one-scene brief with the given title and one `Text` line for each label."""
    text_lines = "".join(f"- Text: {label}\n" for label in labels)
    text = brief_text(scene_lines="- Picture: A ship\n" + text_lines).replace(
        'title = "T"', f'title = "{title}"'
    )
    return read_brief(text)


def font_warnings_of(
    brief: Brief, files: FakeProjectFiles, video_folder: Path, cannot_draw: str
) -> tuple[ValidationWarning, ...]:
    profile = load_profile_named_by_brief(brief, files)
    return run_validate(brief, profile, video_folder, files, FakeRenderer(cannot_draw))


def test_b05_a_missing_character_in_the_title_warns_for_the_whole_video(
    files: FakeProjectFiles, video_folder: Path
) -> None:
    brief = labelled_brief("Kopi \u0995")

    (warning,) = font_warnings_of(brief, files, video_folder, "\u0995")

    assert warning.check == FONT_CHECK
    assert warning.scene_number is None
    assert warning.message == (
        "the font 'fonts/InterDisplay-Bold.ttf' cannot draw '\u0995' (BENGALI LETTER KA) "
        "in the title 'Kopi \u0995'"
    )


def test_b05_a_missing_character_in_a_label_warns_for_its_scene(
    files: FakeProjectFiles, video_folder: Path
) -> None:
    brief = labelled_brief("T", "fine", "\u0995\u09ab\u09bf")

    (warning,) = font_warnings_of(brief, files, video_folder, "\u0995")

    assert (warning.check, warning.scene_number) == (FONT_CHECK, 1)
    assert "cannot draw '\u0995' (BENGALI LETTER KA) in the label '\u0995\u09ab\u09bf'" in (
        warning.message
    )


def test_b05_a_repeated_character_is_reported_once_per_text(
    files: FakeProjectFiles, video_folder: Path
) -> None:
    brief = labelled_brief("T", "\u0995\u0995\u0995")

    warnings = font_warnings_of(brief, files, video_folder, "\u0995")

    assert len(warnings) == 1


def test_b05_a_font_warning_does_not_stop_the_run(
    files: FakeProjectFiles, video_folder: Path
) -> None:
    brief = labelled_brief("T", "\u0995")
    profile = load_profile_named_by_brief(brief, files)
    station = ValidateStation(profile, video_folder, files, FakeRenderer("\u0995"))

    job = station.run(Job(brief=brief))

    assert [warning.check for warning in job.warnings] == [FONT_CHECK]


def test_b05_the_font_asked_about_is_the_profiles_text_font(
    files: FakeProjectFiles, video_folder: Path
) -> None:
    renderer = FakeRenderer()
    brief = labelled_brief("T", "x")
    profile = load_profile_named_by_brief(brief, files)

    run_validate(brief, profile, video_folder, files, renderer)

    assert set(renderer.fonts_asked_about) == {ROOT / "shared" / "fonts" / "InterDisplay-Bold.ttf"}


def test_the_font_check_is_not_a_profile_check(files: FakeProjectFiles) -> None:
    texts = dict(files.read_profile("sample"))
    texts["settings.toml"] += f"\n[checks.{FONT_CHECK}]\non = true\n"

    with pytest.raises(ProfileWrongError, match=f"{FONT_CHECK}: unknown check"):
        load_profile("sample", texts)


def test_the_width_check_is_not_a_profile_check(files: FakeProjectFiles) -> None:
    texts = dict(files.read_profile("sample"))
    texts["settings.toml"] += f"\n[checks.{WIDTH_CHECK}]\non = true\n"

    with pytest.raises(ProfileWrongError, match=f"{WIDTH_CHECK}: unknown check"):
        load_profile("sample", texts)


def test_check_outcome_means_ready_or_ready_with_things_to_look_at() -> None:
    warning = ValidationWarning(check="words_in_title", scene_number=None, message="too long")

    clean = check_outcome(())
    with_warning = check_outcome((warning,))

    assert (clean.exit_code, clean.message) == (ExitCode.BUILT_CLEAN, "The brief is ready.")
    assert with_warning.exit_code == ExitCode.BUILT_WITH_THINGS_TO_LOOK_AT
    assert "- words_in_title, whole video: too long" in with_warning.message


def width_warnings_of(
    brief: Brief, files: FakeProjectFiles, video_folder: Path, renderer: FakeRenderer
) -> tuple[ValidationWarning, ...]:
    profile = load_profile_named_by_brief(brief, files)
    return run_validate(brief, profile, video_folder, files, renderer)


def test_b60_a_too_wide_label_word_warns_with_its_scene_label_and_word(
    files: FakeProjectFiles, video_folder: Path
) -> None:
    brief = labelled_brief("T", "fine", "an extraordinarily long")

    (warning,) = width_warnings_of(
        brief, files, video_folder, FakeRenderer(too_wide=("extraordinarily",))
    )

    assert (warning.check, warning.scene_number) == (WIDTH_CHECK, 1)
    assert warning.message == (
        "the word 'extraordinarily' in the label 'an extraordinarily long' is wider than "
        "960 pixels at size 62, so it runs off its line"
    )


def test_b60_a_too_wide_title_word_warns_for_the_whole_video_at_the_title_size(
    files: FakeProjectFiles, video_folder: Path
) -> None:
    brief = labelled_brief("Extraordinarily")
    renderer = FakeRenderer(too_wide=("Extraordinarily",))

    (warning,) = width_warnings_of(brief, files, video_folder, renderer)

    assert (warning.check, warning.scene_number) == (WIDTH_CHECK, None)
    assert "in the title 'Extraordinarily'" in warning.message
    assert "at size 120" in warning.message
    assert (120, 960) in renderer.sizes_asked_about


def test_b60_labels_are_measured_at_the_label_size(
    files: FakeProjectFiles, video_folder: Path
) -> None:
    renderer = FakeRenderer()

    width_warnings_of(labelled_brief("T", "fine"), files, video_folder, renderer)

    assert (62, 960) in renderer.sizes_asked_about


def test_b60_words_that_fit_are_not_warned(files: FakeProjectFiles, video_folder: Path) -> None:
    brief = labelled_brief("T", "short words")

    assert width_warnings_of(brief, files, video_folder, FakeRenderer()) == ()


def test_b60_a_width_warning_is_in_the_reel_check_outcome_and_does_not_stop_the_run(
    files: FakeProjectFiles, video_folder: Path
) -> None:
    brief = labelled_brief("T", "extraordinarily")
    profile = load_profile_named_by_brief(brief, files)
    station = ValidateStation(
        profile, video_folder, files, FakeRenderer(too_wide=("extraordinarily",))
    )

    job = station.run(Job(brief=brief))

    assert [warning.check for warning in job.warnings] == [WIDTH_CHECK]
    assert f"- {WIDTH_CHECK}, scene 1:" in check_outcome(job.warnings).message


def profile_with_pill(files: FakeProjectFiles, colour: str, contrast_min: float | None) -> Profile:
    """The sample profile with a new pill colour, and its label-contrast check set or removed."""
    texts = dict(files.read_profile("sample"))
    settings = texts["settings.toml"].replace(
        'label_background_colour = "#2B2B2B"', f'label_background_colour = "{colour}"'
    )
    assert colour in settings
    if contrast_min is None:
        settings = settings.replace("[checks.label_contrast]", "[checks.label_contrast_gone]")
        settings = settings.replace("\n[checks.label_contrast_gone]\non = true\nmin = 4.5\n", "")
        assert "label_contrast" not in settings
    else:
        settings = settings.replace("min = 4.5\n", f"min = {contrast_min}\n", 1)
    texts["settings.toml"] = settings
    return load_profile("sample", texts)


def contrast_warnings_of(
    profile: Profile, files: FakeProjectFiles, video_folder: Path
) -> list[ValidationWarning]:
    brief = read_brief(brief_text())
    warnings = run_validate(brief, profile, video_folder, files, FakeRenderer())
    return [warning for warning in warnings if warning.check == "label_contrast"]


def test_b60_a_label_pill_of_low_contrast_is_warned_for_the_whole_video(
    files: FakeProjectFiles, video_folder: Path
) -> None:
    profile = profile_with_pill(files, "#CCCCCC", 4.5)  # white on light grey

    (warning,) = contrast_warnings_of(profile, files, video_folder)

    assert warning.scene_number is None
    assert warning.message.startswith("the label colour #FFFFFF on its pill #CCCCCC")
    assert "the least is 4.50" in warning.message


def test_b60_the_profiles_pill_passes_the_contrast_check(
    files: FakeProjectFiles, video_folder: Path
) -> None:
    profile = profile_with_pill(files, "#2B2B2B", 4.5)

    assert contrast_warnings_of(profile, files, video_folder) == []


def test_b60_a_profile_without_the_contrast_check_does_not_warn(
    files: FakeProjectFiles, video_folder: Path
) -> None:
    profile = profile_with_pill(files, "#CCCCCC", None)

    assert contrast_warnings_of(profile, files, video_folder) == []


def test_b43_a_moving_scene_may_not_name_a_pan(files: FakeProjectFiles, video_folder: Path) -> None:
    brief = read_brief(
        brief_text(scene_lines="- Picture: A ship\n- Motion: mist\n- Camera: pan right\n")
    )
    texts = dict(files.read_profile("sample"))
    texts["settings.toml"] += (
        '\n[camera.moves."pan right"]\nzoom_from = 1.2\nzoom_to = 1.2\n'
        "across_from = 0.1\nacross_to = 0.9\nseconds = 4\n"
    )
    profile = load_profile("sample", texts)

    (problem,) = problems_of(brief, profile, video_folder, files)

    assert problem == (
        "scene 1: a moving scene has no camera move, but it names camera 'pan right'"
    )


# --- `reel check` also reads the video's post.toml (B128) ---

BAD_POST = b"[facebook]\n"


def test_b128_check_with_no_post_toml_is_just_the_brief(
    files: FakeProjectFiles, video_folder: Path
) -> None:
    brief = read_brief(brief_text())
    profile = load_profile_named_by_brief(brief, files)
    assert validate_for_check(brief, profile, video_folder, files, FakeRenderer()) == ()


def test_b128_check_names_a_post_toml_that_is_not_text(
    files: FakeProjectFiles, video_folder: Path
) -> None:
    files.files[video_folder / "post.toml"] = b"\xff\xfe"
    brief = read_brief(brief_text())
    profile = load_profile_named_by_brief(brief, files)

    with pytest.raises(BriefWrongError) as raised:
        validate_for_check(brief, profile, video_folder, files, FakeRenderer())

    assert any("post.toml cannot be read as text" in problem for problem in raised.value.problems)


def test_b128_check_with_a_wrong_post_toml_names_it(
    files: FakeProjectFiles, video_folder: Path
) -> None:
    files.files[video_folder / "post.toml"] = BAD_POST
    brief = read_brief(brief_text())
    profile = load_profile_named_by_brief(brief, files)

    with pytest.raises(BriefWrongError) as raised:
        validate_for_check(brief, profile, video_folder, files, FakeRenderer())

    assert any(
        "post.toml" in problem and "facebook.text" in problem for problem in raised.value.problems
    )


def test_b128_check_joins_the_brief_problems_and_the_post_problems(
    files: FakeProjectFiles, video_folder: Path
) -> None:
    files.files[video_folder / "post.toml"] = BAD_POST
    brief = image_brief("nowhere.png")
    profile = load_profile_named_by_brief(brief, files)

    with pytest.raises(BriefWrongError) as raised:
        validate_for_check(brief, profile, video_folder, files, FakeRenderer())

    text = "\n".join(raised.value.problems)
    assert "nowhere.png" in text
    assert "post.toml" in text


def test_b128_check_keeps_a_profile_error_as_it_is(
    files: FakeProjectFiles, video_folder: Path
) -> None:
    files.files[video_folder / "post.toml"] = BAD_POST
    del files.files[ROOT / "shared" / "fonts" / "InterDisplay-Bold.ttf"]
    brief = read_brief(brief_text())
    profile = load_profile("sample", dict(files.read_profile("sample")))

    with pytest.raises(ProfileWrongError):
        validate_for_check(brief, profile, video_folder, files, FakeRenderer())
