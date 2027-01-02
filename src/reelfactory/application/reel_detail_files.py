"""Files and flags as the detail page shows them (README 155, point 10).

Every file is an address relative to the video's folder, as plain posix text, with whether the
file is there. Escaping the address for the browser is the template's job. A supplied picture
found in the page's theme or `shared/` gets an address that starts with `../../`, which works
because the page sits in `videos/<id>/`.
"""

from collections.abc import Iterable
from pathlib import Path

from reelfactory.domain.job import WeakResultFlag
from reelfactory.domain.reel_detail_tabs import FileRef, FlagView
from reelfactory.ports.project_files import ProjectFiles


class FileFinder:
    """Makes a FileRef for a file of the video, or for a supplied asset."""

    def __init__(self, files: ProjectFiles, folder: Path, profile_name: str) -> None:
        self._files = files
        self._folder = folder
        self._profile_name = profile_name

    def generated(self, name: str) -> FileRef:
        """A file the engine wrote, named from the video's folder."""
        return FileRef(address=name, is_there=self._files.file_exists(self._folder / name))

    def supplied(self, name: str) -> FileRef:
        """A file a brief names: the video's folder first, then the page's theme, then `shared/`."""
        found = self._files.find_asset(name, self._folder, self._profile_name)
        if found is None:
            return FileRef(address=name, is_there=False)
        address = found.relative_to(self._folder, walk_up=True).as_posix()
        return FileRef(address=address, is_there=True)


def flag_views(flags: Iterable[WeakResultFlag]) -> tuple[FlagView, ...]:
    return tuple(
        FlagView(
            station=flag.station,
            scene_number=flag.scene_number,
            what=flag.what,
            reasons=flag.reasons,
        )
        for flag in flags
    )
