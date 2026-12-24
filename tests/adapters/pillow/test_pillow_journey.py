"""Tests for the drawn journey: the traveller, its trail and the names of its stops (README 131)."""

from pathlib import Path

from PIL import Image
from test_pillow_frames import (
    FADE,
    FIRST_GREY,
    HEIGHT,
    SECOND_GREY,
    WIDTH,
    draw,
    frame_at,
    pixel_at,
    scene,
    timeline_of,
)

from reelfactory.adapters.pillow.text import name_sprite
from reelfactory.domain.brief import Transition
from reelfactory.domain.route import Place
from reelfactory.domain.timeline import Journey, JourneyLook, JourneyStop, Label, TimelineEntry

BLUE, RED = (0, 0, 255), (255, 0, 0)
GREY = (FIRST_GREY, FIRST_GREY, FIRST_GREY)
START, END = Place(60, 400), Place(200, 400)
LOOK = JourneyLook(
    traveller_width=40, trail_colour="#FF0000", dot_size=10, dot_spacing=20, bend=0.0
)


def journey_scene(folder: Path) -> TimelineEntry:
    """A blue square, half as high as wide and see-through at its left, from START to END."""
    traveller = Image.new("RGBA", (80, 40), (0, 0, 255, 255))
    traveller.paste((0, 0, 0, 0), (0, 0, 20, 40))
    traveller.save(folder / "cup.png")
    stops = (JourneyStop(place=START, arrives=0.0), JourneyStop(place=END, arrives=0.5))
    journey = Journey(traveller_path=folder / "cup.png", look=LOOK, stops=stops)
    name = Label(text="Hill", start=0.5, fade_out_seconds=FADE, under=END)
    return scene(folder, 1, 0.0, FIRST_GREY).model_copy(
        update={"journey": journey, "labels": (name,)}
    )


def test_the_traveller_stands_on_the_first_stop_then_on_the_last(tmp_path: Path) -> None:
    frames = draw(timeline_of(journey_scene(tmp_path)), tmp_path)

    first, last = frame_at(frames, 0), frame_at(frames, 0.6)

    above_start, above_end = (65, 392), (205, 392)
    assert (pixel_at(first, above_start), pixel_at(first, above_end)) == (BLUE, GREY)
    assert (pixel_at(last, above_start), pixel_at(last, above_end)) == (GREY, BLUE)


def test_the_travellers_see_through_part_shows_the_picture(tmp_path: Path) -> None:
    frames = draw(timeline_of(journey_scene(tmp_path)), tmp_path)

    assert pixel_at(frame_at(frames, 0), (43, 385)) == GREY


def test_the_trail_grows_behind_the_traveller(tmp_path: Path) -> None:
    frames = draw(timeline_of(journey_scene(tmp_path)), tmp_path)
    third_dot, dot_near_the_end = (100, 402), (160, 402)

    halfway, last = frame_at(frames, 0.25), frame_at(frames, 0.6)

    assert (pixel_at(halfway, third_dot), pixel_at(halfway, dot_near_the_end)) == (RED, GREY)
    assert (pixel_at(last, third_dot), pixel_at(last, dot_near_the_end)) == (RED, RED)


def test_a_stops_name_shows_below_its_place_from_its_cue(tmp_path: Path) -> None:
    timeline = timeline_of(journey_scene(tmp_path))
    frames = draw(timeline, tmp_path)
    sprite = name_sprite("Hill", END, timeline.text_style, WIDTH)
    in_the_pill = (sprite.left + sprite.image.width // 2, sprite.top + 3)

    assert sprite.top > END.y
    assert abs(sprite.left + sprite.image.width / 2 - END.x) <= 1
    assert pixel_at(frame_at(frames, 0.45), in_the_pill) == GREY
    assert pixel_at(frame_at(frames, 0.55), in_the_pill) == (0x20, 0x20, 0x20)


def test_a_name_near_the_side_of_the_frame_is_moved_in(tmp_path: Path) -> None:
    style = timeline_of(journey_scene(tmp_path)).text_style

    left = name_sprite("A long hill name", Place(2, 100), style, WIDTH)
    right = name_sprite("A long hill name", Place(WIDTH - 2, 100), style, WIDTH)

    assert left.left == style.label_gap
    assert right.left + right.image.width == WIDTH - style.label_gap


def test_the_traveller_is_still_there_while_the_next_scene_dissolves_in(tmp_path: Path) -> None:
    after = scene(tmp_path, 2, 1.0, SECOND_GREY).model_copy(
        update={"comes_in": Transition.DISSOLVE, "dissolve_seconds": 0.5}
    )
    frames = draw(timeline_of(journey_scene(tmp_path), after), tmp_path)

    assert HEIGHT > 392
    assert pixel_at(frame_at(frames, 1.0), (205, 392)) == BLUE
