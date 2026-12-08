"""The notifier port: tells the human something."""

from typing import Protocol

from reelfactory.ports.tool import Tool


class Notifier(Tool, Protocol):
    """Reaches the human when a run needs attention or is done."""

    def notify(self, message: str) -> None:
        """Tell the human one short message."""
        ...
