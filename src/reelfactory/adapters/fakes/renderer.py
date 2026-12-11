"""A fake renderer: one placeholder frame file per scene, a placeholder audio file and sheets."""

from pathlib import Path

from reelfactory.adapters.fakes.fake_tool import FakeTool
from reelfactory.domain.timeline import Timeline


class FakeRenderer(FakeTool):
    def render(self, timeline: Timeline, frames_folder: Path, audio_path: Path) -> None:
        self._start_work("render", timeline, frames_folder, audio_path)
        frames_folder.mkdir(parents=True, exist_ok=True)
        for entry in timeline.entries:
            frame = frames_folder / f"frame-{entry.scene_number}.png"
            frame.write_bytes(f"scene {entry.scene_number}".encode())
        audio_path.parent.mkdir(parents=True, exist_ok=True)
        audio_path.write_bytes(b"mixed audio")

    def make_preview_sheet(self, timeline: Timeline, sheet_path: Path) -> None:
        self._start_work("make_preview_sheet", timeline, sheet_path)
        _write_placeholder(sheet_path, b"preview sheet")

    def make_look_sheet(self, timeline: Timeline, frames_folder: Path, sheet_path: Path) -> None:
        self._start_work("make_look_sheet", timeline, frames_folder, sheet_path)
        _write_placeholder(sheet_path, b"look sheet")


def _write_placeholder(path: Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
