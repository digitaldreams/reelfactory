"""A fake vision model: answers from a script the test gives it, so every path can be driven."""

from collections.abc import Mapping, Sequence
from pathlib import Path

from reelfactory.adapters.fakes.fake_tool import Call, FakeTool
from reelfactory.domain.picture_questions import QuestionKind


class FakeVisionModel(FakeTool):
    def __init__(
        self, not_ready: str | None = None, *, shared_calls: list[Call] | None = None
    ) -> None:
        super().__init__(not_ready, shared_calls=shared_calls)
        self._answers: dict[Path, tuple[bool, ...] | None] = {}
        self._no_to: dict[Path, set[str]] = {}
        self._ranking: tuple[int, ...] | None = None

    def answer_for(self, picture_path: Path, answers: tuple[bool, ...]) -> None:
        """Answer these yes/no values for this picture. Other pictures get "yes" to everything."""
        self._refuse_mixing(picture_path, self._no_to)
        self._answers[picture_path] = answers

    def no_answer_for(self, picture_path: Path) -> None:
        """Give no readable answer for this picture: `answer_yes_no` returns None (decision 78)."""
        self._refuse_mixing(picture_path, self._no_to)
        self._answers[picture_path] = None

    def say_no_to(self, picture_path: Path, question: str) -> None:
        """Answer "no" to this question about this picture; every other question stays "yes"."""
        self._refuse_mixing(picture_path, self._answers)
        self._no_to.setdefault(picture_path, set()).add(question)

    @staticmethod
    def _refuse_mixing(picture_path: Path, other_way: Mapping[Path, object]) -> None:
        """Fail at the scripting line that is wrong, not later when answers are asked for."""
        if picture_path in other_way:
            raise ValueError(
                f"{picture_path} is scripted with both answer_for or no_answer_for "
                "and say_no_to: use one way per picture"
            )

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
        refused = self._no_to.get(picture_path, set())
        answers = self._answers.get(
            picture_path, tuple(question not in refused for question in questions)
        )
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
