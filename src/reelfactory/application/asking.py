"""Asks the vision model about one picture and says which answers are good (README 115).

The vision model only says yes or no. Which of the two is good, and whether a question needs
asking at all, is written in the profile's question files and worked out here, so no adapter
has to know it.
"""

from collections.abc import Sequence
from pathlib import Path

from reelfactory.domain.picture_questions import PictureQuestion, QuestionKind
from reelfactory.ports.vision_model import VisionModel


def ask_about_picture(
    vision_model: VisionModel,
    picture: Path,
    questions: Sequence[PictureQuestion],
    judging_prompt: str,
    description: str,
    kind: QuestionKind,
) -> tuple[bool | None, ...]:
    """One result for each question, in order: True is good, False is not, None is no answer.

    The questions that come first, the `only_if` ones too, go in one call. The questions that
    depend on one are asked in a second call, and only when its answer was yes.
    """

    def ask(texts: Sequence[str]) -> dict[str, bool | None]:
        """The plain yes or no for each text; no call when there is nothing to ask."""
        if not texts:
            return {}
        answers = vision_model.answer_yes_no(picture, texts, judging_prompt, description, kind)
        if answers is None:
            return dict.fromkeys(texts)  # a checker that gave no readable answer (78)
        return dict(zip(texts, answers, strict=True))

    # dict.fromkeys keeps the order and drops a text that comes twice.
    first = ask(tuple(dict.fromkeys(question.only_if or question.text for question in questions)))
    needed = [q.text for q in questions if q.only_if is not None and first[q.only_if] is True]
    second = ask(tuple(dict.fromkeys(needed)))

    def result(question: PictureQuestion) -> bool | None:
        if question.only_if is None:
            answer = first[question.text]
        elif first[question.only_if] is False:
            return True
        else:
            answer = second.get(question.text)  # None when the first question had no answer
        return None if answer is None else answer is question.good_answer

    return tuple(result(question) for question in questions)
