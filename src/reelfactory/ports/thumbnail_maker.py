"""The thumbnail maker port: puts the reel's number on a picture and writes the result."""

from typing import Protocol

from reelfactory.domain.thumbnail import NumberedThumbnail


class ThumbnailMaker(Protocol):
    """Makes the numbered thumbnail, so the export does not know the picture library.

    It is not a tool: it has no model to load and nothing to be ready for.
    """

    def make(self, request: NumberedThumbnail) -> None:
        """Write `request.output`: the source picture filling the frame, the text on a pill.

        The source is never changed. Raises UnknownError when the picture cannot be read, the
        text does not fit inside the frame, or the result cannot be written.
        """
        ...
