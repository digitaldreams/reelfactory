"""The kinds of error the manager decides on (architecture section 7).

A weak result is not an error: it is data (`WeakResultFlag`) handled by its station.
"""

from datetime import datetime


class ReelfactoryError(Exception):
    """Base of every error a station or adapter raises, so the manager can catch one family."""


class TemporaryError(ReelfactoryError):
    """Server busy, time out or usage limit: the manager waits and retries."""

    def __init__(self, message: str, retry_at: datetime | None = None) -> None:
        if retry_at is not None and retry_at.tzinfo is None:
            raise ValueError("retry_at must be timezone-aware")
        super().__init__(message)
        self.retry_at = retry_at


class ToolNotReadyError(ReelfactoryError):
    """A tool is not running or not ready: carries the hint that tells the human how to fix it."""

    def __init__(self, message: str, fix_hint: str) -> None:
        super().__init__(message)
        self.fix_hint = fix_hint


class BriefWrongError(ReelfactoryError):
    """The brief is wrong: carries every problem found, not just the first."""

    def __init__(self, problems: list[str]) -> None:
        if not problems:
            raise ValueError(f"{type(self).__name__} needs at least one problem")
        super().__init__("; ".join(problems))
        self.problems = tuple(problems)


class ProfileWrongError(BriefWrongError):
    """The profile is wrong: the manager handles it like a wrong brief (architecture section 7)."""


class NumberCannotBeSaidError(BriefWrongError):
    """The text normalizer cannot say a number in a line, so the brief must change (decision 42)."""

    def __init__(self, number: str, written_text: str) -> None:
        super().__init__([f"the voice cannot say the number {number} in the line: {written_text}"])


class NothingUsableError(ReelfactoryError):
    """Work ran but nothing usable came out, so there is nothing to carry on with."""


class UnknownError(ReelfactoryError):
    """Anything not foreseen: the manager keeps the log and stops."""
