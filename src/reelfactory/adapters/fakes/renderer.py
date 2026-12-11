"""A fake renderer: one placeholder frame file per scene, a placeholder audio file and sheets."""

import unicodedata
from collections.abc import Sequence
from pathlib import Path

from reelfactory.adapters.fakes.fake_tool import FakeTool
from reelfactory.domain.inspection import ContactTile
from reelfactory.domain.project_layout import frame_file_name
from reelfactory.domain.timeline import Timeline


class FakeRenderer(FakeTool):
    """`cannot_draw` holds the characters this fake says its font lacks (none by default).

    `too_wide` holds the words this fake says are wider than any line (none by default).
    `fonts_asked_about` keeps the font of every question (both kinds), and `sizes_asked_about`
    the (size, widest line) of every width question, apart from `calls`, which hold only work.
    """

    def __init__(
        self,
        cannot_draw: str = "",
        too_wide: tuple[str, ...] = (),
        not_ready: str | None = None,
    ) -> None:
        super().__init__(not_ready)
        self._cannot_draw = cannot_draw
        self._too_wide = too_wide
        self.fonts_asked_about: list[Path] = []
        self.sizes_asked_about: list[tuple[int, int]] = []

    def characters_it_cannot_draw(self, text: str, font_path: Path) -> tuple[str, ...]:
        self.fonts_asked_about.append(font_path)
        missing = (
            character
            for character in text
            if character in self._cannot_draw and _is_visible(character)
        )
        return tuple(dict.fromkeys(missing))

    def words_wider_than(
        self, text: str, font_path: Path, size: int, widest_line: int
    ) -> tuple[str, ...]:
        self.fonts_asked_about.append(font_path)
        self.sizes_asked_about.append((size, widest_line))
        return tuple(word for word in dict.fromkeys(text.split()) if word in self._too_wide)

    def render(self, timeline: Timeline, frames_folder: Path, audio_path: Path) -> None:
        self._start_work("render", timeline, frames_folder, audio_path)
        frames_folder.mkdir(parents=True, exist_ok=True)
        for number, entry in enumerate(timeline.entries, start=1):
            frame = frames_folder / frame_file_name(number)
            frame.write_bytes(f"scene {entry.scene_number}".encode())
        audio_path.parent.mkdir(parents=True, exist_ok=True)
        audio_path.write_bytes(b"mixed audio")

    def make_preview_sheet(self, timeline: Timeline, sheet_path: Path) -> None:
        self._start_work("make_preview_sheet", timeline, sheet_path)
        _write_placeholder(sheet_path, b"preview sheet")

    def make_look_sheet(self, timeline: Timeline, frames_folder: Path, sheet_path: Path) -> None:
        self._start_work("make_look_sheet", timeline, frames_folder, sheet_path)
        _write_placeholder(sheet_path, b"look sheet")

    def make_contact_sheet(
        self, timeline: Timeline, tiles: Sequence[ContactTile], sheet_path: Path
    ) -> None:
        self._start_work("make_contact_sheet", timeline, tuple(tiles), sheet_path)
        captions = "\n".join(tile.caption for tile in tiles)
        _write_placeholder(sheet_path, f"contact sheet\n{captions}".encode())


def _write_placeholder(path: Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)


def _is_visible(character: str) -> bool:
    """False for whitespace and `Cf` (format) characters, which the port never reports."""
    return not character.isspace() and unicodedata.category(character) != "Cf"
