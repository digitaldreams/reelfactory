"""The reel page port: turns one reel's details into the text of its page."""

from typing import Protocol

from reelfactory.domain.reel_detail import ReelDetail


class ReelPageDrawer(Protocol):
    """Draws the detail page, so the command does not know the template library.

    It is not a tool: it reads no file of the reel and has nothing to be ready for.
    """

    def draw(self, detail: ReelDetail) -> str:
        """The whole page as one text that needs no other file. The same value gives the same text.

        It shows only what `detail` holds and decides nothing about the reel. Raises UnknownError
        when the page cannot be drawn.
        """
        ...
