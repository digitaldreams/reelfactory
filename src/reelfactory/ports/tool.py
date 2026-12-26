"""The tool port: what every port that talks to an outside tool can do.

Only the ten tool ports of README 29, the picture changer (134) and the video inspector (91)
extend it. Project files, job store and clock are not tools.

While it works, a tool method may raise one of two errors, and the manager decides on both:
- TemporaryError: the tool is busy or hit a limit, maybe naming a retry time. The manager waits
  and retries (B93); a station never does.
- ToolNotReadyError: the tool stopped or is missing, with a fix hint.
  The manager prints it and exits.
`check_ready` raises only ToolNotReadyError. `release` raises neither.

A tool that answers but makes nothing, even after its own retries, is not an error (README 32):
the method says so in its answer (B19, B94) and the station skips and flags it.

Every method that writes a file promises that the file exists at its output path when it returns
normally. A method that returns False (see ImageGenerator, SpeechSynthesizer) wrote nothing.
"""

from typing import Protocol


class Tool(Protocol):
    """Can say whether it is ready and can let go of its model.

    A port that extends Tool must list Protocol again (`class Aligner(Tool, Protocol)`),
    otherwise Python makes it a plain class instead of a protocol.
    """

    def check_ready(self) -> None:
        """Return nothing when the tool is ready to work.

        Raises ToolNotReadyError with a fix hint when it is not. `reel doctor` calls this on every
        tool before a run (B95), so this error is the one way to say "not ready".
        """
        ...

    def release(self) -> None:
        """Free the model or connection, because the station using it is done (B97).

        A station that paints and checks also calls it on its painter between painting and
        checking (B24). The tool may then be used again; it loads again.
        Safe to call when nothing is loaded, and safe to call twice. Raises nothing.
        """
        ...
