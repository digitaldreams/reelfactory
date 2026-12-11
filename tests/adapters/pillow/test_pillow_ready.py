"""Tests for the Pillow renderer's readiness (B95)."""

import pytest
from PIL import features

from reelfactory.adapters.pillow import PillowRenderer
from reelfactory.domain.errors import ToolNotReadyError


def raqm_is(monkeypatch: pytest.MonkeyPatch, present: bool) -> None:
    monkeypatch.setattr(features, "check_feature", lambda feature: present)


def test_b95_the_renderer_is_not_ready_without_raqm_and_names_the_fix(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    raqm_is(monkeypatch, present=False)

    with pytest.raises(ToolNotReadyError) as stopped:
        PillowRenderer().check_ready()

    assert "brew install fribidi" in stopped.value.fix_hint
    assert "/usr/local/lib/libfribidi.dylib" in stopped.value.fix_hint


def test_b95_the_renderer_is_ready_with_raqm_and_releasing_does_nothing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    raqm_is(monkeypatch, present=True)
    renderer = PillowRenderer()

    renderer.check_ready()
    renderer.release()
    renderer.release()
