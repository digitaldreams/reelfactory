"""Project files on the local disk.

It writes only text files inside a video's folder and the one file `videos/channels.json`,
and deletes only a video's `work/` folder.
"""

import hashlib
import shutil
from collections.abc import Mapping
from pathlib import Path

from reelfactory.domain.errors import BriefWrongError
from reelfactory.domain.profile import PROFILE_FILES
from reelfactory.domain.project_layout import (
    CHANNELS_FILE,
    STYLES_FOLDER,
    VIDEOS_FOLDER,
    asset_places,
    check_readable_in_video,
    check_writable,
    profile_folder,
    work_folder_of,
)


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

    def read_styles(self) -> Mapping[str, str]:
        paths = sorted((self._root / STYLES_FOLDER).glob("*.md"))
        return {path.stem: _read_text(path) for path in paths if path.is_file()}

    def find_asset(self, name: str, video_folder: Path, profile_name: str) -> Path | None:
        for place in asset_places(self._root, video_folder, profile_name):
            if (place / name).is_file():
                return place / name
        return None

    def fingerprint(self, path: Path) -> str:
        return hashlib.sha256(path.read_bytes()).hexdigest()

    def file_exists(self, path: Path) -> bool:
        return path.is_file()

    def list_video_folders(self) -> list[Path]:
        videos = self._root / VIDEOS_FOLDER
        if not videos.is_dir():
            return []
        return sorted(path for path in videos.iterdir() if path.is_dir())

    def work_folder_size(self, video_folder: Path) -> int:
        work_folder = work_folder_of(self._root, video_folder)
        return sum(path.lstat().st_size for path in work_folder.rglob("*") if path.is_file())

    def free_space(self) -> int:
        return shutil.disk_usage(self._root).free

    def delete_work_folder(self, video_folder: Path) -> None:
        work_folder = work_folder_of(self._root, video_folder)
        if work_folder.exists():
            shutil.rmtree(work_folder)  # refuses a link, so it never deletes outside the project

    def write_text(self, video_folder: Path, path: Path, text: str) -> None:
        check_writable(self._root, video_folder, path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))

    def read_text(self, video_folder: Path, path: Path) -> str | None:
        check_readable_in_video(self._root, video_folder, path)
        if not path.is_file():
            return None
        try:
            return _read_text(path)
        except UnicodeDecodeError:
            return None

    def read_channels_cache(self) -> str | None:
        path = self._root / VIDEOS_FOLDER / CHANNELS_FILE
        if not path.is_file():
            return None
        try:
            return _read_text(path)
        except UnicodeDecodeError:
            return None

    def write_channels_cache(self, text: str) -> None:
        path = self._root / VIDEOS_FOLDER / CHANNELS_FILE
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))


def _read_text(path: Path) -> str:
    """Read bytes and decode them, the same way the fake does (no newline translation)."""
    return path.read_bytes().decode("utf-8")
