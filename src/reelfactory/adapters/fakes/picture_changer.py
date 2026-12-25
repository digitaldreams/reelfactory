"""A fake picture changer: writes a small placeholder file instead of a changed picture."""

from pathlib import Path

from reelfactory.adapters.fakes.fake_tool import FakeMaker


class FakePictureChanger(FakeMaker):
    def change(self, picture_path: Path, request: str, output_path: Path) -> bool:
        self._start_work("change", picture_path, request, output_path)
        if self._makes_nothing_now(output_path):
            return False
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(picture_path.read_bytes() + request.encode("utf-8"))
        return True
