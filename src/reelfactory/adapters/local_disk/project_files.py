"""Project files read from the local disk. It only reads: nothing is written or copied."""

import hashlib
from collections.abc import Mapping
from pathlib import Path

from reelfactory.domain.errors import BriefWrongError
from reelfactory.domain.profile import PROFILE_FILES
from reelfactory.domain.project_layout import asset_places, profile_folder


class LocalDiskProjectFiles:
    """Reads the project that lives under `root`."""

    def __init__(self, root: Path) -> None:
        self._root = root

    def read_brief(self, path: Path) -> str:
        if not path.is_file():
            raise BriefWrongError([f"brief not found: {path}"])
        return _read_text(path)

    def read_profile(self, name: str) -> Mapping[str, str]:
        folder = self._root / profile_folder(name)
        return {
            file: _read_text(folder / file) for file in PROFILE_FILES if (folder / file).is_file()
        }

    def find_asset(self, name: str, video_folder: Path, profile_name: str) -> Path | None:
        for place in asset_places(self._root, video_folder, profile_name):
            if (place / name).is_file():
                return place / name
        return None

    def fingerprint(self, path: Path) -> str:
        return hashlib.sha256(path.read_bytes()).hexdigest()


def _read_text(path: Path) -> str:
    """Read bytes and decode them, the same way the fake does (no newline translation)."""
    return path.read_bytes().decode("utf-8")
