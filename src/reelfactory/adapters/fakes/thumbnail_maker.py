"""A fake thumbnail maker: writes a placeholder file and remembers what it was asked."""

from reelfactory.domain.errors import UnknownError
from reelfactory.domain.thumbnail import NumberedThumbnail


class FakeThumbnailMaker:
    """Answers like the real maker for a picture that is there, and says no to one that is not."""

    def __init__(self) -> None:
        self.made: list[NumberedThumbnail] = []

    def make(self, request: NumberedThumbnail) -> None:
        if not request.source.is_file():
            raise UnknownError(f"the picture {request.source.name} cannot be read: no such file")
        request.output.parent.mkdir(parents=True, exist_ok=True)
        request.output.write_bytes(request.source.read_bytes() + request.text.encode("utf-8"))
        self.made.append(request)
