"""The renderer port: composes the timeline into frames and mixed audio."""

from pathlib import Path
from typing import Protocol

from reelfactory.domain.timeline import Timeline
from reelfactory.ports.tool import Tool


class Renderer(Tool, Protocol):
    """Composes the pictures and voice of every scene. It draws no illustrations."""

    def render(self, timeline: Timeline, frames_folder: Path, audio_path: Path) -> None:
        """Write the frames into `frames_folder` and the mixed audio to `audio_path`."""
        ...
