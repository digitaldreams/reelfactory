"""The value behind the top of the detail page (B138): plain, frozen data."""

import pytest
from pydantic import ValidationError

from reelfactory.domain.reel_detail import NextStep, StepKind, StepName, StepState, VoiceLabel


def test_b138_the_line_of_steps_and_the_words_of_a_state() -> None:
    assert [step.value for step in StepName] == [
        "script",
        "pictures",
        "voice",
        "video",
        "review",
        "post",
        "sent",
    ]
    assert StepKind.NOT_RUN.value == "not run yet"
    assert VoiceLabel.DRAFT.value == "DRAFT VOICE (never post)"


def test_b138_a_step_state_cannot_change_or_count_below_zero() -> None:
    state = StepState(step=StepName.VOICE, kind=StepKind.DONE)

    with pytest.raises(ValidationError):
        state.count = 1
    with pytest.raises(ValidationError):
        StepState(step=StepName.VOICE, kind=StepKind.DONE, count=-1)


def test_b138_a_next_step_may_have_no_command() -> None:
    assert NextStep(sentence="Write post.toml.").command is None
