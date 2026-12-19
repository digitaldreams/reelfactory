"""The yes/no questions a generated picture is asked (B15).

Checks are the brief's `Must show` questions, then the profile's standard check questions.
Facts are the profile's fact questions. A station asks them in two separate calls.
"""

from dataclasses import dataclass

from reelfactory.domain.brief import Scene
from reelfactory.domain.picture_questions import PictureQuestion
from reelfactory.domain.profile import Profile


@dataclass(frozen=True)
class PictureQuestions:
    """The check questions and the fact questions for one picture."""

    checks: tuple[PictureQuestion, ...]
    facts: tuple[PictureQuestion, ...]


def questions_for_scene(scene: Scene, profile: Profile) -> PictureQuestions:
    """The questions for one scene's picture; each list may be empty."""
    must_show = (PictureQuestion(text=question) for question in scene.must_show)
    return PictureQuestions(
        checks=(*must_show, *profile.check_questions),
        facts=profile.fact_questions,
    )
