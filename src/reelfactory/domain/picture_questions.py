"""The yes/no questions a vision model is asked about a picture."""

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class QuestionKind(StrEnum):
    """Checks look at the picture alone; facts judge it against what it should show (B17, B21).

    They are asked in separate calls, because the vision model thinks harder about facts.
    """

    CHECK = "check"
    FACT = "fact"


class PictureQuestion(BaseModel):
    """One yes/no question, and which answer is the good one (README 115).

    `good_answer` is False for a question such as "Can you read any words?". A small model
    answers that better than "Is the picture free of words?".

    `only_if` is another yes/no question that is asked first. When its answer is no, this
    question is not asked and counts as good: without a hand there is no bad hand.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    text: str = Field(min_length=1)
    good_answer: bool = True
    only_if: str | None = None

    @property
    def shown(self) -> str:
        """The question as the job and the report show it."""
        return self.text if self.good_answer else f"{self.text} (good answer: no)"

    @property
    def line(self) -> str:
        """The whole question as one text, so a change in any part of it is seen."""
        return self.shown if self.only_if is None else f'If yes to "{self.only_if}": {self.shown}'
