"""The two kinds of yes/no question a vision model is asked about a picture."""

from enum import StrEnum


class QuestionKind(StrEnum):
    """Checks look at the picture alone; facts judge it against what it should show (B17, B21).

    They are asked in separate calls, because the vision model thinks harder about facts.
    """

    CHECK = "check"
    FACT = "fact"
