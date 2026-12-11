"""A fake art reviewer: answers from a script the test gives it, so every path can be driven."""

from collections import deque
from pathlib import Path

from reelfactory.adapters.fakes.fake_tool import Call, FakeTool

# An answer that no station can read scores from, to drive the "ask once more" path (B73).
BROKEN_ANSWER = "I looked at both sheets but cannot put numbers on them."


class FakeArtReviewer(FakeTool):
    """Gives the scripted answers in order; once they run out, or with none, it gives nothing.

    `calls` holds one entry per `review` call: the two sheet paths and the prompt, as given.
    """

    def __init__(
        self, not_ready: str | None = None, *, shared_calls: list[Call] | None = None
    ) -> None:
        super().__init__(not_ready, shared_calls=shared_calls)
        self._answers: deque[str | None] = deque()

    def answer_with(self, *answers: str | None) -> None:
        """Queue these answers: text, a broken text such as BROKEN_ANSWER, or None for nothing."""
        self._answers.extend(answers)

    def review(self, sheet_path: Path, reference_sheet_path: Path, prompt: str) -> str | None:
        self._start_work("review", sheet_path, reference_sheet_path, prompt)
        if not self._answers:
            return None
        return self._answers.popleft()
