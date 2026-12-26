"""The shape every station follows (architecture section 5).

A station is built with the ports it needs, the profile, and the video's folder. It takes the
job and returns a new job, and it never calls another station. It also names the tools it
used, so the pipeline can release them once the station is done. The one thing a station may
release itself is its painter: a station that paints and checks (Pictures, Changes) releases it
before each round of checks, so the image model and the checker are never loaded together (B24,
README 145). It has a name too, so the pipeline can say when it starts and when it is done.
"""

from typing import Protocol

from reelfactory.domain.job import Job, Station
from reelfactory.ports.tool import Tool


class StationRunner(Protocol):
    """What the pipeline needs from a station: its name, run it, then ask which tools it used."""

    @property
    def name(self) -> Station:
        """Which of the factory line's stations this is."""
        ...

    @property
    def tools_used(self) -> tuple[Tool, ...]:
        """The tool ports this station worked with, to be released after it."""
        ...

    def run(self, job: Job) -> Job:
        """Return a new job holding this station's records. Raises the domain's error kinds."""
        ...
