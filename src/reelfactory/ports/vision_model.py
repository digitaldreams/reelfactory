"""The vision model port: looks at pictures and answers about them."""

from collections.abc import Sequence
from pathlib import Path
from typing import Protocol

from reelfactory.ports.tool import Tool


class VisionModel(Tool, Protocol):
    """Checks and ranks pictures, so a weak picture can be flagged or replaced."""

    def answer_yes_no(
        self, picture_path: Path, questions: Sequence[str], checking_prompt: str
    ) -> tuple[bool, ...]:
        """Answer each question about one picture with yes (True) or no (False).

        `checking_prompt` is the profile's checking prompt text. The answers come back in the
        same order as the questions, one per question.
        """
        ...

    def rank(self, picture_paths: Sequence[Path], ranking_prompt: str) -> tuple[int, ...]:
        """Return the positions of the pictures, best first, judged by `ranking_prompt` (B12).

        Every position appears once, so the result is a full ordering.
        """
        ...
