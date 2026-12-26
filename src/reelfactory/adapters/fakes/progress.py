"""A fake progress: keeps the lines, so a test reads what the run said, in order."""


class FakeProgress:
    """Not a tool: it has no `check_ready` and no `release`."""

    def __init__(self) -> None:
        self.lines: list[str] = []

    def say(self, line: str) -> None:
        self.lines.append(line)
