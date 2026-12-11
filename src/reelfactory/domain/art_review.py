"""The art review's answer, read into scores and fixes, and the verdict on it (B71, B73).

The reviewer answers in text; this is the one place that turns that text into a review. An
answer that cannot be read gives None, so the station can ask once more. The parts and the bar
come from the profile, so no part name or number is fixed here.
"""

from collections.abc import Collection
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from reelfactory.domain.profile import ReviewSettings

Score = Annotated[float, Field(ge=1, le=10)]


class ReviewFix(BaseModel):
    """One thing to fix: where it is (a time and a scene), what is wrong, the lesson and the fix."""

    model_config = ConfigDict(frozen=True, extra="ignore")

    time: str
    scene: int | None = None
    problem: str
    lesson: str = ""
    fix: str

    def where(self) -> str:
        """The time, with the scene when the reviewer named one."""
        if self.scene is None:
            return self.time
        return f"{self.time} #{self.scene}"


class ArtReview(BaseModel):
    """The scores of each part, the overall score and the fixes, as the reviewer gave them."""

    model_config = ConfigDict(frozen=True, extra="ignore")

    scores: dict[str, Score]
    overall: Score
    best: str = ""
    fixes: tuple[ReviewFix, ...] = ()
    new_lesson: str = ""

    def lowest_part(self, bar: ReviewSettings) -> tuple[str, float]:
        """The lowest score among the parts the profile names; other parts are not counted."""
        named = {name: score for name, score in self.scores.items() if name in bar.parts}
        return min(named.items(), key=lambda part: part[1])

    def is_ready(self, bar: ReviewSettings) -> bool:
        """Ready means the overall score and every part reach the profile's bar (B71)."""
        return self.overall >= bar.ready_overall and self.lowest_part(bar)[1] >= bar.ready_min_part


def read_art_review(answer: str, part_names: Collection[str]) -> ArtReview | None:
    """Read the one JSON object in the answer; None when it is missing, broken or lacks a part.

    The reviewer may write words around the object, so the text from the first `{` to the last
    `}` is read. Every named part must have a score.
    """
    start, end = answer.find("{"), answer.rfind("}")
    if start < 0 or end < start:
        return None
    try:
        review = ArtReview.model_validate_json(answer[start : end + 1])
    except ValidationError:
        return None
    if not set(part_names) <= set(review.scores):
        return None
    return review
