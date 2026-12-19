"""A picture style: one look (gouache, clay miniature) that any page can use (README 119)."""

from pydantic import BaseModel, ConfigDict, Field

from reelfactory.domain.timeline import Colour


class PictureStyle(BaseModel):
    """What `styles/<name>.md` says.

    - `look`: the text under the front matter, sent to the painter before the page's own rules
    - `motion`: words added to a scene's motion description, so a clip keeps the look
    - `review`: the look in a few words, for the `{style}` place in the page's review prompt
    - `paper_colour`: the colour of bare paper in this style; left out, the edges are not looked at
    """

    model_config = ConfigDict(frozen=True, extra="forbid", str_strip_whitespace=True)

    look: str = Field(min_length=1)
    motion: str = Field(min_length=1)
    review: str = Field(min_length=1)
    paper_colour: Colour | None = None
