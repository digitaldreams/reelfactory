"""README 115: which answer is good, and whether a question is asked at all."""

from pathlib import Path

from reelfactory.adapters.fakes import FakeVisionModel
from reelfactory.application.asking import ask_about_picture
from reelfactory.domain.picture_questions import PictureQuestion, QuestionKind

PICTURE = Path("cup.png")
CUP = PictureQuestion(text="Is there a cup?")
WORDS = PictureQuestion(text="Any words?", good_answer=False)
HAND = PictureQuestion(text="Does it look natural?", only_if="Is a hand visible?")


def ask(checker: FakeVisionModel, *questions: PictureQuestion) -> tuple[bool | None, ...]:
    return ask_about_picture(checker, PICTURE, questions, "Judge.", "a cup", QuestionKind.CHECK)


def asked(checker: FakeVisionModel) -> list[object]:
    return [call.arguments[1] for call in checker.calls]


def test_a_yes_is_good_unless_the_question_says_no_is() -> None:
    checker = FakeVisionModel()
    assert ask(checker, CUP, WORDS) == (True, False)
    checker.say_no_to(PICTURE, WORDS.text)
    checker.say_no_to(PICTURE, CUP.text)
    assert ask(checker, CUP, WORDS) == (False, True)


def test_a_waiting_question_is_not_asked_after_a_no_and_counts_as_good() -> None:
    checker = FakeVisionModel()
    checker.say_no_to(PICTURE, "Is a hand visible?")
    assert ask(checker, CUP, HAND) == (True, True)
    assert asked(checker) == [("Is there a cup?", "Is a hand visible?")]


def test_a_waiting_question_is_asked_in_a_second_call_after_a_yes() -> None:
    checker = FakeVisionModel()
    checker.say_no_to(PICTURE, HAND.text)
    assert ask(checker, HAND, CUP) == (False, True)
    assert asked(checker) == [("Is a hand visible?", "Is there a cup?"), (HAND.text,)]


def test_no_readable_answer_is_none_for_every_question() -> None:
    checker = FakeVisionModel()
    checker.no_answer_for(PICTURE)
    assert ask(checker, CUP, WORDS, HAND) == (None, None, None)
    assert len(checker.calls) == 1


def test_no_questions_means_no_call() -> None:
    checker = FakeVisionModel()
    assert ask(checker) == ()
    assert checker.calls == []
