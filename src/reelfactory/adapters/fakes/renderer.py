"""A fake renderer: one placeholder frame file per scene, and a placeholder audio file."""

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
