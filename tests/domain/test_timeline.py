"""Unit tests for the timeline models: order, and a dissolve having a length."""

from pathlib import Path

import pytest
from pydantic import ValidationError
from timeline_parts import STILL, entry_of, timeline_of

from reelfactory.domain.brief import Transition
from reelfactory.domain.media import WordTiming
from reelfactory.domain.timeline import CameraMove, Label, Sound, TimelineEntry, looped

FOLDER = Path("/videos/demo")


def test_entries_in_order() -> None:
    timeline = timeline_of(entry_of(1, 0, 2, FOLDER), entry_of(2, 2, 3, FOLDER))
    assert timeline.entries[1].end == 5


def test_overlap_is_rejected() -> None:
    with pytest.raises(ValidationError, match="overlap"):
        timeline_of(entry_of(1, 0, 2, FOLDER), entry_of(2, 1, 2, FOLDER))


def test_needs_an_entry() -> None:
    with pytest.raises(ValidationError):
        timeline_of()


@pytest.mark.parametrize("length", [0, -1])
def test_entry_length_must_be_above_zero(length: float) -> None:
    with pytest.raises(ValidationError):
        entry_of(1, 0, length, FOLDER)


def test_entry_scene_number_must_be_at_least_one() -> None:
    with pytest.raises(ValidationError):
        entry_of(0, 0, 1, FOLDER)


@pytest.mark.parametrize("missing", ["picture_path", "voice_path"])
def test_an_entry_needs_both_its_picture_and_its_voice(missing: str) -> None:
    fields: dict[str, object] = {
        "scene_number": 1,
        "start": 0,
        "length": 1,
        "camera": STILL,
        "picture_path": FOLDER / "a.png",
        "voice_path": FOLDER / "a.wav",
    }
    del fields[missing]

    with pytest.raises(ValidationError, match=missing):
        TimelineEntry.model_validate(fields)


def test_the_move_values_are_checked_strictly() -> None:
    with pytest.raises(ValidationError):
        CameraMove.model_validate({"zoom_from": 1, "zoom_to": True, "seconds": 3})


def test_an_entry_keeps_its_word_timings_labels_and_sounds() -> None:
    entry = TimelineEntry(
        scene_number=1,
        start=0,
        length=2,
        picture_path=FOLDER / "a.png",
        voice_path=FOLDER / "a.wav",
        camera=STILL,
        word_timings=(WordTiming(word="hi", start=0, end=0.5),),
        labels=(Label(text="Hi", start=0.1, fade_out_seconds=0.28),),
        sounds=(Sound(file_path=FOLDER / "birds.wav", start=0, level=0.3),),
    )
    assert entry.labels[0].start == 0.1
    assert entry.sounds[0].level == 0.3


@pytest.mark.parametrize(
    ("comes_in", "dissolve_seconds"),
    [(Transition.DISSOLVE, 0), (Transition.CUT, 0.5)],
    ids=["a dissolve without a length", "a cut with a length"],
)
def test_a_dissolve_needs_a_length_and_a_cut_has_none(
    comes_in: Transition, dissolve_seconds: float
) -> None:
    with pytest.raises(ValidationError, match="dissolve"):
        TimelineEntry(
            scene_number=1,
            start=0,
            length=2,
            picture_path=FOLDER / "a.png",
            voice_path=FOLDER / "a.wav",
            camera=STILL,
            comes_in=comes_in,
            dissolve_seconds=dissolve_seconds,
        )


def test_b42_a_clip_plays_forward_again_and_again_never_backward() -> None:
    assert [looped(frame, 4) for frame in range(10)] == [0, 1, 2, 3, 0, 1, 2, 3, 0, 1]


def test_b42_a_clip_of_one_frame_shows_that_frame() -> None:
    assert [looped(frame, 1) for frame in range(3)] == [0, 0, 0]
