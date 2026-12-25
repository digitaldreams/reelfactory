"""The Draw Things painter: makes a picture through the app's local API server.

The request itself is in `painting.py`.

The profile's options (all optional, the defaults are the coffee page's):
- `url`: where Draw Things listens.
- `width`, `height`: the picture size in pixels (B10).
- `model`, `steps`, `guidance`, `sampler`: how the picture is painted.
- `tries`, `wait_seconds`: when the app gives nothing, ask this many times in all, this many
  seconds apart (B19).
- `largest_blank_strip`: the widest blank edge strip to cut off, as a share of a side (B18).
- `timeout_seconds`: how long to wait for one picture.
- `ready_timeout_seconds`: how long the readiness check waits.
"""

import time
from collections.abc import Callable
from pathlib import Path

from reelfactory.adapters.drawthings.app import is_number, require_a_size_the_app_accepts
from reelfactory.adapters.drawthings.painting import DrawThingsPainting
from reelfactory.adapters.drawthings.trim import trim_blank_edges

CHECK_THE_OPTIONS = "check the image generator options in the profile (model, sampler, size)"


class DrawThingsImageGenerator:
    """Paints pictures with Draw Things."""

    def __init__(
        self,
        url: str = "http://127.0.0.1:7860",
        width: int = 896,
        height: int = 1600,
        model: str = "flux_3_klein_i4x.ckpt",
        steps: int = 16,
        guidance: float = 1,
        sampler: str = "DDIM Trailing",
        tries: int = 3,
        wait_seconds: float = 30,
        largest_blank_strip: float = 0.08,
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
        for option, side in (("width", width), ("height", height)):
            if not isinstance(side, int) or isinstance(side, bool) or side < 1:
                raise ValueError(f"option '{option}' must be a whole number, 1 or more")
            require_a_size_the_app_accepts(option, side)
        if not is_number(largest_blank_strip) or not 0 <= largest_blank_strip < 0.5:
            raise ValueError("option 'largest_blank_strip' must be a number from 0 up to 0.5")
        self._size = (width, height)
        self._largest_blank_strip = largest_blank_strip

    def generate(self, description: str, style_prompt: str, output_path: Path) -> bool:
        """Paint the picture, trim its blank edges and save it as a PNG.

        Returns False when the app gave nothing in every try (B19). Raises ToolNotReadyError
        when Draw Things is not running at all: waiting 30 seconds would not start it.
        """
        picture = self._painting.paint(f"{style_prompt} {description}".strip(), self._size)
        if picture is None:
            return False
        trimmed = trim_blank_edges(picture, self._largest_blank_strip)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        trimmed.save(output_path, format="PNG")
        return True

    def check_ready(self) -> None:
        self._painting.check_ready()

    def release(self) -> None:
        """Does nothing: Draw Things has no call to unload its model; the app manages its memory."""
