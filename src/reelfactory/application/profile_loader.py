"""Build a Profile from the text of its files.

Like the brief reader, it works on text only: reading the profile folder is the project files
port's job. Every problem is collected and raised together as one ProfileWrongError, which the
manager handles like a wrong brief (architecture section 7).
"""

import tomllib
from collections.abc import Mapping

from pydantic import ValidationError

from reelfactory.application.checks import camera_move_problems, check_settings_problems
from reelfactory.application.picture_check_file import (
    CHECK_HEADING,
    PictureCheckFile,
    read_picture_check_file,
)
from reelfactory.application.question_file import read_question_file
from reelfactory.application.style_file import read_style, with_style
from reelfactory.application.validation_messages import plain_problems
from reelfactory.application.video_check_file import read_video_check_file
from reelfactory.domain.brief import Brief
from reelfactory.domain.errors import BriefWrongError, ProfileWrongError
from reelfactory.domain.profile import (
    CHANGE_PLACE,
    GUIDE_FILE,
    PICTURE_CHANGE_FILE,
    PICTURE_CHECK_FILE,
    PICTURE_RANK_FILE,
    PICTURE_STYLE_FILE,
    PROFILE_FILES,
    REVIEW_FILE,
    SETTINGS_FILE,
    VIDEO_CHECK_FILE,
    PictureChangePrompt,
    Profile,
    ProfileSettings,
    ToolPort,
)
from reelfactory.domain.project_layout import STYLES_FOLDER, profile_folder
from reelfactory.ports.project_files import ProjectFiles

# Our own wording for the Pydantic error types a settings file can cause.
SETTING_REASONS = {
    "extra_forbidden": "unknown setting",
    "missing": "missing setting",
    "enum": f"unknown tool port, the known ones are: {', '.join(port.value for port in ToolPort)}",
}


def load_profile(name: str, files: Mapping[str, str]) -> Profile:
    """Turn a profile's texts into a Profile, or raise ProfileWrongError with every problem.

    `files` is what the project files port returns: a path inside the profile folder (for
    example `settings.toml` or `prompts/review.md`) mapped to its text. A file that does not
    exist is simply absent from it.
    """
    settings, problems = _read_settings(files)
    problems += _missing_file_problems(name, files)
    picture_check, check_problems = _read_picture_check(files)
    problems += check_problems
    video_check, video_problems = read_video_check_file(files.get(VIDEO_CHECK_FILE, ""))
    problems += video_problems
    picture_change, change_problems = _read_picture_change(files)
    problems += change_problems
    if settings is None or problems:
        # `settings is None` always comes with a problem; it is here so the type checker knows
        # that `settings` is a real ProfileSettings below.
        raise ProfileWrongError([f"profile '{name}': {problem}" for problem in problems])
    return Profile(
        name=name,
        settings=settings,
        picture_style=files[PICTURE_STYLE_FILE],
        picture_check=picture_check.judging_prompt,
        check_questions=picture_check.check_questions,
        fact_questions=picture_check.fact_questions,
        picture_rank=files[PICTURE_RANK_FILE],
        picture_change=picture_change,
        video_check=video_check,
        review=files[REVIEW_FILE],
        guide=files[GUIDE_FILE],
    )


def _read_picture_check(files: Mapping[str, str]) -> tuple[PictureCheckFile, list[str]]:
    """Split the picture-check prompt; a missing file is reported by `_missing_file_problems`."""
    return read_picture_check_file(files.get(PICTURE_CHECK_FILE, ""))


def _read_picture_change(files: Mapping[str, str]) -> tuple[PictureChangePrompt, list[str]]:
    """What the picture changer is asked, and the questions about its picture (README 134).

    A missing file is reported by `_missing_file_problems`.
    """
    text = files.get(PICTURE_CHANGE_FILE, CHANGE_PLACE)
    parsed, problems = read_question_file(text, PICTURE_CHANGE_FILE, (CHECK_HEADING,))
    if CHANGE_PLACE not in parsed.judging_prompt:
        problems.append(
            f"{PICTURE_CHANGE_FILE}: write {CHANGE_PLACE} where the text of the Change goes"
        )
    questions = parsed.questions[CHECK_HEADING]
    return PictureChangePrompt(request=parsed.judging_prompt, questions=questions), problems


def _read_settings(files: Mapping[str, str]) -> tuple[ProfileSettings | None, list[str]]:
    """Parse and validate `settings.toml`; return the settings, or None and what is wrong.

    A missing settings file is reported by `_missing_file_problems`, not here.
    """
    if SETTINGS_FILE not in files:
        return None, []
    settings_text = files[SETTINGS_FILE]
    try:
        values = tomllib.loads(settings_text)
    except tomllib.TOMLDecodeError as error:
        return None, [f"{SETTINGS_FILE} is not valid TOML: {error}"]
    try:
        settings = ProfileSettings.model_validate(values)
    except ValidationError as error:
        return None, _plain_messages(error)
    check_problems = check_settings_problems(settings.checks)
    check_problems += camera_move_problems(settings.checks, list(settings.camera.moves))
    return settings, [f"{SETTINGS_FILE}: {problem}" for problem in check_problems]


def _plain_messages(error: ValidationError) -> list[str]:
    """One plain line for each wrong setting, naming it by its full name."""
    return [
        f"{SETTINGS_FILE}: {where + ': ' if where else ''}{reason}"
        for where, reason in plain_problems(error, SETTING_REASONS)
    ]


def _missing_file_problems(name: str, files: Mapping[str, str]) -> list[str]:
    return [
        f"missing file {profile_folder(name) / path}" for path in PROFILE_FILES if path not in files
    ]


def load_profile_named_by_brief(brief: Brief, files: ProjectFiles) -> Profile:
    """Read the profile the brief names, with its picture style put on.

    A profile that does not exist is a brief error.

    The port returns nothing for a missing profile folder, which is told apart here from a
    broken profile (that one raises ProfileWrongError from `load_profile`).
    A folder that holds none of the profile's files counts as not existing.
    """
    texts = files.read_profile(brief.profile)
    if not texts:
        raise BriefWrongError(
            [
                f"the brief names profile '{brief.profile}', "
                f"but the folder {profile_folder(brief.profile)}/ does not exist "
                "or has none of its files"
            ]
        )
    return _in_its_style(load_profile(brief.profile, texts), brief, files)


def _in_its_style(profile: Profile, brief: Brief, files: ProjectFiles) -> Profile:
    """Put on the style the brief names, else the page's own; a page without one stays as it is."""
    page_style = profile.settings.pictures.style
    if page_style is None:
        if brief.style is not None:
            raise BriefWrongError(
                [
                    f"the brief names style '{brief.style}', but the page '{profile.name}' takes "
                    "no styles: its settings have no [pictures] style"
                ]
            )
        return profile
    name = brief.style or page_style
    styles = files.read_styles()
    if name not in styles:
        known = ", ".join(styles) or "none"
        problem = f"there is no style '{name}' in {STYLES_FOLDER}/, the known ones are: {known}"
        if brief.style is not None:
            raise BriefWrongError([problem])
        raise ProfileWrongError([f"profile '{profile.name}': {problem}"])
    return with_style(profile, read_style(name, styles[name]))
