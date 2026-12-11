"""A fake vision model: answers from a script the test gives it, so every path can be driven."""

from collections.abc import Sequence
from pathlib import Path

from reelfactory.adapters.fakes.fake_tool import FakeTool
from reelfactory.domain.picture_questions import QuestionKind


class FakeVisionModel(FakeTool):
    def __init__(self, not_ready: str | None = None) -> None:
        super().__init__(not_ready)
        self._answers: dict[Path, tuple[bool, ...] | None] = {}
        self._ranking: tuple[int, ...] | None = None

    def answer_for(self, picture_path: Path, answers: tuple[bool, ...]) -> None:
        """Answer these yes/no values for this picture. Other pictures get "yes" to everything."""
        self._answers[picture_path] = answers

    def no_answer_for(self, picture_path: Path) -> None:
        """Give no readable answer for this picture: `answer_yes_no` returns None (decision 78)."""
        self._answers[picture_path] = None

    def rank_as(self, order: tuple[int, ...]) -> None:
        """Return this order from every `rank` call. Without it, `rank` keeps the given order."""
        self._ranking = order

    def answer_yes_no(
        self,
        picture_path: Path,
        questions: Sequence[str],
        checking_prompt: str,
        description: str,
        kind: QuestionKind,
    ) -> tuple[bool, ...] | None:
        self._start_work(
            "answer_yes_no", picture_path, tuple(questions), checking_prompt, description, kind
        )
        answers = self._answers.get(picture_path, (True,) * len(questions))
        if answers is not None and len(answers) != len(questions):
            raise ValueError(
                f"the script has {len(answers)} answers for {len(questions)} questions"
            )
        return answers

    def rank(self, picture_paths: Sequence[Path], ranking_prompt: str) -> tuple[int, ...]:
        self._start_work("rank", tuple(picture_paths), ranking_prompt)
        positions = tuple(range(len(picture_paths)))
        if self._ranking is None:
            return positions
        if sorted(self._ranking) != list(positions):
            raise ValueError(
                f"the ranking script {self._ranking} is not one of each of {positions}"
            )
        return self._ranking
