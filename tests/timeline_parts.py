"""Small timeline pieces for tests that only need some valid timeline, not a built one.

Tests import this module by its plain name: pytest puts the `tests` folder on the path.
"""

from pathlib import Path

from reelfactory.domain.timeline import CameraMove, Timeline, TimelineEntry, Title

STILL = CameraMove(zoom_from=1, zoom_to=1, seconds=1)


def entry_of(number: int, start: float, length: float, folder: Path) -> TimelineEntry:
    """A cut-in scene with no labels or sounds, its files named under `folder`."""
    return TimelineEntry(
        scene_number=number,
        start=start,
        length=length,
        picture_path=folder / f"{number}.png",
        voice_path=folder / f"{number}.wav",
        camera=STILL,
    )


def timeline_of(*entries: TimelineEntry) -> Timeline:
    return Timeline(
        width=1080, height=1920, fps=30, title=Title(text="Title", seconds=2), entries=entries
    )
