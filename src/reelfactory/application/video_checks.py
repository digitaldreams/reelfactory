"""The checks that read the finished video, not the brief (README 91, 92, B60).

They are plain Python on what the video inspector reports: the length, and small grey frames.
Like every check they only return findings, and the profile's `[checks.*]` table turns each one
on and sets its limit. The numbers that tell a fault from noise are named constants here.

A finding is a scene number (None when no scene is on screen, such as the end card) and a
message that names the time, for example "black frames from 3.20 s to 3.60 s".
"""

from collections.abc import Callable, Iterator
from dataclasses import dataclass
from functools import cached_property
from itertools import pairwise

from reelfactory.domain.inspection import GreyFrame, SoundSamples, VideoFacts
from reelfactory.domain.profile import CheckSettings

type Finding = tuple[int | None, str]
"""Where (a scene number, or None for the whole video) and what; the table adds the check's name."""


@dataclass(frozen=True)
class VideoFinding:
    """What a video check found: its scene, its message, and the second it is about, if it has one.

    The Check station shows each `at_seconds` on the contact sheet (README 93), so it never has
    to pick a time out of the wording. A fault of the whole video has no second.
    """

    scene_number: int | None
    message: str
    at_seconds: float | None = None


type VideoCheck = Callable[[VideoSeen, CheckSettings], list[VideoFinding]]

# The small frame the checks look at. Coffee's size: enough to see black and change, and
# 1800 frames (a minute) take a second or two to compare in plain Python.
SMALL_FRAME_WIDTH = 108
SMALL_FRAME_HEIGHT = 192

# A frame whose average shade (0 to 255) is below this is black: a dark picture is still above it.
BLACK_LEVEL = 12.0
# From one frame to the next, a picture that changes by less than this (average shade per pixel)
# is frozen. Coffee's number. A real clip changes 0.18 or more, a slow push in 0.75 or more.
FROZEN_CHANGE = 0.02

# A jump or an odd frame is a change from one frame to the next of at least this (average shade
# per pixel). A real clip changes 0.18 or more and a camera move far less than this.
BIG_CHANGE = 2.0
# A jump is also this many times the biggest change in the frames around it...
JUMP_TIMES_AROUND = 4
# ...where "around" is this many frame changes before and after.
JUMP_LOOK_FRAMES = 3
# A change within this many frames of a planned change (a cut, the end card, a label popping in)
# is planned.
PLANNED_CHANGE_FRAMES = 1
# An odd frame: the frames either side of it match, to within this share of how far it strays.
ODD_FRAME_BACK_SHARE = 0.3

# A frame is cut into this many horizontal bands, and each band into square cells as high as it.
EMPTY_BANDS = 16
# A cell has something in it when its shades vary by more than this (standard deviation, 0 to 255).
EMPTY_CELL_CONTRAST = 8.0

# A new view starts when the picture is this far (average shade per pixel) from where the view
# began: more than a label or a prop appearing, as a card or a big camera move is.
NEW_VIEW_CHANGE = 15.0
# How often the held view looks (seconds); looking at every frame would only be slower.
HELD_VIEW_STEP_SECONDS = 0.1

# The hook compares the picture's change over this long from frame 0 with the change over the
# same time after it, to find a picture that is still filling in...
HOOK_POP_SECONDS = 0.5
# ...and this long from the start for something moving.
HOOK_MOTION_SECONDS = 1.0


@dataclass(frozen=True)
class SceneSpan:
    """When one scene is on screen, in seconds from the start of the video.

    `moving_until` is where the timeline says the picture stops moving: the end of the camera
    move, or the end of the scene while a clip plays. It equals `start` for a scene that is
    still from the first frame.
    """

    number: int
    start: float
    end: float
    moving_until: float


@dataclass(frozen=True)
class VideoSeen:
    """What the Check station learned about the finished video, handed to each check.

    `frames` are the small grey frames, `fps` of them per second. `planned_changes` are the
    seconds where the timeline plans a sudden change: a scene that comes in with a cut, the end
    card, and the start of each label (labels pop in). A dissolve is not planned as sudden.
    `sound` is read only when a sound check is switched on; it is None otherwise.
    """

    facts: VideoFacts
    frames: tuple[GreyFrame, ...]
    fps: int
    scenes: tuple[SceneSpan, ...]
    planned_changes: tuple[float, ...] = ()
    sound: SoundSamples | None = None

    @cached_property
    def changes(self) -> tuple[float, ...]:
        """How much the picture changes from each frame to the next, worked out once.

        The frozen, jump and odd frame checks all read it, and comparing frames is the slow part.
        """
        # cached_property writes the result into the instance's own __dict__, which "frozen" does
        # not guard (it only blocks attribute assignment); it would break with slots=True.
        return tuple(
            frame.mean_difference(next_frame) for frame, next_frame in pairwise(self.frames)
        )

    def is_planned_change(self, frame_number: int) -> bool:
        """Is the frame at, or next to, a change the timeline planned?"""
        return any(
            abs(frame_number - round(seconds * self.fps)) <= PLANNED_CHANGE_FRAMES
            for seconds in self.planned_changes
        )

    def scene_at(self, seconds: float) -> int | None:
        for scene in self.scenes:
            if scene.start <= seconds < scene.end:
                return scene.number
        return None


def video_seconds(seen: VideoSeen, settings: CheckSettings) -> list[VideoFinding]:
    """A video over the platform's length is cut short or ignored."""
    if settings.max is None or seen.facts.seconds <= settings.max:
        return []
    return [
        VideoFinding(
            None, f"the video is {seen.facts.seconds:.1f} s, the most is {settings.max:.1f} s"
        )
    ]


def black_seconds(seen: VideoSeen, settings: CheckSettings) -> list[VideoFinding]:
    """Black frames mean a render or joining fault; the profile says how long a stretch may last."""
    is_black = [frame.mean_level() < BLACK_LEVEL for frame in seen.frames]
    findings: list[VideoFinding] = []
    for first, after_last in runs_of_true(is_black):
        seconds = (after_last - first) / seen.fps
        if is_longer(seconds, settings.max):
            start = first / seen.fps
            end = after_last / seen.fps
            findings.append(
                VideoFinding(
                    seen.scene_at(start),
                    f"black frames from {start:.2f} s to {end:.2f} s",
                    start,
                )
            )
    return findings


def frozen_seconds(seen: VideoSeen, settings: CheckSettings) -> list[VideoFinding]:
    """A picture that should be moving but does not change, for longer than the profile allows.

    The timeline says where a scene moves: during its camera move, and while a clip plays. Only
    there is a picture that stops changing a fault. A hold after the move, or a still scene,
    is planned, so it is never frozen (a long one is `picture_seconds` or the held view).
    """
    findings: list[VideoFinding] = []
    for scene in seen.scenes:
        first = round(scene.start * seen.fps)
        after_last = min(round(scene.moving_until * seen.fps), len(seen.frames))
        # max(...) only keeps the slice end from reaching -1 when the scene has no moving frames.
        is_still = [
            change < FROZEN_CHANGE for change in seen.changes[first : max(first, after_last - 1)]
        ]
        for first_pair, after_last_pair in runs_of_true(is_still):
            # A run of n still pairs is n + 1 frames on screen with the same picture.
            start, end = first_pair, after_last_pair + 1
            seconds = (end - start) / seen.fps
            if is_longer(seconds, settings.max):
                from_seconds = (first + start) / seen.fps
                message = (
                    f"the picture is frozen from {from_seconds:.2f} s "
                    f"to {(first + end) / seen.fps:.2f} s ({seconds:.1f} s)"
                )
                findings.append(VideoFinding(scene.number, message, from_seconds))
    return findings


def jump(seen: VideoSeen, settings: CheckSettings) -> list[VideoFinding]:
    """One frame where the picture leaps, far more than the frames around it, with no plan for it.

    A cut, the end card and a label popping in are leaps on purpose, and the timeline plans them.
    A dropped or repeated frame, or a bad join in a clip, leaps by accident. Coffee's rule and
    numbers.
    """
    changes = seen.changes
    look = JUMP_LOOK_FRAMES
    findings: list[VideoFinding] = []
    for index in range(look, len(changes) - look):
        around = max(changes[index - look : index] + changes[index + 1 : index + 1 + look])
        leaps = changes[index] > max(BIG_CHANGE, JUMP_TIMES_AROUND * around)
        frame_number = index + 1  # the first frame that shows the new picture
        if leaps and not seen.is_planned_change(frame_number):
            seconds = frame_number / seen.fps
            findings.append(
                VideoFinding(
                    seen.scene_at(seconds),
                    f"one-frame jump at {seconds:.2f} s ({changes[index]:.1f} against "
                    f"{around:.1f} around it)",
                    seconds,
                )
            )
    return findings


def odd_frame(seen: VideoSeen, settings: CheckSettings) -> list[VideoFinding]:
    """One frame that differs from the frame before and the frame after, which match each other.

    That is a flicker: a stray picture between two that agree. Coffee's rule and numbers.
    """
    changes = seen.changes
    findings: list[VideoFinding] = []
    for index in range(len(changes) - 1):
        into, out_of = changes[index], changes[index + 1]
        if into <= BIG_CHANGE or out_of <= BIG_CHANGE:
            continue
        back = seen.frames[index].mean_difference(seen.frames[index + 2])
        if back < ODD_FRAME_BACK_SHARE * min(into, out_of):
            seconds = (index + 1) / seen.fps
            findings.append(
                VideoFinding(
                    seen.scene_at(seconds),
                    f"one odd frame at {seconds:.2f} s (in {into:.1f}, back {back:.1f})",
                    seconds,
                )
            )
    return findings


def empty_frame(seen: VideoSeen, settings: CheckSettings) -> list[VideoFinding]:
    """A picture that is mostly plain background: the painter gave too little.

    The profile's max is the share of the frame, top to bottom, that may be plain (0 to 1).
    Each scene is looked at once, in its middle: a scene shows one picture, and the end card is
    not a scene. Coffee's rule.
    """
    findings: list[VideoFinding] = []
    if settings.max is None:
        return findings
    for scene in seen.scenes:
        seconds = (scene.start + scene.end) / 2
        number = int(seconds * seen.fps)
        if number >= len(seen.frames):
            continue
        share = _plain_band_share(seen.frames[number])
        if share > settings.max:
            findings.append(
                VideoFinding(
                    scene.number,
                    f"{share:.0%} of the frame (top to bottom) is plain background "
                    f"at {seconds:.2f} s, the most is {settings.max:.0%}",
                    seconds,
                )
            )
    return findings


def hook_full_frame(seen: VideoSeen, settings: CheckSettings) -> list[VideoFinding]:
    """The first frame must be complete, not mostly plain background (B54).

    The profile's max is the share of the frame, top to bottom, that may be plain (0 to 1). It
    is the same measure as `empty_frame`, taken on frame 0 where the viewer decides to stay.
    """
    if settings.max is None or not seen.frames:
        return []
    share = _plain_band_share(seen.frames[0])
    if share <= settings.max:
        return []
    return [
        VideoFinding(
            seen.scene_at(0),
            f"{share:.0%} of the first frame (top to bottom) is plain background, "
            f"the most is {settings.max:.0%}",
        )
    ]


def hook_pop_in(seen: VideoSeen, settings: CheckSettings) -> list[VideoFinding]:
    """The picture must be complete on frame 0, not still filling in just after it (B54).

    Coffee compares frame 0 with the frame half a second later. Our scenes push the camera in
    from the first frame, and that would flag a picture that is merely moving. Instead the first
    half second is compared with the next one: a camera move starts softly, so it changes the
    picture less in the first half second than in the next and is never flagged, while a
    picture that fills in changes far more in the first. The profile's max is how much more
    (average shade per pixel).

    Its blind spot: a picture that fills in slowly, over a second or more, changes both halves
    alike and is not caught (a fade from black still is, by the full first frame).
    """
    half = round(HOOK_POP_SECONDS * seen.fps)
    if settings.max is None or 2 * half >= len(seen.frames):
        return []
    first_half = seen.frames[0].mean_difference(seen.frames[half])
    next_half = seen.frames[half].mean_difference(seen.frames[2 * half])
    if first_half - next_half <= settings.max:
        return []
    return [
        VideoFinding(
            seen.scene_at(0),
            f"the picture is still filling in: it changes by {first_half:.1f} in the first "
            f"{HOOK_POP_SECONDS} s and {next_half:.1f} in the next, the most more is "
            f"{settings.max:.1f}; have it complete on frame 0",
        )
    ]


def hook_motion(seen: VideoSeen, settings: CheckSettings) -> list[VideoFinding]:
    """Something must move in the first second (B54).

    The profile's min is the average change in shade per pixel from one frame to the next over
    that second. A scene that holds still from the first frame fails, by design.
    """
    changes = seen.changes[: round(HOOK_MOTION_SECONDS * seen.fps)]
    if settings.min is None or not changes:
        return []
    moving = sum(changes) / len(changes)
    if moving >= settings.min:
        return []
    return [
        VideoFinding(
            seen.scene_at(0),
            f"almost nothing moves in the first second "
            f"(change {moving:.2f}, the least is {settings.min:.2f})",
        )
    ]


def held_view(seen: VideoSeen, settings: CheckSettings) -> list[VideoFinding]:
    """One view on screen for longer than the profile allows.

    A view is what the viewer sees with no big change. It starts where the picture is
    `NEW_VIEW_CHANGE` away from where the previous view started, so two scenes that show the same
    picture are one view, and a label or a small move never starts a new one. This is not
    `picture_seconds`, which counts the scenes that use one picture file.
    """
    findings: list[VideoFinding] = []
    step = max(1, round(HELD_VIEW_STEP_SECONDS * seen.fps))
    for first, after_last in _views(seen.frames, step):
        seconds = (after_last - first) / seen.fps
        if is_longer(seconds, settings.max):
            start = first / seen.fps
            findings.append(
                VideoFinding(
                    seen.scene_at(start),
                    f"one view held for {seconds:.1f} s from {start:.2f} s with no big change",
                    start,
                )
            )
    return findings


def _views(frames: tuple[GreyFrame, ...], step: int) -> Iterator[tuple[int, int]]:
    """(first frame, frame after the last) of each view; only every `step`th frame is compared."""
    if not frames:
        return
    first = 0
    for number in range(step, len(frames), step):
        if frames[first].mean_difference(frames[number]) >= NEW_VIEW_CHANGE:
            yield first, number
            first = number
    yield first, len(frames)


def _plain_band_share(frame: GreyFrame) -> float:
    """The share of the frame's horizontal bands that have nothing in them (0 to 1)."""
    band_height = frame.height // EMPTY_BANDS
    cells = frame.width // band_height
    plain = 0
    for band in range(EMPTY_BANDS):
        rows = range(band * band_height, (band + 1) * band_height)
        if not any(
            _has_contrast(frame, rows, cell * band_height, band_height) for cell in range(cells)
        ):
            plain += 1
    return plain / EMPTY_BANDS


def _has_contrast(frame: GreyFrame, rows: range, left: int, size: int) -> bool:
    """Do the shades in this square vary by more than `EMPTY_CELL_CONTRAST`?"""
    shades = b"".join(
        frame.pixels[row * frame.width + left : row * frame.width + left + size] for row in rows
    )
    mean = sum(shades) / len(shades)
    variance = sum((shade - mean) ** 2 for shade in shades) / len(shades)
    return variance**0.5 > EMPTY_CELL_CONTRAST


def is_longer(seconds: float, limit: float | None) -> bool:
    """Is `seconds` over the profile's limit? Rounded, so 1.0000000000000002 s is not over 1 s.

    A stretch is a whole number of frames divided by the rate, which floating-point may land
    a hair above a limit written as a round number.
    """
    return limit is not None and round(seconds, 2) > limit


def runs_of_true(flags: list[bool]) -> Iterator[tuple[int, int]]:
    """(first index, index after the last) of each stretch of True in a row."""
    start: int | None = None
    for index, flag in enumerate(flags):
        if flag and start is None:
            start = index
        elif not flag and start is not None:
            yield start, index
            start = None
    if start is not None:
        yield start, len(flags)
