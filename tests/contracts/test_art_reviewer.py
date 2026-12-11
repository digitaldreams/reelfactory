"""Contract tests for the art reviewer port: the fake and, with --real, Claude Code."""

from pathlib import Path

import pytest
from PIL import Image

from reelfactory.adapters.claude import ClaudeArtReviewer
from reelfactory.adapters.fakes import FakeArtReviewer
from reelfactory.ports.art_reviewer import ArtReviewer

ONE_WORD_PROMPT = "Which of the two pictures is redder? Answer with one word: new or reference."


@pytest.fixture(
    params=[FakeArtReviewer, pytest.param(ClaudeArtReviewer, marks=pytest.mark.real)],
    ids=["fake", "claude"],
)
def reviewer(request: pytest.FixtureRequest) -> ArtReviewer:
    adapter: ArtReviewer = request.param()
    if isinstance(adapter, FakeArtReviewer):
        adapter.answer_with("new")
    return adapter


def test_a_review_answers_with_text(reviewer: ArtReviewer, tmp_path: Path) -> None:
    """The port promise (README 99): two sheets and a prompt in, the raw answer text out."""
    sheet = tmp_path / "sheet.png"
    reference = tmp_path / "reference.png"
    Image.new("RGB", (64, 64), "red").save(sheet)
    Image.new("RGB", (64, 64), "blue").save(reference)

    answer = reviewer.review(sheet, reference, ONE_WORD_PROMPT)

    assert isinstance(answer, str)
    assert answer.strip()
