"""The renderer port: composes the timeline into frames and mixed audio."""

from collections.abc import Sequence
from pathlib import Path
from typing import Protocol

from reelfactory.domain.inspection import ContactTile
from reelfactory.domain.timeline import Timeline
from reelfactory.ports.tool import Tool


class Renderer(Tool, Protocol):
    """Composes the pictures and voice of every scene. It draws no illustrations.

    A traveller is a supplied picture too; only the dotted trail behind it is drawn (README 131),
    and light, steam and rain over a painting (README 132).
    """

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

    def make_contact_sheet(
        self, timeline: Timeline, tiles: Sequence[ContactTile], sheet_path: Path
    ) -> None:
        """Write one picture to `sheet_path`: every tile small, its caption under it (B61).

        The tiles come in the order given. The picture width, the number of columns and the font
        come from the timeline's sheet and text settings; the rows follow the number of tiles.
        """
        ...

    def characters_it_cannot_draw(self, text: str, font_path: Path) -> tuple[str, ...]:
        """The characters of `text` that the font file has no picture for, for validation (B05).

        Each missing character comes once, in the order it first appears in the text. Spaces and
        invisible format characters are never reported.
        """
        ...

    def words_wider_than(
        self, text: str, font_path: Path, size: int, widest_line: int
    ) -> tuple[str, ...]:
        """The words of `text` too wide for a line in the font at `size`, for validation (B60).

        Text wraps only between words, so a word wider than `widest_line` pixels overflows. A word
        is what whitespace separates, which fits English and Bangla alike. Each word comes once,
        in the order it first appears.
        """
        ...
