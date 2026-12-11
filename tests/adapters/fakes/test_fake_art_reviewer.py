"""The fake art reviewer: scripted answers, a broken one, nothing, a temporary error."""

from pathlib import Path

import pytest

from reelfactory.adapters.fakes import FakeArtReviewer
from reelfactory.adapters.fakes.art_reviewer import BROKEN_ANSWER
from reelfactory.domain.errors import TemporaryError

SHEET = Path("sheet.jpg")
REFERENCE = Path("reference.jpg")


def test_it_gives_the_scripted_answers_in_order_then_nothing() -> None:
    reviewer = FakeArtReviewer()
    reviewer.answer_with("first", BROKEN_ANSWER, None, "last")

    answers = [reviewer.review(SHEET, REFERENCE, "p") for _ in range(5)]

    assert answers == ["first", BROKEN_ANSWER, None, "last", None]


def test_without_a_script_it_gives_nothing() -> None:
    assert FakeArtReviewer().review(SHEET, REFERENCE, "p") is None


def test_it_records_the_paths_and_the_prompt() -> None:
    reviewer = FakeArtReviewer()

    reviewer.review(SHEET, REFERENCE, "judge it")

    assert [(call.method, call.arguments) for call in reviewer.calls] == [
        ("review", (SHEET, REFERENCE, "judge it"))
    ]


def test_it_raises_a_queued_temporary_error_once() -> None:
    reviewer = FakeArtReviewer()
    reviewer.fail_next(TemporaryError("limit"))
    reviewer.answer_with("fine")

    with pytest.raises(TemporaryError):
        reviewer.review(SHEET, REFERENCE, "p")
    assert reviewer.review(SHEET, REFERENCE, "p") == "fine"
