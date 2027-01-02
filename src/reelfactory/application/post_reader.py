"""Read the text of a `post.toml` into a PostText (B119, B128).

A small strict reader on text only; reading the file is the project files port's job. It reads
only the parts of the destinations asked for, collects every problem, and raises them together
as one BriefWrongError, each naming the part as written in `post.toml` and what to change.
Names are English and exact (an unknown name is an error); the texts may be in any language.
"""

import tomllib
from collections.abc import Collection, Mapping
from pathlib import Path

from reelfactory.domain.errors import BriefWrongError
from reelfactory.domain.post import Destination, PostText, YoutubeText
from reelfactory.domain.project_layout import POST_FILE
from reelfactory.ports.project_files import ProjectFiles

# YouTube's own fixed rules, not the page's taste, so they are not settings:
# https://developers.google.com/youtube/v3/docs/videos
# Lengths are Python's `len` of the text (code points): our reading of YouTube's "characters".
TITLE_LIMIT = 100
DESCRIPTION_LIMIT = 5000
TAGS_LIMIT = 500
FORBIDDEN_IN_TEXT = ("<", ">")
# YouTube puts quotes around a tag that holds a space, which counts 2 more.
SPACE_TAG_EXTRA = 2
COMMA_COST = 1

REMINDERS = "reminders"
FIRST_COMMENT = "first_comment"
FACEBOOK_TABLE = "facebook"
YOUTUBE_TABLE = "youtube"
TOP_NAMES = frozenset({REMINDERS, FIRST_COMMENT, FACEBOOK_TABLE, YOUTUBE_TABLE})
FACEBOOK_NAMES = frozenset({"text"})
YOUTUBE_NAMES = frozenset({"title", "description", "tags"})

DESTINATION_TABLES = {Destination.FACEBOOK: FACEBOOK_TABLE, Destination.YOUTUBE: YOUTUBE_TABLE}

type Table = Mapping[str, object]


def read_post(text: str, destinations: Collection[Destination]) -> PostText:
    """Turn the text of a `post.toml` into a PostText, or raise BriefWrongError."""
    return _PostReader(frozenset(destinations), _parse(text)).read()


def read_written_post(text: str) -> PostText:
    """Read every table that is written, whole; raise BriefWrongError if any is wrong.

    A table that is not there is no fault: a brief needs no `post.toml` until it is exported.
    `reel check` and the reel's detail page both read it this way.
    """
    data = _parse(text)
    written = frozenset(place for place, table in DESTINATION_TABLES.items() if table in data)
    return _PostReader(written, data).read()


def check_post_text(text: str) -> None:
    """`reel check`: raise BriefWrongError when a written table is wrong."""
    read_written_post(text)


def read_post_file(files: ProjectFiles, video_folder: Path) -> tuple[PostText | None, list[str]]:
    """The video's `post.toml`, read once: its text when it is there and whole, else its problems.

    No file is no text and no problem. The reel's detail page reads it here, so what it shows
    and what `reel check` says come from one reading.
    """
    text = files.read_text(video_folder, video_folder / POST_FILE)
    if text is None:
        if files.file_exists(video_folder / POST_FILE):
            return None, [f"{POST_FILE} cannot be read as text: fix it"]
        return None, []
    try:
        return read_written_post(text), []
    except BriefWrongError as error:
        return None, [f"{POST_FILE}: {problem}" for problem in error.problems]


def post_file_problems(files: ProjectFiles, video_folder: Path) -> list[str]:
    """`reel check`: the problems of the video's `post.toml`, none when it is not there (B128)."""
    return read_post_file(files, video_folder)[1]


def _parse(text: str) -> Table:
    try:
        return tomllib.loads(text)
    except tomllib.TOMLDecodeError as error:
        raise BriefWrongError([f"it is not valid TOML, {error}: fix that line"]) from error


class _PostReader:
    def __init__(self, destinations: frozenset[Destination], data: Table) -> None:
        self._destinations = destinations
        self._data = data
        self._problems: list[str] = []

    def read(self) -> PostText:
        self._check_names("", self._data, TOP_NAMES)
        facebook = None
        youtube = None
        if Destination.FACEBOOK in self._destinations:
            facebook = self._read_facebook()
        if Destination.YOUTUBE in self._destinations:
            youtube = self._read_youtube()
        first_comment = self._read_first_comment()
        reminders = self._read_reminders()
        if self._problems:
            raise BriefWrongError(self._problems)
        return PostText(
            facebook=facebook, youtube=youtube, first_comment=first_comment, reminders=reminders
        )

    # --- names and tables ---

    def _check_names(self, prefix: str, table: Table, allowed: frozenset[str]) -> None:
        for name in table:
            if name not in allowed:
                where = f'"{prefix}{name}"'
                self._problems.append(
                    f"{where} is not a known name: remove it or fix the spelling "
                    f"(known here: {', '.join(sorted(allowed))})"
                )

    def _table(self, name: str, allowed: frozenset[str]) -> Table | None:
        """The table as written, or None (with a problem) when it is missing or not a table."""
        value = self._data.get(name)
        if value is None:
            self._problems.append(f"[{name}] is missing: add it with {', '.join(sorted(allowed))}")
            return None
        if not isinstance(value, dict):
            self._problems.append(f"{name} must be a table written as [{name}]")
            return None
        self._check_names(f"{name}.", value, allowed)
        return value

    # --- the parts ---

    def _read_facebook(self) -> str | None:
        table = self._table(FACEBOOK_TABLE, FACEBOOK_NAMES)
        if table is None:
            return None
        return self._required_text("facebook", table, "text")

    def _read_youtube(self) -> YoutubeText | None:
        table = self._table(YOUTUBE_TABLE, YOUTUBE_NAMES)
        if table is None:
            return None
        title = self._read_title(table)
        description = self._read_description(table)
        tags = self._read_tags(table)
        if title is None or description is None or tags is None:
            return None
        return YoutubeText(title=title, description=description, tags=tags)

    def _read_title(self, table: Table) -> str | None:
        title = self._required_text("youtube", table, "title")
        if title is None:
            return None
        ok = True
        if "\n" in title:
            self._problems.append("youtube.title must be one line: put the whole title on one line")
            ok = False
        ok = self._check_length("youtube.title", title, TITLE_LIMIT) and ok
        ok = self._check_brackets("youtube.title", title) and ok
        return title if ok else None

    def _read_description(self, table: Table) -> str | None:
        description = self._required_text("youtube", table, "description")
        if description is None:
            return None
        ok = self._check_length("youtube.description", description, DESCRIPTION_LIMIT)
        ok = self._check_brackets("youtube.description", description) and ok
        return description if ok else None

    def _read_tags(self, table: Table) -> tuple[str, ...] | None:
        """Name the first tag problem only: the size means nothing until an empty tag is fixed."""
        raw = table.get("tags")
        if raw is None:
            self._problems.append('youtube.tags is missing: add it, a list such as ["a", "b"]')
            return None
        tags = self._list_of_texts("youtube.tags", raw)
        if tags is None:
            return None
        if not tags:
            self._problems.append("youtube.tags is empty: write at least one tag")
            return None
        tags = tuple(tag.strip() for tag in tags)
        if "" in tags:
            self._problems.append("youtube.tags has an empty tag: remove it or write the tag")
            return None
        if any("," in tag for tag in tags):
            self._problems.append("youtube.tags: a tag has a comma, split it into two tags")
            return None
        size = tags_size(tags)
        if size > TAGS_LIMIT:
            self._problems.append(
                f"youtube.tags count {size} characters, YouTube allows {TAGS_LIMIT}: remove "
                f"{size - TAGS_LIMIT} or more (a tag with a space counts {SPACE_TAG_EXTRA} "
                f"more, each comma counts {COMMA_COST})"
            )
            return None
        return tags

    def _required_text(self, table_name: str, table: Table, name: str) -> str | None:
        where = f"{table_name}.{name}"
        value = table.get(name)
        if value is None:
            self._problems.append(f"{where} is missing: add it under [{table_name}]")
            return None
        if not isinstance(value, str):
            self._problems.append(f"{where} must be a text in quotes")
            return None
        body = _trim_blank_edges(value)
        if not body:
            self._problems.append(f"{where} is empty: write the text")
            return None
        return body

    def _check_length(self, where: str, value: str, limit: int) -> bool:
        if len(value) <= limit:
            return True
        over = len(value) - limit
        self._problems.append(
            f"{where} has {len(value)} characters, YouTube allows {limit}: cut at least {over}"
        )
        return False

    def _check_brackets(self, where: str, value: str) -> bool:
        found = [mark for mark in FORBIDDEN_IN_TEXT if mark in value]
        if not found:
            return True
        self._problems.append(
            f"{where} has {' and '.join(found)}, which YouTube does not allow: remove them"
        )
        return False

    def _read_first_comment(self) -> str | None:
        value = self._data.get(FIRST_COMMENT)
        if value is None:
            return None
        if not isinstance(value, str):
            self._problems.append(f"{FIRST_COMMENT} must be a text in quotes")
            return None
        return _trim_blank_edges(value) or None

    def _read_reminders(self) -> tuple[str, ...]:
        """A list of texts; it may be absent or empty, and an empty reminder means nothing."""
        value = self._data.get(REMINDERS)
        if value is None:
            return ()
        reminders = self._list_of_texts(REMINDERS, value)
        if reminders is None:
            return ()
        stripped = (reminder.strip() for reminder in reminders)
        return tuple(reminder for reminder in stripped if reminder)

    def _list_of_texts(self, where: str, value: object) -> tuple[str, ...] | None:
        if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
            self._problems.append(f'{where} must be a list of texts, such as ["a", "b"]')
            return None
        return tuple(str(item) for item in value)


def tags_size(tags: tuple[str, ...]) -> int:
    """YouTube's count of the tags: each tag's length, 2 more for a space, 1 per comma."""
    letters = sum(len(tag) + (SPACE_TAG_EXTRA if " " in tag else 0) for tag in tags)
    return letters + COMMA_COST * (len(tags) - 1)


def _trim_blank_edges(text: str) -> str:
    """Drop blank lines at the start and end only; the inside stays as written."""
    lines = text.split("\n")
    start = 0
    end = len(lines)
    while start < end and not lines[start].strip():
        start += 1
    while end > start and not lines[end - 1].strip():
        end -= 1
    return "\n".join(lines[start:end])
