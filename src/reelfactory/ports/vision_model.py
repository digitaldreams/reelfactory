"""The vision model port: looks at pictures and answers about them."""

from collections.abc import Sequence
from pathlib import Path
from typing import Protocol

from reelfactory.domain.picture_questions import QuestionKind
from reelfactory.ports.tool import Tool


class VisionModel(Tool, Protocol):
    """Checks and ranks pictures, so a weak picture can be flagged or replaced."""

    def answer_yes_no(
        self,
        picture_path: Path,
        questions: Sequence[str],
        checking_prompt: str,
        description: str,
        kind: QuestionKind,
    ) -> tuple[bool, ...] | None:
        """Answer each question about one picture with yes (True) or no (False).

        `checking_prompt` is the profile's checking prompt text. Checks and facts are asked in
        separate calls (`kind`), because the model thinks at a different level for each. With
        fact questions the model also gets the picture's `description`, what it was made to show
        (B17). The answers come back in the same order as the questions, one per question.

        None means the checker gave no readable answer (decision 78). It is not a "no" and not a
        pass either: the caller says the checker could not answer, and does not call the
        picture weak for it.
        """
        ...

    def rank(self, picture_paths: Sequence[Path], ranking_prompt: str) -> tuple[int, ...]:
        """Return the positions of the pictures, best first, judged by `ranking_prompt` (B12).

        Every position appears once, so the result is a full ordering.
        """
        ...
