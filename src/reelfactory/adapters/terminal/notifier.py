"""The terminal notifier: shows the message on standard error, where the owner is looking."""

import sys


class TerminalNotifier:
    """Needs nothing outside this program, so it is always ready and holds nothing to release."""

    def check_ready(self) -> None:
        """Nothing to check: standard error is always there."""

    def release(self) -> None:
        """Nothing was loaded."""

    def notify(self, message: str) -> None:
        """Write a clearly marked block, so it stands out from the normal output."""
        print("[reelfactory notification]", file=sys.stderr)
        print(message, file=sys.stderr)
