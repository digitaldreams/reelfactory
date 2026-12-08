"""A fake video finisher: writes a small placeholder video file."""

from pathlib import Path

from reelfactory.adapters.fakes.fake_tool import FakeTool


class FakeVideoFinisher(FakeTool):
    def finish(self, frames_folder: Path, audio_path: Path, output_path: Path) -> None:
        self._start_work("finish", frames_folder, audio_path, output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(b"final video")
