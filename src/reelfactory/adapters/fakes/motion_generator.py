"""A fake motion maker: writes a few placeholder frames instead of a clip (README 87)."""

from pathlib import Path

from reelfactory.adapters.fakes.fake_tool import FakeMaker
from reelfactory.domain.project_layout import CLIP_FRAMES_GLOB, clip_frame_file_name

FRAMES_IN_A_FAKE_CLIP = 6


class FakeMotionGenerator(FakeMaker):
    """Every frame is a copy of the picture, so frame 0 is the still, as a real clip's is.

    It cannot draw (only the pixel adapters use Pillow), so the frames do not differ.
    """

    def animate(self, picture_path: Path, motion_description: str, output_folder: Path) -> bool:
        self._start_work("animate", picture_path, motion_description, output_folder)
        if self._makes_nothing_now(output_folder):
            return False
        output_folder.mkdir(parents=True, exist_ok=True)
        for old_frame in output_folder.glob(CLIP_FRAMES_GLOB):
            old_frame.unlink()  # a remake must not keep frames of the clip before
        picture = picture_path.read_bytes()
        for number in range(FRAMES_IN_A_FAKE_CLIP):
            (output_folder / clip_frame_file_name(number)).write_bytes(picture)
        return True
