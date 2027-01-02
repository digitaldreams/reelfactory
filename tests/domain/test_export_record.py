"""The record of a video at a place: sent by us, or found on the channel (B122, B145)."""

import json
from datetime import UTC, datetime
from typing import Any

import pytest
from pydantic import TypeAdapter, ValidationError

from reelfactory.domain.export import ExportRecord
from reelfactory.domain.post import Destination

SENT: dict[str, Any] = {
    "destination": "youtube",
    "build": "output/demo-1.mp4",
    "sent_at": "2026-12-27T10:00:00+00:00",
    "scheduled_for": None,
    "video_id": "x",
    "link": "https://example.com/x",
}
FOUND: dict[str, Any] = {
    "destination": "youtube",
    "found_at": "2027-01-02T10:00:00+00:00",
    "video_id": "y",
    "link": "https://example.com/y",
}


def test_b145_an_old_record_reads_as_a_sent_record() -> None:
    record = ExportRecord.model_validate(SENT)

    assert not record.was_found
    assert record.build == "output/demo-1.mp4"
    assert record.found_at is None


def test_b145_a_found_record_has_no_build_and_no_sent_at() -> None:
    record = ExportRecord.model_validate(FOUND)

    assert record.was_found
    assert record.build is None
    assert record.sent_at is None
    assert record.found_at == datetime(2027, 1, 2, 10, tzinfo=UTC)


def test_b145_a_found_record_is_written_and_read_back_the_same() -> None:
    records = TypeAdapter(list[ExportRecord])
    record = ExportRecord.model_validate(FOUND)

    text = records.dump_json([record]).decode()

    assert records.validate_json(text) == [record]
    assert "build" in json.loads(text)[0]  # written as null, so the line stays one shape


@pytest.mark.parametrize(
    "mixed",
    [
        {**SENT, "found_at": "2027-01-02T10:00:00+00:00"},
        {**FOUND, "build": "output/demo-1.mp4"},
        {**FOUND, "sent_at": "2026-12-27T10:00:00+00:00"},
        {**FOUND, "scheduled_for": "2027-01-05T10:00:00+00:00"},
    ],
)
def test_b145_a_record_that_is_both_kinds_is_refused(mixed: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        ExportRecord.model_validate(mixed)


@pytest.mark.parametrize("neither", [{"destination": "youtube", "video_id": "x", "link": "l"}])
def test_b145_a_record_that_is_neither_kind_is_refused(neither: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        ExportRecord.model_validate(neither)


def test_b145_a_sent_record_needs_both_build_and_sent_at() -> None:
    half = {key: value for key, value in SENT.items() if key != "sent_at"}

    with pytest.raises(ValidationError):
        ExportRecord.model_validate(half)
    assert ExportRecord.model_validate(SENT).destination is Destination.YOUTUBE
