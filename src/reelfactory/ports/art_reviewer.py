"""The art reviewer port: looks at the video's contact sheet beside the reference's and answers."""

from pathlib import Path
from typing import Protocol

from reelfactory.ports.tool import Tool


class ArtReviewer(Tool, Protocol):
    """Judges the look of a finished video against a reference the owner approved (README 99)."""

    def review(self, sheet_path: Path, reference_sheet_path: Path, prompt: str) -> str | None:
        """Return the reviewer's raw answer text for the two sheet pictures, or None for no answer.

        `prompt` is the profile's review prompt text, sent as it is: the port never adds to it
        and never reads the answer. The station that asks builds the prompt, reads the scores
        from the answer and asks once more when the answer is broken.

        An adapter may add only what it needs to show the two pictures to its tool. That is
        protocol, not taste, and it is an instruction to the tool, like the format lines the
        Strata adapter sends: it must not decide anything about the review.

        None means the reviewer gave nothing back. A usage limit is a TemporaryError that names
        the reset time when the tool says it; the manager waits and the station never does (B93).
        """
        ...
