"""Keeps a finished picture as soon as it is made (README 114, which changes 35 for pictures).

A small note beside the file says what it was made from and the file's fingerprint. A later run
keeps a picture whose note and file still match, so a stop never loses pictures and a paid
picture is never paid for twice.

With `when_painter_changes = "keep"` (README 147) the note's painter key does not count, so a
picture painted by another painter, or with other options, is still kept. A picture whose
record was never saved (a stopped run) is found by its note alone; the record made then names
today's painter, which is accepted.
"""

from pathlib import Path

from pydantic import BaseModel, ConfigDict, ValidationError

from reelfactory.application.made_from import same_apart_from
from reelfactory.ports.project_files import ProjectFiles

NOTE_ENDING = ".json"  # `scene-1-1.png` is noted in `scene-1-1.png.json`


class _PictureNote(BaseModel):
    """The note beside a picture: change anything it was painted from and it is painted again."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    painted_from: dict[str, str]
    fingerprint: str


class KeptPictures:
    """Reads and writes the notes beside the pictures of one video."""

    def __init__(self, video_folder: Path, files: ProjectFiles) -> None:
        self._video_folder = video_folder
        self._files = files

    def has(
        self, picture: Path, painted_from: dict[str, str], ignored_key: str | None = None
    ) -> bool:
        """True when the picture's note is readable, says the same, and the file is unchanged.

        `ignored_key` is the one note key that may differ (the painter's, when it is kept).

        A missing, unreadable or differently shaped note, or a missing file, means paint.
        """
        text = self._files.read_text(self._video_folder, _note_path(picture))
        if text is None or not self._files.file_exists(picture):
            return False
        try:
            note = _PictureNote.model_validate_json(text)
        except ValidationError:
            return False
        return same_apart_from(
            note.painted_from, painted_from, ignored_key
        ) and note.fingerprint == self._files.fingerprint(picture)

    def keep(self, picture: Path, painted_from: dict[str, str]) -> None:
        """Write the note. Call it only once the file is complete: a stop before this leaves no
        note, or an old note whose fingerprint no longer matches the file."""
        fingerprint = self._files.fingerprint(picture)
        note = _PictureNote(painted_from=painted_from, fingerprint=fingerprint)
        self._files.write_text(self._video_folder, _note_path(picture), note.model_dump_json())


def _note_path(picture: Path) -> Path:
    return picture.with_name(picture.name + NOTE_ENDING)
