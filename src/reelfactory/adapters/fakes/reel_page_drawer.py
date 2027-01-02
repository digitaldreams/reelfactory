"""A fake page drawer: a short plain text that names the reel, so tests do not need the template."""

from reelfactory.domain.reel_detail import ReelDetail


class FakeReelPageDrawer:
    """Remembers every value it was given."""

    def __init__(self) -> None:
        self.drawn: list[ReelDetail] = []

    def draw(self, detail: ReelDetail) -> str:
        self.drawn.append(detail)
        return f"Fake page of {detail.video_id}: {detail.title}\n"
