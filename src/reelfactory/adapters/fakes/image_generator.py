"""A fake painter: writes a small placeholder file instead of a picture (README 5)."""

from pathlib import Path

from reelfactory.adapters.fakes.fake_tool import FakeMaker


class FakeImageGenerator(FakeMaker):
    def generate(self, description: str, style_prompt: str, output_path: Path) -> bool:
        self._start_work("generate", description, style_prompt, output_path)
        if self._makes_nothing_now(output_path):
            return False
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(description.encode("utf-8"))
        return True
