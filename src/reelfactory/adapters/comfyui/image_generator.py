"""The ComfyUI painter: makes a picture with a ComfyUI program the engine starts itself.

The program is in `program.py`, the workflow in `workflow.py`, the tries in `painting.py`.

The profile's options (all optional, the defaults are those of Comfy Desktop and the coffee page):
- `folder`: ComfyUI's own folder (`main.py`, `.venv`, `custom_nodes`). `models_folder`: where its
  models are. `model` (a `.gguf` file), `text_encoder` and `vae`: the three model files.
- `width`, `height`: the picture size in pixels, a multiple of 16 from 256 to 4096 (B10).
- `steps`, `guidance`, `sampler`, `scheduler`: how the picture is painted.
- `tries`, `wait_seconds`: when the program gives nothing, ask this many times in all, this many
  seconds apart (B19).
- `largest_blank_strip`: the widest blank edge strip to cut off, as a share of a side (B18).
- `timeout_seconds`: how long to wait for one picture; `start_timeout_seconds`: for the program
  to start.
"""

import time
from collections.abc import Callable
from pathlib import Path

from reelfactory.adapters.comfyui.options import is_number
from reelfactory.adapters.comfyui.painting import ComfyUiPainting
from reelfactory.adapters.comfyui.program import ComfyUiProgram
from reelfactory.adapters.comfyui.workflow import (
    SamplingOptions,
    painter_workflow,
    require_a_side_the_workflow_accepts,
)
from reelfactory.pixels.trim import trim_blank_edges


class ComfyUiImageGenerator:
    """Paints pictures with ComfyUI."""

    def __init__(
        self,
        folder: str = "~/ComfyUI-Installs/ComfyUI/ComfyUI",
        models_folder: str = "~/ComfyUI-Shared/models",
        model: str = "flux-3-image-klein-UD-Q4_K_XL.gguf",
        text_encoder: str = "qwen3vl_4b_fp8_scaled.safetensors",
        vae: str = "flux2-vae.safetensors",
        width: int = 896,
        height: int = 1600,
        steps: int = 16,
        guidance: float = 1,
        sampler: str = "euler",
        scheduler: str = "simple",
        tries: int = 3,
        wait_seconds: float = 30,
        largest_blank_strip: float = 0.08,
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
        require_a_side_the_workflow_accepts("width", width)
        require_a_side_the_workflow_accepts("height", height)
        if not is_number(largest_blank_strip) or not 0 <= largest_blank_strip < 0.5:
            raise ValueError("option 'largest_blank_strip' must be a number from 0 up to 0.5")
        self._size = (width, height)
        self._largest_blank_strip = largest_blank_strip

    def generate(self, description: str, style_prompt: str, output_path: Path) -> bool:
        """Paint the picture, trim its blank edges and save it as a PNG.

        Returns False when the program gave nothing in every try (B19). Raises ToolNotReadyError
        when ComfyUI is not ready or refuses the workflow: asking again would not help.
        """
        prompt = f"{style_prompt} {description}".strip()
        picture = self._painting.paint(
            lambda seed: painter_workflow(self._sampling, prompt, self._size, seed)
        )
        if picture is None:
            return False
        trimmed = trim_blank_edges(picture, self._largest_blank_strip)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        trimmed.save(output_path, format="PNG")
        return True

    def check_ready(self) -> None:
        self._program.check_ready()

    def release(self) -> None:
        """Stop the program; the next picture starts it again."""
        self._program.stop()
