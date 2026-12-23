"""A fake motion maker: writes a few placeholder frames instead of a clip (README 87)."""

from pathlib import Path

from reelfactory.adapters.fakes.fake_tool import FakeMaker
from reelfactory.domain.project_layout import CLIP_FRAMES_GLOB, clip_frame_file_name

FRAMES_IN_A_FAKE_CLIP = 6


class FakeMotionGenerator(FakeMaker):
    """Every frame holds the shot's description, as the fake painter's picture does.

    It cannot draw (only the pixel adapters use Pillow), so the frames do not differ.
    """

    def film(self, shot_description: str, output_folder: Path) -> bool:
        self._start_work("film", shot_description, output_folder)
        if self._makes_nothing_now(output_folder):
            return False
        output_folder.mkdir(parents=True, exist_ok=True)
        for old_frame in output_folder.glob(CLIP_FRAMES_GLOB):
            old_frame.unlink()  # a remake must not keep frames of the clip before
        for number in range(FRAMES_IN_A_FAKE_CLIP):
            frame = output_folder / clip_frame_file_name(number)
            frame.write_bytes(shot_description.encode("utf-8"))
        return True
