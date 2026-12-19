"""Contract tests for the vision model port: the fake and, with --real, Strata and Molmo."""

from pathlib import Path

import pytest

from reelfactory.adapters.fakes import FakeVisionModel
from reelfactory.adapters.ollama import MolmoVisionModel
from reelfactory.adapters.strata import StrataVisionModel
from reelfactory.domain.picture_questions import QuestionKind
from reelfactory.ports.vision_model import VisionModel

# Real pictures: the fake ignores their content, the real ones look at them.
DEMO_PICTURE = Path(__file__).parents[2] / "videos" / "demo" / "input" / "cherries.png"
SOME_PICTURES = ["cherries.png", "green-and-roasted.png"]


@pytest.fixture(
    params=[
        FakeVisionModel,
        pytest.param(StrataVisionModel, marks=pytest.mark.real),
        pytest.param(MolmoVisionModel, marks=pytest.mark.real),
    ],
    ids=["fake", "strata", "molmo"],
)
def vision(request: pytest.FixtureRequest) -> VisionModel:
    return request.param()


@pytest.mark.parametrize("questions", [[], ["Is there a boat?"], ["Is it sunny?", "Any text?"]])
@pytest.mark.parametrize("kind", list(QuestionKind))
def test_answer_yes_no_gives_one_answer_per_question(
    vision: VisionModel, questions: list[str], kind: QuestionKind
) -> None:
    answers = vision.answer_yes_no(DEMO_PICTURE, questions, "check strictly", "cherries", kind)
    assert answers is not None  # a working checker on a normal picture always answers (decision 78)
    assert len(answers) == len(questions)
    assert all(isinstance(answer, bool) for answer in answers)


def test_rank_gives_every_position_once(vision: VisionModel) -> None:
    """Port promise used by B12 (T3.3)."""
    pictures = [DEMO_PICTURE.parent / name for name in SOME_PICTURES]
    assert sorted(vision.rank(pictures, "pick the clearest")) == [0, 1]
