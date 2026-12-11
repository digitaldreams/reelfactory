"""Tests for reading the art review's answer (B71, B73)."""

import json

import pytest

from reelfactory.domain.art_review import read_art_review

PARTS = ("craft", "text")


def answer(scores: dict[str, object], overall: object = 7) -> str:
    return json.dumps({"scores": scores, "overall": overall})


def test_b73_words_around_the_json_object_do_not_matter() -> None:
    text = "Here is my review:\n" + answer({"craft": 8, "text": 7}) + "\nHope that helps."

    review = read_art_review(text, PARTS)

    assert review is not None
    assert review.scores == {"craft": 8, "text": 7}


@pytest.mark.parametrize(
    "text",
    [
        "no numbers here",
        "{broken json",
        answer({"craft": 8}),  # a named part has no score
        answer({"craft": 8, "text": 12}),  # a score outside 1 to 10
        answer({"craft": 8, "text": "high"}),
        answer({"craft": 8, "text": 7}, overall="good"),
    ],
)
def test_b73_an_answer_that_cannot_be_read_gives_none(text: str) -> None:
    assert read_art_review(text, PARTS) is None
