"""One contact sheet from moments of a video: the path Check and Review share (README 93, 99).

A frame is saved for each moment through the video inspector, and the renderer lays the frames
out with their captions. Which folder a frame goes to is the caller's choice.
"""

from collections.abc import Callable, Sequence
from pathlib import Path

from reelfactory.application.check_moments import Moment
from reelfactory.domain.inspection import ContactTile
from reelfactory.domain.timeline import Timeline
from reelfactory.ports.renderer import Renderer


def make_contact_sheet(
    renderer: Renderer,
    timeline: Timeline,
    moments: Sequence[Moment],
    save_frame_at: Callable[[float], Path],
    sheet_path: Path,
) -> Path:
    """Save one frame for each moment, in order, and draw them as one sheet at `sheet_path`."""
    tiles = [ContactTile(save_frame_at(moment.seconds), moment.caption) for moment in moments]
    renderer.make_contact_sheet(timeline, tiles, sheet_path)
    return sheet_path
