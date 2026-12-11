"""The checks that read the finished video, not the brief (README 91, 92, B60).

They are plain Python on what the video inspector reports: the length, and small grey frames.
Like every check they only return findings, and the profile's `[checks.*]` table turns each one
on and sets its limit. The numbers that tell a fault from noise are named constants here.

A finding is a scene number (None when no scene is on screen, such as the end card) and a
message that names the time, for example "black frames from 3.20 s to 3.60 s".
"""

from collections.abc import Callable, Iterator
from dataclasses import dataclass
from itertools import pairwise

from reelfactory.domain.inspection import GreyFrame, VideoFacts
from reelfactory.domain.profile import CheckSettings

type Finding = tuple[int | None, str]
"""Where (a scene number, or None for the whole video) and what; the table adds the check's name."""

type VideoCheck = Callable[[VideoSeen, CheckSettings], list[Finding]]

# The small frame the checks look at. Coffee's size: enough to see black and change, and
# 1800 frames (a minute) take a second or two to compare in plain Python.
SMALL_FRAME_WIDTH = 108
SMALL_FRAME_HEIGHT = 192

# A frame whose average shade (0 to 255) is below this is black: a dark picture is still above it.
BLACK_LEVEL = 12.0
# From one frame to the next, a picture that changes by less than this (average shade per pixel)
# is frozen. Coffee's number. A real clip changes 0.18 or more, a slow push in 0.75 or more.
FROZEN_CHANGE = 0.02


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

    `frames` are the small grey frames, `fps` of them per second.
    """

    facts: VideoFacts
    frames: tuple[GreyFrame, ...]
    fps: int
    scenes: tuple[SceneSpan, ...]

    def scene_at(self, seconds: float) -> int | None:
        for scene in self.scenes:
            if scene.start <= seconds < scene.end:
                return scene.number
        return None


def video_seconds(seen: VideoSeen, settings: CheckSettings) -> list[Finding]:
    """A video over the platform's length is cut short or ignored."""
    if settings.max is None or seen.facts.seconds <= settings.max:
        return []
    return [(None, f"the video is {seen.facts.seconds:.1f} s, the most is {settings.max:.1f} s")]


def black_seconds(seen: VideoSeen, settings: CheckSettings) -> list[Finding]:
    """Black frames mean a render or joining fault; the profile says how long a stretch may last."""
    is_black = [frame.mean_level() < BLACK_LEVEL for frame in seen.frames]
    findings: list[Finding] = []
    for first, after_last in _runs_of_true(is_black):
        seconds = (after_last - first) / seen.fps
        if _is_longer(seconds, settings.max):
            start = first / seen.fps
            end = after_last / seen.fps
            findings.append(
                (seen.scene_at(start), f"black frames from {start:.2f} s to {end:.2f} s")
            )
    return findings


def frozen_seconds(seen: VideoSeen, settings: CheckSettings) -> list[Finding]:
    """A picture that should be moving but does not change, for longer than the profile allows.

    The timeline says where a scene moves: during its camera move, and while a clip plays. Only
    there is a picture that stops changing a fault. A hold after the move, or a still scene,
    is planned, so it is never frozen (a long one is `picture_seconds` or the held view).
    """
    findings: list[Finding] = []
    for scene in seen.scenes:
        first = round(scene.start * seen.fps)
        after_last = min(round(scene.moving_until * seen.fps), len(seen.frames))
        is_still = _is_still_to_next(seen.frames[first:after_last])
        for first_pair, after_last_pair in _runs_of_true(is_still):
            # A run of n still pairs is n + 1 frames on screen with the same picture.
            start, end = first_pair, after_last_pair + 1
            seconds = (end - start) / seen.fps
            if _is_longer(seconds, settings.max):
                findings.append(
                    (
                        scene.number,
                        f"the picture is frozen from {(first + start) / seen.fps:.2f} s "
                        f"to {(first + end) / seen.fps:.2f} s ({seconds:.1f} s)",
                    )
                )
    return findings


def _is_still_to_next(frames: tuple[GreyFrame, ...]) -> list[bool]:
    """For each frame but the last: does the next frame show the same picture?"""
    return [
        frame.mean_difference(next_frame) < FROZEN_CHANGE for frame, next_frame in pairwise(frames)
    ]


def _is_longer(seconds: float, limit: float | None) -> bool:
    """Is `seconds` over the profile's limit? Rounded, so 1.0000000000000002 s is not over 1 s.

    A stretch is a whole number of frames divided by the rate, which floating-point may land
    a hair above a limit written as a round number.
    """
    return limit is not None and round(seconds, 2) > limit


def _runs_of_true(flags: list[bool]) -> Iterator[tuple[int, int]]:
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
