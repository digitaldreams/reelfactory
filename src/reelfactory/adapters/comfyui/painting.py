"""One painting, tried a few times: the painter and the changer share it.

ComfyUI runs as its own program (`program.py`). A try that gives nothing (a crash, a lost
connection, a failed painting, a time out) is asked again after a wait. A ToolNotReadyError is
never tried again: a wrong option or a missing part would fail the same way (decision 13).

The workflow is built again for every try, with a new seed: ComfyUI answers a repeated request
from its memory without painting, and a second option would be the same picture.
"""

import random
from collections.abc import Callable
from pathlib import Path
from typing import Protocol

from PIL import Image

from reelfactory.adapters.comfyui.options import is_number

SEED_LIMIT = 2**32


class WorkflowRunner(Protocol):
    """What the tries need from the program: paint one workflow, or give nothing."""

    def run(self, workflow: dict[str, object], timeout_seconds: float) -> Path | None: ...


class ComfyUiPainting:
    """Asks the program for one picture, up to `tries` times."""

    def __init__(
        self,
        program: WorkflowRunner,
        tries: int,
        wait_seconds: float,
        timeout_seconds: float,
        sleep: Callable[[float], None],
    ) -> None:
        if not isinstance(tries, int) or isinstance(tries, bool) or tries < 1:
            raise ValueError("option 'tries' must be a whole number, 1 or more")
        if not is_number(wait_seconds) or wait_seconds < 0:
            raise ValueError("option 'wait_seconds' must be a number, 0 or more")
        if not is_number(timeout_seconds) or timeout_seconds <= 0:
            raise ValueError("option 'timeout_seconds' must be a number above zero")
        self._program = program
        self._tries = tries
        self._wait_seconds = wait_seconds
        self._timeout_seconds = timeout_seconds
        self._sleep = sleep

    def paint(self, workflow_for_try: Callable[[int], dict[str, object]]) -> Image.Image | None:
        """The painting, or None when the program gave nothing in every try (B19).

        `workflow_for_try` gets the seed of the try and builds its workflow: the changer also
        puts its old picture in again inside each try.
        """
        for attempt in range(1, self._tries + 1):
            picture = self._try_once(workflow_for_try)
            if picture is not None:
                return picture
            if attempt < self._tries:
                self._sleep(self._wait_seconds)
        return None

    def _try_once(self, workflow_for_try: Callable[[int], dict[str, object]]) -> Image.Image | None:
        workflow = workflow_for_try(random.randrange(SEED_LIMIT))
        saved = self._program.run(workflow, self._timeout_seconds)
        if saved is None:
            return None
        try:
            with Image.open(saved) as opened:
                return opened.convert("RGB")  # read now: the file goes with the program
        except OSError:  # a cut-off or unreadable picture (UnidentifiedImageError is one too)
            return None
