"""The moments of the video the Check station shows on the contact sheet (README 93, B61).

That is the start of every scene (a scene change) and every moment a video check flagged. The
flagged time is the number the check carried (`ValidationWarning.at_seconds`), never read back
out of its wording. The caption names the check by its engine identifier, such as `jump`, not
by an English sentence, and writes the scene as `#2`, so it reads the same in any language.
"""

from dataclasses import dataclass

from reelfactory.domain.timeline import Timeline, TimelineEntry
from reelfactory.domain.validation import ValidationWarning


@dataclass(frozen=True)
class Moment:
    """One second of the video to show, and the caption to write under it."""

    seconds: float
    caption: str


def scene_change_seconds(entry: TimelineEntry) -> float:
    """The second the new scene is fully on screen: a cut at its start, a dissolve once it is over.

    During a dissolve the frame still blends in the previous scene, so a picture taken at the
    entry's start would show that scene (a cut has a dissolve of 0, so one sum covers both).
    """
    return entry.start + entry.dissolve_seconds


def scene_question_seconds(entry: TimelineEntry, fade_out_seconds: float, fps: int) -> float:
    """The second the scene questions are asked of: late in the scene, before its text fades.

    A label shows until its scene ends, so by then every label is on screen (README 94). The text
    fades out over the scene's last `fade_out_seconds` (B53), so the moment is that long before
    the end, and one more frame back so the fade has not begun.
    """
    one_frame = 1 / fps
    return max(scene_change_seconds(entry), entry.end - fade_out_seconds - one_frame)


def moments_of(timeline: Timeline, warnings: tuple[ValidationWarning, ...]) -> list[Moment]:
    """Every scene change and every flagged moment, earliest first.

    At the same second a scene change comes before a flagged moment, as the sort is stable.
    """
    moments = [
        Moment(
            scene_change_seconds(entry),
            _caption(scene_change_seconds(entry), entry.scene_number, None),
        )
        for entry in timeline.entries
    ]
    moments += [
        Moment(
            warning.at_seconds, _caption(warning.at_seconds, warning.scene_number, warning.check)
        )
        for warning in warnings
        if warning.at_seconds is not None
    ]
    return sorted(moments, key=lambda moment: moment.seconds)


def _caption(seconds: float, scene_number: int | None, check: str | None) -> str:
    parts = [f"{seconds:.2f} s"]
    if scene_number is not None:
        parts.append(f"#{scene_number}")
    if check is not None:
        parts.append(check)
    return "  ".join(parts)
