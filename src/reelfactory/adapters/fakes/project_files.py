"""Project files kept in memory. The test fills `files` (full path under the root -> bytes)."""

import hashlib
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

PLENTY_OF_SPACE = 10**15


class FakeProjectFiles:
    """Behaves like the disk adapter, so the same contract tests pass for both."""

    def __init__(self, root: Path, files: dict[Path, bytes] | None = None) -> None:
        self._root = root
        self.files: dict[Path, bytes] = {} if files is None else files
        self.free_bytes = PLENTY_OF_SPACE  # a test sets it to try a full disk

    def read_brief(self, path: Path) -> str:
        if path not in self.files:
            raise BriefWrongError([f"brief not found: {path}"])
        return self.files[path].decode("utf-8")

    def read_profile(self, name: str) -> Mapping[str, str]:
        folder = self._root / profile_folder(name)
        return {
            file: self.files[folder / file].decode("utf-8")
            for file in PROFILE_FILES
            if folder / file in self.files
        }

    def read_styles(self) -> Mapping[str, str]:
        folder = self._root / STYLES_FOLDER
        return {
            path.stem: self.files[path].decode("utf-8")
            for path in sorted(self.files)
            if path.parent == folder and path.suffix == ".md"
        }

    def find_asset(self, name: str, video_folder: Path, profile_name: str) -> Path | None:
        for place in asset_places(self._root, video_folder, profile_name):
            if place / name in self.files:
                return place / name
        return None

    def fingerprint(self, path: Path) -> str:
        if path not in self.files:
            raise FileNotFoundError(path)
        return hashlib.sha256(self.files[path]).hexdigest()

    def file_exists(self, path: Path) -> bool:
        return path in self.files

    def list_video_folders(self) -> list[Path]:
        videos = self._root / VIDEOS_FOLDER
        # a file directly under videos/ is not a video folder; only files inside one count
        folders = {
            videos / path.relative_to(videos).parts[0]
            for path in self.files
            if path.is_relative_to(videos) and len(path.relative_to(videos).parts) >= 2
        }
        return sorted(folders)

    def work_folder_size(self, video_folder: Path) -> int:
        work_folder = work_folder_of(self._root, video_folder)
        return sum(
            len(content) for path, content in self.files.items() if path.is_relative_to(work_folder)
        )

    def free_space(self) -> int:
        return self.free_bytes

    def delete_work_folder(self, video_folder: Path) -> None:
        work_folder = work_folder_of(self._root, video_folder)
        for path in [path for path in self.files if path.is_relative_to(work_folder)]:
            del self.files[path]

    def write_text(self, video_folder: Path, path: Path, text: str) -> None:
        check_writable(self._root, video_folder, path)
        self.files[path] = text.encode("utf-8")

    def read_text(self, video_folder: Path, path: Path) -> str | None:
        check_readable_in_video(self._root, video_folder, path)
        if path not in self.files:
            return None
        try:
            return self.files[path].decode("utf-8")
        except UnicodeDecodeError:
            return None

    def read_channels_cache(self) -> str | None:
        path = self._root / VIDEOS_FOLDER / CHANNELS_FILE
        if path not in self.files:
            return None
        try:
            return self.files[path].decode("utf-8")
        except UnicodeDecodeError:
            return None

    def write_channels_cache(self, text: str) -> None:
        self.files[self._root / VIDEOS_FOLDER / CHANNELS_FILE] = text.encode("utf-8")
