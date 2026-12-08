"""A fake notifier: keeps the messages instead of sending them."""

from reelfactory.adapters.fakes.fake_tool import FakeTool


class FakeNotifier(FakeTool):
    def __init__(self) -> None:
        super().__init__()
        self.messages: list[str] = []

    def notify(self, message: str) -> None:
        self._start_work("notify", message)
        self.messages.append(message)
