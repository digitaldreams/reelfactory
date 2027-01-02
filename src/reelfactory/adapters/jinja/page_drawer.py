"""Draws the detail page from its template (README 155, B141, B142).

The template only shows the value: this module adds a few ways of showing things (a mark for a
state, a number of seconds, an address made safe for the browser) and nothing about a reel.
"""

from pathlib import Path
from urllib.parse import quote

from jinja2 import Environment, FileSystemLoader, StrictUndefined, TemplateError

from reelfactory.domain.errors import UnknownError
from reelfactory.domain.reel_detail import ReelDetail, StepKind, StepName, StepState, VoiceLabel
from reelfactory.domain.reel_detail_tabs import PictureState, VoiceSource

TEMPLATES = Path(__file__).parent / "templates"
PAGE_TEMPLATE = "page.html"

# One mark for each state, so a state is never told by colour alone: the word comes next to it.
MARKS = {
    StepKind.DONE: "\u2713",
    StepKind.DONE_WITH_FLAGS: "!",
    StepKind.NOT_RUN: "\u25cb",
    StepKind.NOT_NEEDED: "\u2013",
    StepKind.OUT_OF_DATE: "\u21bb",
}


def address_for_browser(address: str) -> str:
    """Each part of a relative address made safe, so a space or a `#` in a name still works.

    The slashes and the `..` parts stay as they are. The template escapes the result for HTML.
    """
    return "/".join(quote(part, safe="") for part in address.split("/"))


def mark_of(state: StepState) -> str:
    return MARKS[state.kind]


def words_of(state: StepState) -> str:
    """The state in words; a count of flags (warnings on the Script step) is said with it."""
    if state.kind is not StepKind.DONE_WITH_FLAGS:
        return state.kind.value
    noun = "warning" if state.step is StepName.SCRIPT else "flag"
    plural = "" if state.count == 1 else "s"
    return f"done, {state.count} {noun}{plural}"


def seconds_text(seconds: float | None) -> str:
    """Seconds with one decimal; a time nobody could tell is `-`, never 0."""
    if seconds is None:
        return "-"
    return f"{seconds:.1f} s"


def make_environment() -> Environment:
    """Text is escaped always; a name the template asks for and the value lacks is an error."""
    environment = Environment(
        loader=FileSystemLoader(TEMPLATES),
        autoescape=True,
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    # The template compares against the enum, so rewording a state cannot silently switch a branch.
    environment.globals["PictureState"] = PictureState
    environment.globals["VoiceSource"] = VoiceSource
    environment.globals["VoiceLabel"] = VoiceLabel
    environment.filters["address"] = address_for_browser
    environment.filters["mark"] = mark_of
    environment.filters["words"] = words_of
    environment.filters["seconds"] = seconds_text
    return environment


class JinjaReelPageDrawer:
    """Draws the page as one text: its styles and script sit inside it."""

    def __init__(self) -> None:
        self._environment = make_environment()

    def draw(self, detail: ReelDetail) -> str:
        try:
            return self._environment.get_template(PAGE_TEMPLATE).render(detail=detail)
        except TemplateError as error:
            raise UnknownError(f"the page of {detail.video_id} cannot be drawn: {error}") from error
