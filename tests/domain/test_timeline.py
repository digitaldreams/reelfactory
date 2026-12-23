"""Unit tests for the timeline models: order, and a dissolve having a length."""

from itertools import pairwise
from pathlib import Path

import pytest
from pydantic import ValidationError
from timeline_parts import STILL, entry_of, timeline_of

from reelfactory.domain.brief import Transition
from reelfactory.domain.media import WordTiming
from reelfactory.domain.timeline import CameraMove, Label, Sound, TimelineEntry, eased, looped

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


PAN_RIGHT = CameraMove(zoom_from=1.2, zoom_to=1.2, seconds=4, across_from=0.1, across_to=0.9)


def test_a_move_without_places_looks_at_the_middle_all_along() -> None:
    push = CameraMove(zoom_from=1.1, zoom_to=1.2, seconds=3)

    for seconds in (0, 1, 3, 9):
        view = push.view_at(seconds)
        assert (view.across, view.down) == (0.5, 0.5)


@pytest.mark.parametrize(
    ("fields", "start", "end"),
    [
        ({"across_from": 0.1, "across_to": 0.9}, (0.1, 0.5), (0.9, 0.5)),
        ({"across_from": 0.9, "across_to": 0.1}, (0.9, 0.5), (0.1, 0.5)),
        ({"down_from": 0.85, "down_to": 0.15}, (0.5, 0.85), (0.5, 0.15)),
        ({"down_from": 0.15, "down_to": 0.85}, (0.5, 0.15), (0.5, 0.85)),
    ],
)
def test_a_slide_goes_from_its_first_place_to_its_last_and_then_holds(
    fields: dict[str, float], start: tuple[float, float], end: tuple[float, float]
) -> None:
    move = CameraMove.model_validate({"zoom_from": 1.2, "zoom_to": 1.2, "seconds": 4, **fields})

    first, last, later = move.view_at(0), move.view_at(4), move.view_at(9)

    assert (first.across, first.down) == pytest.approx(start)
    assert (last.across, last.down) == pytest.approx(end)
    assert later == last


def test_the_first_and_last_steps_of_a_move_are_smaller_than_its_middle_ones() -> None:
    places = [PAN_RIGHT.view_at(second / 5).across for second in range(21)]  # 5 steps a second
    steps = [later - earlier for earlier, later in pairwise(places)]

    assert steps[0] < steps[len(steps) // 2]
    assert steps[-1] < steps[len(steps) // 2]
    assert steps[0] == pytest.approx(steps[-1])  # soft at both ends alike


def test_the_zoom_follows_the_same_soft_progress_as_the_place() -> None:
    crane = CameraMove(zoom_from=1.25, zoom_to=1.05, seconds=5, down_from=0.9, down_to=0.3)
    view = crane.view_at(1)

    done = eased(1 / 5)
    assert view.zoom == pytest.approx(1.25 + (1.05 - 1.25) * done)
    assert view.down == pytest.approx(0.9 + (0.3 - 0.9) * done)


def test_the_soft_curve_runs_from_0_to_1_and_is_half_way_in_the_middle() -> None:
    assert (eased(0), eased(0.5), eased(1)) == (0, 0.5, 1)


def test_a_move_is_still_only_when_neither_zoom_nor_place_changes() -> None:
    assert STILL.is_still
    assert not CameraMove(zoom_from=1, zoom_to=1.2, seconds=1).is_still
    assert not PAN_RIGHT.is_still
    assert not CameraMove(zoom_from=1.2, zoom_to=1.2, seconds=1, down_to=0.2).is_still


@pytest.mark.parametrize("field", ["across_from", "across_to", "down_from", "down_to"])
@pytest.mark.parametrize("value", [-0.1, 1.1, "0.5"])
def test_a_place_must_be_a_number_from_0_to_1(field: str, value: object) -> None:
    with pytest.raises(ValidationError):
        CameraMove.model_validate({"zoom_from": 1, "zoom_to": 1, "seconds": 1, field: value})
