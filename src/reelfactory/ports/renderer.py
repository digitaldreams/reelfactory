"""The renderer port: composes the timeline into frames and mixed audio."""

from pathlib import Path
from typing import Protocol

from reelfactory.domain.timeline import Timeline
from reelfactory.ports.tool import Tool


class Renderer(Tool, Protocol):
    """Composes the pictures and voice of every scene. It draws no illustrations."""

    def render(self, timeline: Timeline, frames_folder: Path, audio_path: Path) -> None:
        """Write the frames into `frames_folder` and the mixed audio to `audio_path`.

        The frames are named by the project layout (`frame-000001.png`, ...), from second 0 at
        the timeline's frame rate. The mix is a WAV file. The finisher reads both (decision 66).
        """
        ...

    def make_preview_sheet(self, timeline: Timeline, sheet_path: Path) -> None:
        """Write one picture to `sheet_path`: a row for each scene, a still at each moment of it.

        It is quick, because it draws only those stills and not the whole video (B57).
        """
        ...

    def make_look_sheet(self, timeline: Timeline, frames_folder: Path, sheet_path: Path) -> None:
        """Write one picture to `sheet_path`: frames from `frames_folder` spread evenly (B58).

        It is made from the frames already drawn by `render`.
        """
        ...

    def characters_it_cannot_draw(self, text: str, font_path: Path) -> tuple[str, ...]:
        """The characters of `text` that the font file has no picture for, for validation (B05).

        Each missing character comes once, in the order it first appears in the text. Spaces and
        invisible format characters are never reported.
        """
        ...
