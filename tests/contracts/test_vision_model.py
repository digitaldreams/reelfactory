"""Contract tests for the vision model port."""

from pathlib import Path

import pytest

from reelfactory.adapters.fakes import FakeVisionModel
from reelfactory.ports.vision_model import VisionModel


@pytest.fixture(params=[FakeVisionModel], ids=["fake"])
def vision(request: pytest.FixtureRequest) -> VisionModel:
    return request.param()


@pytest.mark.parametrize("questions", [[], ["Is there a boat?"], ["Is it sunny?", "Any text?"]])
def test_answer_yes_no_gives_one_answer_per_question(
    vision: VisionModel, tmp_path: Path, questions: list[str]
) -> None:
    picture = tmp_path / "a.png"
    picture.write_bytes(b"picture")
    answers = vision.answer_yes_no(picture, questions, "check strictly")
    assert len(answers) == len(questions)
    assert all(isinstance(answer, bool) for answer in answers)


def test_rank_gives_every_position_once(vision: VisionModel, tmp_path: Path) -> None:
    """Port promise used by B12 (T3.3)."""
    pictures = [tmp_path / f"{number}.png" for number in range(3)]
    for picture in pictures:
        picture.write_bytes(b"picture")
    assert sorted(vision.rank(pictures, "pick the clearest")) == [0, 1, 2]
