"""Unit tests for the kinds of error (architecture section 7)."""

from datetime import UTC, datetime

import pytest

from reelfactory.domain.errors import (
    BriefWrongError,
    NothingUsableError,
    ReelfactoryError,
    TemporaryError,
    ToolNotReadyError,
    UnknownError,
)


def test_every_kind_is_a_domain_error() -> None:
    kinds = [
        TemporaryError("busy"),
        ToolNotReadyError("down", "start it"),
        BriefWrongError(["a"]),
        NothingUsableError("none"),
        UnknownError("?"),
    ]
    assert all(isinstance(kind, ReelfactoryError) for kind in kinds)


def test_temporary_error_may_name_a_retry_time() -> None:
    when = datetime(2026, 12, 8, 12, 0, tzinfo=UTC)
    assert TemporaryError("limit", retry_at=when).retry_at == when
    assert TemporaryError("busy").retry_at is None


def test_temporary_error_rejects_naive_time() -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        TemporaryError("limit", retry_at=datetime(2026, 12, 8, 12, 0))


def test_tool_not_ready_carries_fix_hint() -> None:
    assert ToolNotReadyError("Ollama down", "run: ollama serve").fix_hint == "run: ollama serve"


def test_brief_wrong_carries_every_problem() -> None:
    error = BriefWrongError(["no title", "scene 2 has no line"])
    assert error.problems == ("no title", "scene 2 has no line")
    assert "scene 2 has no line" in str(error)


def test_brief_wrong_needs_a_problem() -> None:
    with pytest.raises(ValueError, match="at least one"):
        BriefWrongError([])
