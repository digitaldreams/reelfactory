"""A fake motion maker: writes a small placeholder clip file."""

from pathlib import Path

from reelfactory.adapters.fakes.fake_tool import FakeTool


class FakeMotionGenerator(FakeTool):
    def animate(self, picture_path: Path, motion_description: str, output_path: Path) -> None:
        self._start_work("animate", picture_path, motion_description, output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(motion_description.encode("utf-8"))
