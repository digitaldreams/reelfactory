"""The project files port: everything the engine reads from the project's folders.

A path given to the port or returned by it is a full path under the project's root, clean
(no `..`), so the rest of the engine can open it directly. Both adapters are built with the
root. `fingerprint` expects a file that exists, for example one `find_asset` returned.
The port only reads. The engine never writes into `shared/` or a profile.
"""

from collections.abc import Mapping
from pathlib import Path
from typing import Protocol


class ProjectFiles(Protocol):
    """Reads the brief and the profile, finds assets by name and fingerprints files."""

    def read_brief(self, path: Path) -> str:
        """Return the brief's text, so the brief reader can work on text only.

        Raises BriefWrongError naming the path when the brief does not exist.
        """
        ...

    def read_profile(self, name: str) -> Mapping[str, str]:
        """Return the text of the profile's fixed files, keyed by path inside the profile folder.

        Only files that exist are returned (an empty mapping when the profile does not exist),
        so the profile loader can report everything that is missing in one go.
        """
        ...

    def find_asset(self, name: str, video_folder: Path, profile_name: str) -> Path | None:
        """Find an asset by the name written in the brief, or return None when it is nowhere.

        Looks in the video's folder, then the profile's theme, then `shared/`. The first match
        wins, so a video or a page can override a global asset.
        """
        ...

    def fingerprint(self, path: Path) -> str:
        """Return a text that changes when the file's content changes.

        Used to notice that an input changed since the last run. Raises FileNotFoundError when
        the file does not exist.
        """
        ...
