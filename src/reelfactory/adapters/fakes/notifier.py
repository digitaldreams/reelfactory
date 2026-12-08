"""A fake notifier: keeps the messages instead of sending them."""

from reelfactory.adapters.fakes.fake_tool import FakeTool


class FakeNotifier(FakeTool):
    def __init__(self, not_ready: str | None = None) -> None:
        super().__init__(not_ready)
        self.messages: list[str] = []

    def notify(self, message: str) -> None:
        self._start_work("notify", message)
        self.messages.append(message)
