"""The timeline: everything the renderer needs, worked out so the renderer decides nothing.

Every time is in seconds. A scene's labels and sounds start from the start of their scene.
All numbers come from the profile and the brief (README decision 50). There is no music
anywhere: a video has a voice and short sound effects only (B55).
"""

from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from reelfactory.domain.brief import Transition
from reelfactory.domain.colour import Colour
from reelfactory.domain.effects import Effects
from reelfactory.domain.media import WordTiming
from reelfactory.domain.route import Place, Route


class _TimelinePart(BaseModel):
    """Base of every timeline model: frozen, and no unknown field."""

    model_config = ConfigDict(frozen=True, extra="forbid")


@dataclass(frozen=True)
class CameraView:
    """Where the camera looks at one moment: how far in, and which part of the spare picture.

    `across` and `down` run from 0 (the left or top edge of the picture) to 1 (the right or
    bottom edge); 0.5 is the middle.
    """

    zoom: float
    across: float
    down: float


def eased(progress: float) -> float:
    """Smoothstep: the share of a move done at `progress` (0 to 1), slow at both ends.

    The camera, and a traveller, starts and stops softly instead of at full speed.
    """
    return progress * progress * (3 - 2 * progress)


class CameraMove(_TimelinePart):
    """A slow zoom and slide from one view to another over some seconds; after that it holds.

    A zoom of 1 is the picture just filling the frame; a smaller one would show empty edges.
    `across` and `down` say where the camera looks, as a share of the spare picture (the part
    of the picture the zoom leaves outside the frame): 0 is the left or top edge, 1 the right
    or bottom edge, 0.5 the middle. So no place can show an empty edge. Left out, both stay in
    the middle.
    """

    zoom_from: float = Field(ge=1, strict=True)
    zoom_to: float = Field(ge=1, strict=True)
    seconds: float = Field(gt=0, strict=True)
    across_from: float = Field(default=0.5, ge=0, le=1, strict=True)
    across_to: float = Field(default=0.5, ge=0, le=1, strict=True)
    down_from: float = Field(default=0.5, ge=0, le=1, strict=True)
    down_to: float = Field(default=0.5, ge=0, le=1, strict=True)

    @property
    def is_still(self) -> bool:
        """True when neither the zoom nor the place changes: the picture holds from the start."""
        return (
            self.zoom_from == self.zoom_to
            and self.across_from == self.across_to
            and self.down_from == self.down_to
        )

    def view_at(self, seconds_into_scene: float) -> CameraView:
        """Where the camera looks at a moment: it moves softly over `seconds`, then holds."""
        progress = eased(min(max(seconds_into_scene / self.seconds, 0), 1))
        return CameraView(
            zoom=self.zoom_from + (self.zoom_to - self.zoom_from) * progress,
            across=self.across_from + (self.across_to - self.across_from) * progress,
            down=self.down_from + (self.down_to - self.down_from) * progress,
        )


def looped(frame: int, count: int) -> int:
    """Which of `count` clip frames to show at video frame `frame`: forward, again and again.

    A clip's last frame leads into its first (the motion generator port promises it), so it
    loops with no jump (B42). It never plays backward: steam does not go back into a cup.
    """
    return frame % count


class Label(_TimelinePart):
    """A text on the screen: the second it appears, and how long it fades out at the end.

    A label shows until the end of its scene, and fades out over its last `fade_out_seconds`.
    `under` is the point it sits below: the name of a stop has one. Left out, the label takes its
    turn in the stack at the profile's label height.
    """

    text: str = Field(min_length=1)
    start: float = Field(ge=0)
    fade_out_seconds: float = Field(ge=0)
    under: Place | None = None


class JourneyLook(_TimelinePart):
    """How a journey looks (README 131). Sizes are in pixels of the finished frame.

    Written once here: the profile's `[journey]` table is this, and the timeline carries it so the
    renderer decides nothing.

    - `traveller_width`: how wide the travelling picture is drawn; its height follows its shape
    - `trail_colour`, `dot_size`, `dot_spacing`: the dotted trail it leaves, a dot's width and the
      distance from the middle of one dot to the next
    - `bend`: how far the way between two stops bows out, as a share of its length; 0 is straight
    """

    traveller_width: int = Field(gt=0, strict=True)
    trail_colour: Colour
    dot_size: int = Field(gt=0, strict=True)
    dot_spacing: int = Field(gt=0, strict=True)
    bend: float = Field(ge=0, le=1, strict=True)


class JourneyStop(_TimelinePart):
    """A place the traveller reaches, and the second of the scene it is there."""

    place: Place
    arrives: float = Field(ge=0)


class Journey(_TimelinePart):
    """A small picture that travels over the scene's picture, from stop to stop (README 131).

    It stands on the first stop until that stop's second, then leaves each stop at its second and
    is at the next one at that one's. It stays on the last stop until the scene ends.
    """

    traveller_path: Path
    look: JourneyLook
    stops: tuple[JourneyStop, ...] = Field(min_length=2)

    @model_validator(mode="after")
    def _each_stop_is_later_than_the_one_before(self) -> Self:
        if any(later.arrives <= earlier.arrives for earlier, later in pairwise(self.stops)):
            raise ValueError("each stop of a journey is reached later than the one before")
        return self

    def route(self) -> Route:
        """The path through the stops. Work it out once, not for every frame."""
        return Route([stop.place for stop in self.stops], self.look.bend)

    def distance_at(self, seconds_into_scene: float, route: Route) -> float:
        """How far along the path the traveller is; it leaves and reaches each stop softly."""
        for index, (start, end) in enumerate(pairwise(self.stops)):
            if seconds_into_scene < end.arrives:
                share = (seconds_into_scene - start.arrives) / (end.arrives - start.arrives)
                from_here, to_there = route.stop_distances[index : index + 2]
                return from_here + (to_there - from_here) * eased(max(share, 0))
        return route.stop_distances[-1]


class Sound(_TimelinePart):
    """A sound effect file, with the second it starts and its level (0 to 1).

    It ends with its scene at the latest, and then fades out over its last `fade_out_seconds`.
    """

    file_path: Path
    start: float = Field(ge=0)
    level: float = Field(ge=0, le=1)
    fade_out_seconds: float = Field(default=0, ge=0)


class HeldPicture(_TimelinePart):
    """The next picture of a scene that changes in steps, and the second of the scene it cuts in.

    It is held until the next one, or until the scene ends (README 134).
    """

    picture_path: Path
    start: float = Field(ge=0)


class TimelineEntry(_TimelinePart):
    """One scene placed on the timeline, with the files the renderer needs and its word timings.

    Both locations are full paths: an entry is built for one render and never stored, while the
    job stores paths relative to the video folder. A cut has no dissolve length.

    A moving scene has a `clip_folder`: numbered frames. Its camera is the still move, and the
    renderer plays the frames forward, again and again (B42).

    A scene that changes in steps opens on `picture_path` and cuts to each of its `changes` in
    turn (README 134). Its camera is the still move too.

    A dissolve starts at this entry's start and blends from the previous entry's last frame over
    `dissolve_seconds`; entries never overlap, so the voice stays where `start` puts it.
    """

    scene_number: int = Field(ge=1)
    start: float = Field(ge=0)
    length: float = Field(gt=0)
    picture_path: Path
    voice_path: Path
    camera: CameraMove
    clip_folder: Path | None = None
    word_timings: tuple[WordTiming, ...] = ()
    journey: Journey | None = None
    effects: Effects | None = None
    changes: tuple[HeldPicture, ...] = ()
    comes_in: Transition = Transition.CUT
    dissolve_seconds: float = Field(default=0, ge=0)
    labels: tuple[Label, ...] = ()
    sounds: tuple[Sound, ...] = ()

    @property
    def end(self) -> float:
        return self.start + self.length

    @property
    def held_seconds(self) -> tuple[float, ...]:
        """How long each picture of the scene shows, the first one first. A change cued after the
        scene's end is never seen, so its picture shows for 0 seconds."""
        starts = [min(moment, self.length) for moment in (0, *(c.start for c in self.changes))]
        return tuple(end - start for start, end in pairwise((*starts, self.length)))

    def picture_at(self, seconds_into_scene: float) -> Path:
        """The picture the scene holds at a moment: the last change that has started."""
        shown = self.picture_path
        for change in self.changes:
            if change.start <= seconds_into_scene:
                shown = change.picture_path
        return shown

    @model_validator(mode="after")
    def _each_change_is_later_than_the_one_before(self) -> Self:
        if any(later.start <= earlier.start for earlier, later in pairwise(self.changes)):
            raise ValueError("each change of a scene comes later than the one before")
        return self

    @model_validator(mode="after")
    def _only_a_dissolve_has_a_length(self) -> Self:
        if (self.comes_in is Transition.DISSOLVE) != (self.dissolve_seconds > 0):
            raise ValueError("a dissolve has a length above zero, and a cut has none")
        return self


class Title(_TimelinePart):
    """The video's title, shown at the start for some seconds.

    It fades out over its last `fade_out_seconds`, the same way a label does.
    """

    text: str = Field(min_length=1)
    seconds: float = Field(gt=0)
    fade_out_seconds: float = Field(ge=0)


class TextLook(_TimelinePart):
    """How the title and the labels look and where they sit (README decisions 52 and 56).

    Written once here: the profile's `[text]` table is this plus the font's name, and the
    timeline's text style is this plus the font's full path. Sizes, heights, widths and gaps are
    in pixels of the finished frame. A height is where the centre of the text sits, from the top.

    - `widest_line`: a line of text wider than this wraps
    - `label_padding` is the space around a label's text inside its pill; `label_gap` is the
      space between labels one above the other
    """

    title_size: int = Field(gt=0, strict=True)
    title_colour: Colour
    title_height: int = Field(ge=0, strict=True)
    title_outline_colour: Colour
    title_outline_width: int = Field(ge=0, strict=True)
    label_size: int = Field(gt=0, strict=True)
    label_colour: Colour
    label_height: int = Field(ge=0, strict=True)
    label_background_colour: Colour
    label_padding: int = Field(ge=0, strict=True)
    label_gap: int = Field(ge=0, strict=True)
    widest_line: int = Field(gt=0, strict=True)


class TextStyle(TextLook):
    """The look of the text, with the font as a full path found by the asset lookup."""

    font_path: Path


class SheetLook(_TimelinePart):
    """What the preview sheet and the look sheet show (README decision 59, B57, B58).

    Written once here: the profile's `[sheets]` table is this, and the timeline carries it so the
    renderer decides nothing.

    - `preview_moments`: where in each scene the preview takes a still, from 0 (its start) to 1
    - `look_columns` and `look_rows`: the look sheet has this many small pictures across and down
    - `picture_width`: pixels across one small picture; its height follows the video's shape
    """

    preview_moments: tuple[Annotated[float, Field(ge=0, le=1, strict=True)], ...] = Field(
        min_length=1
    )
    look_columns: int = Field(gt=0, strict=True)
    look_rows: int = Field(gt=0, strict=True)
    picture_width: int = Field(gt=0, strict=True)


class EndCard(_TimelinePart):
    """The closing picture, shown after the last scene."""

    picture_path: Path
    start: float = Field(ge=0)
    seconds: float = Field(gt=0)


class Timeline(_TimelinePart):
    """The whole video: size, rate, text style, sheets, title, the scenes in order and the end card.

    Entries may touch but never overlap.
    """

    width: int = Field(gt=0)
    height: int = Field(gt=0)
    fps: int = Field(gt=0)
    text_style: TextStyle
    sheets: SheetLook
    title: Title
    entries: tuple[TimelineEntry, ...] = Field(min_length=1)
    end_card: EndCard | None = None

    @model_validator(mode="after")
    def _entries_in_order_without_overlap(self) -> Self:
        for earlier, later in pairwise(self.entries):
            if later.start < earlier.end:
                raise ValueError("timeline entries must be in order and not overlap")
        return self


def video_seconds(timeline: Timeline) -> float:
    """Where the video ends: the end card's end, else the last scene's end."""
    if timeline.end_card is not None:
        return timeline.end_card.start + timeline.end_card.seconds
    return timeline.entries[-1].end


def frame_count(timeline: Timeline) -> int:
    """How many frames the video has: one definition, for the drawing and for the disk check."""
    return max(1, round(video_seconds(timeline) * timeline.fps))


def frames_size_bytes(timeline: Timeline) -> int:
    """The most the drawn frames can take: every pixel as 3 bytes (RGB).

    A PNG frame never needs noticeably more than that, and a real reel uses about 70% of it.
    """
    return frame_count(timeline) * timeline.width * timeline.height * 3
