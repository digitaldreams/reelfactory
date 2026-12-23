"""Read the text of a `styles/<name>.md` file into a PictureStyle, and put it into a profile.

The file is TOML front matter between two `+++` lines, then the look as plain text. Like the
brief reader, this works on text only: reading the folder is the project files port's job.
"""

import tomllib

from pydantic import ValidationError

from reelfactory.application.validation_messages import plain_problems
from reelfactory.domain.errors import ProfileWrongError
from reelfactory.domain.picture_style import PictureStyle
from reelfactory.domain.profile import Profile
from reelfactory.domain.project_layout import style_file

FENCE = "+++"
STYLE_PLACE = "{style}"  # where a review prompt wants the look in a few words
REASONS = {"extra_forbidden": "unknown setting", "missing": "missing setting"}


def read_style(name: str, text: str) -> PictureStyle:
    """Turn a style file's text into a PictureStyle, or raise ProfileWrongError."""
    file = style_file(name).as_posix()
    lines = [line.rstrip() for line in text.splitlines()]
    if lines.count(FENCE) < 2 or lines[0] != FENCE:
        raise ProfileWrongError([f"{file}: the settings must stand between two {FENCE} lines"])
    end = lines.index(FENCE, 1)
    try:
        settings = tomllib.loads("\n".join(lines[1:end]))
    except tomllib.TOMLDecodeError as error:
        raise ProfileWrongError([f"{file} is not valid TOML: {error}"]) from error
    if "look" in settings:
        raise ProfileWrongError([f"{file}: write the look under the second {FENCE} line"])
    try:
        return PictureStyle.model_validate({**settings, "look": "\n".join(lines[end + 1 :])})
    except ValidationError as error:
        problems = plain_problems(error, REASONS)
        raise ProfileWrongError([f"{file}: {where}: {why}" for where, why in problems]) from error


def with_style(profile: Profile, style: PictureStyle) -> Profile:
    """The same page, wearing this style. The look comes first, then the page's own rules."""
    pictures = profile.settings.pictures.model_copy(update={"paper_colour": style.paper_colour})
    return profile.model_copy(
        update={
            "settings": profile.settings.model_copy(update={"pictures": pictures}),
            "picture_style": f"{style.look} {profile.picture_style}",
            # A filmed scene has no painting to copy, so it needs the whole look (README 124).
            "motion_look": f"{style.motion}. {style.look}",
            "can_be_filmed": style.filmed,
            "review": profile.review.replace(STYLE_PLACE, style.review),
        }
    )
