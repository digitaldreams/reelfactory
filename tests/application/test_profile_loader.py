"""Tests for loading a profile from text (T1.4): the sample loads, bad settings are named."""

from pathlib import Path

import pytest
from sample_profile_files import SAMPLE_FOLDER, sample_files

from reelfactory.adapters.fakes.project_files import FakeProjectFiles
from reelfactory.application.brief_reader import read_brief
from reelfactory.application.profile_loader import load_profile, load_profile_named_by_brief
from reelfactory.domain.errors import BriefWrongError, ProfileWrongError
from reelfactory.domain.profile import PROFILE_FILES, SETTINGS_FILE, ToolPort, WaitingSettings


def sample_settings() -> str:
    return (SAMPLE_FOLDER / "settings.toml").read_text(encoding="utf-8")


def with_settings(settings_text: str) -> dict[str, str]:
    return {**sample_files(), SETTINGS_FILE: settings_text}


def problems_of_files(files: dict[str, str]) -> tuple[str, ...]:
    with pytest.raises(ProfileWrongError) as caught:
        load_profile("sample", files)
    return caught.value.problems


def problems_of(settings_text: str) -> tuple[str, ...]:
    return problems_of_files(with_settings(settings_text))


def test_the_sample_profile_loads() -> None:
    profile = load_profile("sample", sample_files())
    assert profile.name == "sample"
    assert profile.settings.language == "en"
    assert (profile.settings.video.width, profile.settings.video.height) == (1080, 1920)
    assert profile.settings.facts.required is True
    assert profile.settings.checks["words_in_title"].max == 5
    assert set(profile.settings.adapters) == set(ToolPort)
    uses = {port: adapter.use for port, adapter in profile.settings.adapters.items()}
    assert uses.pop(ToolPort.NOTIFIER) == "terminal"
    assert uses.pop(ToolPort.TEXT_NORMALIZER) == "english"
    assert set(uses.values()) == {"fake"}
    assert "sample profile" in profile.review
    assert "sample profile" in profile.picture_rank
    assert (SAMPLE_FOLDER / "theme").is_dir()


def test_the_sample_profile_has_its_text_style() -> None:
    text = load_profile("sample", sample_files()).settings.text

    assert text.font == "fonts/InterDisplay-Bold.ttf"
    assert (text.title_size, text.title_height, text.title_outline_width) == (120, 520, 12)
    assert (text.label_size, text.label_height, text.widest_line) == (62, 300, 960)
    assert text.title_colour == "#FFFFFF"


def test_adapter_options_are_kept() -> None:
    text = sample_settings() + '\n[adapters.notifier.options]\nchannel = "x"\nretries = 3\n'
    profile = load_profile("sample", with_settings(text))
    assert profile.settings.adapters[ToolPort.NOTIFIER].options == {"channel": "x", "retries": 3}


def test_a_check_without_limits_is_on() -> None:
    profile = load_profile(
        "sample", with_settings(sample_settings() + "\n[checks.picture_without_backup]\n")
    )
    assert profile.settings.checks["picture_without_backup"].on is True


@pytest.mark.parametrize(
    ("old", "new", "expected"),
    [
        ("width = 1080", "widht = 1080", "video.widht: unknown setting"),
        ("width = 1080", "width = 1080\nwidht = 5", "video.widht: unknown setting"),
        ("width = 1080", "", "video.width: missing setting"),
        ("width = 1080", 'width = "wide"', "video.width: Input should be a valid integer"),
        ("width = 1080", "width = 0", "video.width: Input should be greater than 0"),
        ("fps = 30", "", "video.fps: missing setting"),
        ("fps = 30", "fps = 0", "video.fps: Input should be greater than 0"),
        (
            'default = "slow push in"',
            'default = "swoop"',
            "camera: the default move 'swoop' is not",
        ),
        (
            'title_colour = "#FFFFFF"',
            'title_colour = "white"',
            "text.title_colour: String should match",
        ),
        (
            'title_colour = "#FFFFFF"',
            'title_colour = "#FFF"',
            "text.title_colour: String should match",
        ),
        (
            'label_colour = "#FFFFFF"',
            "label_colour = 5",
            "text.label_colour: Input should be a valid",
        ),
        ("title_size = 120", "title_size = 0", "text.title_size: Input should be greater than 0"),
        (
            "title_size = 120",
            "title_size = 12.5",
            "text.title_size: Input should be a valid integer",
        ),
        ("widest_line = 960", "", "text.widest_line: missing setting"),
        (
            "label_gap = 20",
            "label_gap = -1",
            "text.label_gap: Input should be greater than or equal",
        ),
        ("label_gap = 20", "label_gaps = 20", "text.label_gaps: unknown setting"),
        ('font = "fonts/InterDisplay-Bold.ttf"', "", "text.font: missing setting"),
        ("zoom_to = 1.2", "zoom_to = 0.9", "camera.moves.slow push in.zoom_to: Input should be"),
        ("zoom_to = 1.2", "zoom_to = 0", "camera.moves.slow push in.zoom_to: Input should be"),
        ("zoom_to = 1.2", "zoom_to = true", "camera.moves.slow push in.zoom_to: Input should be"),
        ("seconds = 3", 'seconds = "3"', "camera.moves.slow push in.seconds: Input should be"),
        ("effects_level = 0.3", "effects_level = 1.5", "sound.effects_level: Input should be"),
        ("title_seconds = 2.5", "", "timing.title_seconds: missing setting"),
        (
            "max_megabytes = 80",
            "max_megabytes = 0",
            "finish.max_megabytes: Input should be greater",
        ),
        ("true_peak_dbtp = -1.5", "true_peak_dbtp = 3", "finish.true_peak_dbtp: Input should be"),
        (
            "true_peak_limit_dbtp = -1.0",
            "true_peak_limit_dbtp = -2.0",
            "the true peak limit cannot be below the true peak aim",
        ),
        ("loudness_lufs = -14", "", "finish.loudness_lufs: missing setting"),
        ("loudness_lufs = -14", "loudness_lufz = -14", "finish.loudness_lufz: unknown setting"),
        ("look_columns = 4", "look_columns = 0", "sheets.look_columns: Input should be greater"),
        ("look_rows = 3", "", "sheets.look_rows: missing setting"),
        ("picture_width = 270", "picture_width = 0", "sheets.picture_width: Input should be"),
        ("preview_moments = [0.3, 0.85]", "preview_moments = []", "sheets.preview_moments:"),
        ("preview_moments = [0.3, 0.85]", "preview_moments = [1.5]", "sheets.preview_moments"),
        ("look_rows = 3", "look_rowz = 3", "sheets.look_rowz: unknown setting"),
        ("required = true", 'required = "yes"', "facts.required: Input should be a valid boolean"),
        ('language = "en"', "", "language: missing setting"),
        ("max = 22", "limt = 22", "checks.words_per_voice_line.limt: unknown setting"),
        ("max = 22", 'max = "22"', "checks.words_per_voice_line.max: Input should be a valid"),
        ("max = 22", "max = true", "checks.words_per_voice_line.max: Input should be a valid"),
        ("min = 8", 'min = "8"', "checks.words_per_voice_line.min: Input should be a valid"),
        ('[adapters.notifier]\nuse = "terminal"', "", "no adapter chosen for: notifier"),
        (
            '[adapters.notifier]\nuse = "terminal"',
            '[adapters.mailer]\nuse = "fake"',
            "adapters.mailer: unknown tool port, the known ones are: image_generator",
        ),
        ('[adapters.notifier]\nuse = "terminal"', "[adapters.notifier]", "adapters.notifier.use"),
    ],
)
def test_a_bad_setting_is_named(old: str, new: str, expected: str) -> None:
    assert old in sample_settings()
    problems = problems_of(sample_settings().replace(old, new))
    assert any(expected in problem for problem in problems), problems
    assert all(problem.startswith("profile 'sample': settings.toml") for problem in problems)


def test_a_list_option_is_kept_but_a_list_of_tables_is_not() -> None:
    good = sample_settings() + '\n[adapters.notifier.options]\nto = ["a", "b"]\n'
    profile = load_profile("sample", with_settings(good))
    assert profile.settings.adapters[ToolPort.NOTIFIER].options == {"to": ["a", "b"]}
    bad = sample_settings() + "\n[adapters.notifier.options]\nto = [[1]]\n"
    assert any("'to' must be text" in problem for problem in problems_of(bad))


def test_options_that_are_not_a_table_are_reported() -> None:
    old = '[adapters.notifier]\nuse = "terminal"'
    problems = problems_of(sample_settings().replace(old, old + "\noptions = 5"))
    assert any("adapters.notifier.options" in problem for problem in problems)


def test_a_nested_table_in_options_is_one_plain_problem() -> None:
    text = sample_settings() + "\n[adapters.notifier.options.deep]\nx = 1\n"
    problems = problems_of(text)
    assert problems == (
        "profile 'sample': settings.toml: adapters.notifier.options: "
        "'deep' must be text, a number, true/false or a list of them",
    )


def test_malformed_toml_is_reported() -> None:
    problems = problems_of("language = ")
    assert len(problems) == 1
    assert "settings.toml is not valid TOML" in problems[0]


@pytest.mark.parametrize("path", PROFILE_FILES)
def test_a_missing_text_file_fails_with_its_path(path: str) -> None:
    files = sample_files()
    del files[path]
    problems = problems_of_files(files)
    assert problems == (f"profile 'sample': missing file profiles/sample/{path}",)


def test_every_problem_is_reported_at_once() -> None:
    files = sample_files()
    del files["guide.md"]
    del files["prompts/review.md"]
    files[SETTINGS_FILE] = sample_settings().replace("width = 1080", "widht = 1080")
    problems = problems_of_files(files)
    assert len(problems) == 4
    joined = "\n".join(problems)
    assert "video.widht" in joined
    assert "video.width: missing setting" in joined
    assert "profiles/sample/guide.md" in joined
    assert "profiles/sample/prompts/review.md" in joined


def test_a_profile_folder_that_is_missing_or_empty_is_a_brief_error_naming_it() -> None:
    brief = read_brief(
        '+++\nschema = 1\nid = "demo"\nprofile = "coffee-bd"\ntitle = "T"\n+++\n\n'
        "## Scene 1\n- Line: Hello.\n- Picture: A ship\n"
    )
    with pytest.raises(BriefWrongError) as caught:
        load_profile_named_by_brief(brief, FakeProjectFiles(Path("/project"), {}))
    (problem,) = caught.value.problems
    assert "coffee-bd" in problem
    assert "profiles/coffee-bd/ does not exist or has none of its files" in problem


def settings_with(checks_text: str) -> str:
    start = sample_settings().index("# Taste checks.")
    end = sample_settings().index("# One adapter")
    return sample_settings()[:start] + checks_text + "\n" + sample_settings()[end:]


@pytest.mark.parametrize(
    ("checks_text", "expected"),
    [
        (
            "[checks.poetry_score]\non = true\n",
            "checks.poetry_score: unknown check, the known ones are: words_per_voice_line",
        ),
        ("[checks.words_in_title]\non = true\n", "checks.words_in_title: needs a min or a max"),
        ("[checks.flagged_words]\non = true\n", "checks.flagged_words: needs a list of words"),
        (
            '[checks.words_in_title]\nmax = 5\nwords = ["x"]\n',
            "checks.words_in_title: this check takes no list of words",
        ),
    ],
)
def test_b07_a_check_the_engine_cannot_run_is_a_profile_error(
    checks_text: str, expected: str
) -> None:
    (problem,) = problems_of(settings_with(checks_text))
    assert expected in problem


def test_b07_a_check_that_is_off_needs_no_limit() -> None:
    profile = load_profile(
        "sample", with_settings(settings_with("[checks.words_in_title]\non = false\n"))
    )
    assert profile.settings.checks["words_in_title"].on is False


def test_b07_flagged_words_come_from_the_profile() -> None:
    text = settings_with('[checks.flagged_words]\nwords = ["neon", "নীল"]\n')
    profile = load_profile("sample", with_settings(text))
    assert profile.settings.checks["flagged_words"].words == ["neon", "নীল"]


def test_the_sample_profile_has_its_waiting_numbers() -> None:
    profile = load_profile("sample", sample_files())
    assert profile.settings.waiting == WaitingSettings(
        retries=3, extra_minutes=2, default_minutes=30, give_up_after_hours=6
    )


def test_a_profile_without_a_waiting_table_is_a_profile_error() -> None:
    files = {**sample_files(), SETTINGS_FILE: sample_settings().replace("[waiting]", "[other]")}
    problems = problems_of_files(files)
    assert any("waiting: missing setting" in problem for problem in problems)


def test_the_sample_profile_sets_the_timeline_numbers() -> None:
    settings = load_profile("sample", sample_files()).settings

    assert settings.video.fps == 30
    assert settings.camera.default == "slow push in"
    assert set(settings.camera.moves) == {"slow push in", "still"}
    assert settings.timing.text_fade_out_seconds == 0.28
    assert settings.sound.effects_level == 0.3
    assert settings.end_card is None


def test_an_end_card_table_sets_the_end_card() -> None:
    text = sample_settings() + '\n[end_card]\nfile = "end.png"\nseconds = 2\n'

    end_card = load_profile("sample", with_settings(text)).settings.end_card

    assert end_card is not None
    assert (end_card.file, end_card.seconds) == ("end.png", 2)


def test_a_profile_without_a_pictures_table_is_a_profile_error() -> None:
    files = {**sample_files(), SETTINGS_FILE: sample_settings().replace("[pictures]", "[other]")}
    problems = problems_of_files(files)
    assert any("pictures: missing setting" in problem for problem in problems), problems


def test_zero_picture_options_is_a_profile_error() -> None:
    problems = problems_of(sample_settings().replace("options = 4", "options = 0"))
    assert any("pictures.options" in problem for problem in problems), problems


def test_the_sample_profile_lists_its_people_words() -> None:
    profile = load_profile("sample", sample_files())
    assert "woman" in profile.settings.motion.people_words


def test_a_blank_people_word_is_a_profile_error() -> None:
    old = 'people_words = ["person"'
    assert old in sample_settings()
    problems = problems_of(sample_settings().replace(old, 'people_words = ["  ", "person"'))
    assert any("people_words" in problem and "blank" in problem for problem in problems), problems


def test_a_profile_without_a_motion_table_is_a_profile_error() -> None:
    files = {**sample_files(), SETTINGS_FILE: sample_settings().replace("[motion]", "[other]")}
    problems = problems_of_files(files)
    assert any("motion: missing setting" in problem for problem in problems), problems


def settings_with_one_value(old: str, new: str) -> str:
    return sample_settings().replace(old, new, 1)


@pytest.mark.parametrize(
    ("setting", "name"),
    [("label_padding = 28", "label_padding"), ("title_outline_width = 12", "title_outline_width")],
)
def test_98_a_line_plus_twice_the_pill_or_outline_that_exactly_fills_the_video_passes(
    setting: str, name: str
) -> None:
    """Video 1080 wide, widest_line 960: so the pill or outline may be at most 60 each side."""
    text = settings_with_one_value(setting, f"{name} = 60")

    profile = load_profile("sample", with_settings(text))

    assert getattr(profile.settings.text, name) == 60


@pytest.mark.parametrize(
    ("setting", "name"),
    [("label_padding = 28", "label_padding"), ("title_outline_width = 12", "title_outline_width")],
)
def test_98_one_more_pixel_of_padding_is_a_profile_error_naming_the_numbers(
    setting: str, name: str
) -> None:
    text = settings_with_one_value(setting, f"{name} = 61")

    problems = problems_of(text)

    assert any(
        f"text.widest_line 960 plus twice text.{name} 61 is 1082, wider than the video width 1080"
        in problem
        for problem in problems
    )


def test_98_when_both_are_too_wide_one_message_names_the_pill_and_the_outline() -> None:
    text = settings_with_one_value("label_padding = 28", "label_padding = 61")
    text = text.replace("title_outline_width = 12", "title_outline_width = 61", 1)

    problems = problems_of(text)

    both = [problem for problem in problems if "label_padding 61" in problem]
    assert len(both) == 1
    assert "title_outline_width 61" in both[0]
