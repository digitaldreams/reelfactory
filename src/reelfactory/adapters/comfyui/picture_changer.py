"""The ComfyUI picture changer: paints one change into a finished picture (README 134, 146).

ComfyUI paints the whole picture again, using the old one as a reference, and every small thing
comes out a little different. So only the changed part of the new painting is used
(`pixels/changed_part.py`): the rest of the result is the old picture, dot for dot.

The profile's options (all optional): `folder`, `models_folder`, `model`, `text_encoder`, `vae`,
`steps` (4 here), `guidance`, `sampler`, `scheduler`, `tries`, `wait_seconds`, `timeout_seconds`
and `start_timeout_seconds`, as for the painter. There is no size: the new picture has the
old one's. The changer owns its own program, apart from the painter's.
"""

import io
import time
from collections.abc import Callable
from pathlib import Path

from PIL import Image

from reelfactory.adapters.comfyui.painting import ComfyUiPainting
from reelfactory.adapters.comfyui.program import ComfyUiProgram
from reelfactory.adapters.comfyui.workflow import (
    LARGEST_SIDE,
    SIDE_STEP,
    SMALLEST_SIDE,
    SamplingOptions,
    changer_workflow,
)
from reelfactory.pixels.changed_part import only_the_changed_part


class ComfyUiPictureChanger:
    """Changes one thing in a picture with ComfyUI."""

    def __init__(
        self,
        folder: str = "~/ComfyUI-Installs/ComfyUI/ComfyUI",
        models_folder: str = "~/ComfyUI-Shared/models",
        model: str = "flux-3-image-klein-UD-Q4_K_XL.gguf",
        text_encoder: str = "qwen3vl_4b_fp8_scaled.safetensors",
        vae: str = "flux2-vae.safetensors",
        steps: int = 4,
        guidance: float = 1,
        sampler: str = "euler",
        scheduler: str = "simple",
        tries: int = 3,
        wait_seconds: float = 30,
        timeout_seconds: float = 1200,
        start_timeout_seconds: float = 180,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        """`sleep` is only for tests, so the waits between tries need not really happen."""
        self._program = ComfyUiProgram(
            folder=folder,
            models_folder=models_folder,
            model=model,
            text_encoder=text_encoder,
            vae=vae,
            start_timeout_seconds=start_timeout_seconds,
            sleep=sleep,
        )
        self._sampling = SamplingOptions(
            model=model,
            text_encoder=text_encoder,
            vae=vae,
            steps=steps,
            guidance=guidance,
            sampler=sampler,
            scheduler=scheduler,
        )
        self._painting = ComfyUiPainting(self._program, tries, wait_seconds, timeout_seconds, sleep)

    def change(self, picture_path: Path, request: str, output_path: Path) -> bool:
        """Paint the change, keep only what changed, and save it at the old picture's size."""
        with Image.open(picture_path) as opened:
            before = opened.convert("RGB")
        size = (_side_the_workflow_accepts(before.width), _side_the_workflow_accepts(before.height))
        reference = _as_png(before.resize(size))

        def workflow_for_try(seed: int) -> dict[str, object]:
            # Inside each try: a stop between two tries empties the input folder, and ComfyUI
            # would then refuse the workflow as if an option were wrong.
            name = self._program.put_picture(reference)
            return changer_workflow(self._sampling, request, name, size, seed)

        painted = self._painting.paint(workflow_for_try)
        if painted is None:
            return False
        output_path.parent.mkdir(parents=True, exist_ok=True)
        only_the_changed_part(before, painted.resize(before.size)).save(output_path, format="PNG")
        return True

    def check_ready(self) -> None:
        self._program.check_ready()

    def release(self) -> None:
        """Stop the program; the next change starts it again."""
        self._program.stop()


def _side_the_workflow_accepts(side: int) -> int:
    """The nearest multiple of 16 inside the limits; a supplied picture has any size."""
    nearest = round(side / SIDE_STEP) * SIDE_STEP
    return min(max(nearest, SMALLEST_SIDE), LARGEST_SIDE)


def _as_png(picture: Image.Image) -> bytes:
    buffer = io.BytesIO()
    picture.save(buffer, format="PNG")
    return buffer.getvalue()
