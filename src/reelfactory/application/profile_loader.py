"""Build a Profile from the text of its files.

Like the brief reader, it works on text only: reading the profile folder is the project files
port's job. Every problem is collected and raised together as one ProfileWrongError, which the
manager handles like a wrong brief (architecture section 7).
"""

import tomllib
from collections.abc import Mapping

from pydantic import ValidationError

from reelfactory.application.validation_messages import plain_problems
from reelfactory.domain.errors import ProfileWrongError
from reelfactory.domain.profile import (
    GUIDE_FILE,
    PICTURE_CHECK_FILE,
    PICTURE_STYLE_FILE,
    REVIEW_FILE,
    SETTINGS_FILE,
    TEXT_FILES,
    Profile,
    ProfileSettings,
    ToolPort,
)

PROFILES_FOLDER = "profiles"

# Our own wording for the Pydantic error types a settings file can cause.
SETTING_REASONS = {
    "extra_forbidden": "unknown setting",
    "missing": "missing setting",
    "enum": f"unknown tool port, the known ones are: {', '.join(port.value for port in ToolPort)}",
}


def load_profile(name: str, settings_text: str, files: Mapping[str, str]) -> Profile:
    """Turn a profile's texts into a Profile, or raise ProfileWrongError with every problem.

    `files` maps a path inside the profile folder (for example `prompts/review.md`) to its text.
    A file that does not exist is simply absent from it.
    """
    settings, problems = _read_settings(settings_text)
    problems += _missing_file_problems(name, files)
    if settings is None or problems:
        # `settings is None` always comes with a problem; it is here so the type checker knows
        # that `settings` is a real ProfileSettings below.
        raise ProfileWrongError([f"profile '{name}': {problem}" for problem in problems])
    return Profile(
        name=name,
        settings=settings,
        picture_style=files[PICTURE_STYLE_FILE],
        picture_check=files[PICTURE_CHECK_FILE],
        review=files[REVIEW_FILE],
        guide=files[GUIDE_FILE],
    )


def _read_settings(settings_text: str) -> tuple[ProfileSettings | None, list[str]]:
    """Parse and validate `settings.toml`; return the settings, or None and what is wrong."""
    try:
        values = tomllib.loads(settings_text)
    except tomllib.TOMLDecodeError as error:
        return None, [f"{SETTINGS_FILE} is not valid TOML: {error}"]
    try:
        return ProfileSettings.model_validate(values), []
    except ValidationError as error:
        return None, _plain_messages(error)


def _plain_messages(error: ValidationError) -> list[str]:
    """One plain line for each wrong setting, naming it by its full name."""
    return [
        f"{SETTINGS_FILE}: {where + ': ' if where else ''}{reason}"
        for where, reason in plain_problems(error, SETTING_REASONS)
    ]


def _missing_file_problems(name: str, files: Mapping[str, str]) -> list[str]:
    return [
        f"missing file {PROFILES_FOLDER}/{name}/{path}" for path in TEXT_FILES if path not in files
    ]
