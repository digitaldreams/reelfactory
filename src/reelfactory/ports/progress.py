"""The progress port: says one short line about what the run is doing now.

It is for the human who watches a long run. It is not a tool (nothing to check or release) and
not the notifier, whose block is for endings: one fixed adapter, made by the wiring.
"""

from typing import Protocol


class Progress(Protocol):
    """Says short lines while the run goes on."""

    def say(self, line: str) -> None:
        """Say one short line, with no time in it: the adapter adds that."""
        ...
