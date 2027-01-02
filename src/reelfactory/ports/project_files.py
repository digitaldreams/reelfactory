"""The project files port: everything the engine reads from the project's folders.

A path given to the port or returned by it is a full path under the project's root, clean
(no `..`), so the rest of the engine can open it directly. Both adapters are built with the
root. `fingerprint` expects a file that exists, for example one `find_asset` returned.
The port reads everything, and writes two kinds of file only: a text file in a video's own
folder (README 33), and the one cache `videos/channels.json`, which has its own two calls and
takes no path. The engine never writes into `shared/` or a profile. The only thing it
deletes is a video's `work/` folder (README 121).
"""

from collections.abc import Mapping
from pathlib import Path
from typing import Protocol


class ProjectFiles(Protocol):
    """Reads the brief and the profile, finds assets, fingerprints files, writes text reports."""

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

    def read_styles(self) -> Mapping[str, str]:
        """Return the text of every picture style, `styles/<name>.md`, keyed by its name.

        Empty when there is no `styles/` folder.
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

    def file_exists(self, path: Path) -> bool:
        """Say whether a file exists at `path`. A folder is not a file.

        Used to pick the next free number for a build (README 38, 65).
        """
        ...

    def list_video_folders(self) -> list[Path]:
        """Return the full path of every folder under `videos/`, sorted by name.

        Empty when there is no `videos/` folder. Used by `reel status` to find the videos.
        """
        ...

    def work_folder_size(self, video_folder: Path) -> int:
        """Return the bytes of all files in the video's `work/` folder; 0 when there is none.

        Raises ValueError when `video_folder` is not a video's folder under `videos/`.
        """
        ...

    def free_space(self) -> int:
        """Return the bytes free on the disk that holds the project.

        The Render station compares it with what the frames can need before it draws (README 139).
        """
        ...

    def delete_work_folder(self, video_folder: Path) -> None:
        """Delete the video's `work/` folder and all in it; do nothing when there is none.

        It takes no path to delete, so nothing else can be deleted by mistake (README 121).
        Raises ValueError when `video_folder` is not a video's folder under `videos/`.
        """
        ...

    def write_text(self, video_folder: Path, path: Path, text: str) -> None:
        """Write `text` (UTF-8) to `path`, which must be inside `video_folder`, such as a report.

        Creates the folders on the way. Raises ValueError naming the path when `video_folder`
        is not a video's folder under `videos/` or `path` is not inside it, so `shared/` and
        the profiles stay read-only.
        """
        ...

    def read_text(self, video_folder: Path, path: Path) -> str | None:
        """Return the UTF-8 text of a file inside a video's folder, or None when there is none.

        None also means a folder at `path` or bytes that are not UTF-8: the caller cannot use
        such a file as text, and treats it as missing (README 114, a picture's note).
        Raises ValueError naming the path when `video_folder` is not a video's folder under
        `videos/` or `path` is not inside it, the same as `write_text`.
        """
        ...

    def read_channels_cache(self) -> str | None:
        """Return the UTF-8 text of `videos/channels.json`, or None when there is none.

        None also means bytes that are not UTF-8, as for `read_text`. It takes no path, so it
        reads nothing else.
        """
        ...

    def write_channels_cache(self, text: str) -> None:
        """Write `text` (UTF-8) to `videos/channels.json`, making `videos/` when it is missing.

        It takes no path, so nothing else can be written by it.
        """
        ...
