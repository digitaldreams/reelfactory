"""The Draw Things picture changer: paints one change into a finished picture (README 134).

The app paints the whole picture again, starting from the old one, and every small thing comes
out a little different. So only the changed part of the new painting is used (`changed_part.py`):
the rest of the result is the old picture, dot for dot.

The profile's options (all optional): `url`, `model`, `steps`, `guidance`, `sampler`, `tries`,
`wait_seconds`, `timeout_seconds` and `ready_timeout_seconds`, as for the painter. There is no
size: the new picture has the old one's.
"""

import time
from collections.abc import Callable
from pathlib import Path

from PIL import Image

from reelfactory.adapters.drawthings.app import LARGEST_SIDE, SIZE_STEP, SMALLEST_SIDE
from reelfactory.adapters.drawthings.changed_part import only_the_changed_part
from reelfactory.adapters.drawthings.painting import DrawThingsPainting

CHECK_THE_OPTIONS = "check the picture changer options in the profile (model, sampler)"


class DrawThingsPictureChanger:
    """Changes one thing in a picture with Draw Things."""

    def __init__(
        self,
        url: str = "http://127.0.0.1:7860",
        model: str = "flux_3_klein_i4x.ckpt",
        steps: int = 4,
        guidance: float = 1,
        sampler: str = "DDIM Trailing",
        tries: int = 3,
        wait_seconds: float = 30,
        timeout_seconds: float = 1200,
        ready_timeout_seconds: float = 10,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        """`sleep` is only for tests, so the waits between tries need not really happen."""
        self._painting = DrawThingsPainting(
            url=url,
            model=model,
            steps=steps,
            guidance=guidance,
            sampler=sampler,
            tries=tries,
            wait_seconds=wait_seconds,
            timeout_seconds=timeout_seconds,
            ready_timeout_seconds=ready_timeout_seconds,
            sleep=sleep,
            fix_hint=CHECK_THE_OPTIONS,
        )

    def change(self, picture_path: Path, request: str, output_path: Path) -> bool:
        """Paint the change, keep only what changed, and save it at the old picture's size."""
        with Image.open(picture_path) as opened:
            before = opened.convert("RGB")
        size = (_side_the_app_accepts(before.width), _side_the_app_accepts(before.height))
        painted = self._painting.paint(request, size, start_from=before.resize(size))
        if painted is None:
            return False
        output_path.parent.mkdir(parents=True, exist_ok=True)
        only_the_changed_part(before, painted.resize(before.size)).save(output_path, format="PNG")
        return True

    def check_ready(self) -> None:
        self._painting.check_ready()

    def release(self) -> None:
        """Does nothing, like the painter: the app manages its memory."""


def _side_the_app_accepts(side: int) -> int:
    """The nearest multiple of 64 inside the app's limits; a supplied picture has any size."""
    nearest = round(side / SIZE_STEP) * SIZE_STEP
    return min(max(nearest, SMALLEST_SIDE), LARGEST_SIDE)
