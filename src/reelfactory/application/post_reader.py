"""Read the text of a `post.md` into a PostText (B119).

A small strict reader on text only; reading the file is the project files port's job. It reads
only the parts of the destinations asked for, collects every problem, and raises them together
as one BriefWrongError, each naming the part as written in `post.md` and what to change.
Headings and field names are English and exact; the text under them may be in any language.
"""

from collections.abc import Collection

from reelfactory.domain.errors import BriefWrongError
from reelfactory.domain.post import Destination, PostText, YoutubeText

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

HEADING_PREFIX = "## "
FACEBOOK_HEADING = "Facebook Reel"
YOUTUBE_HEADING = "YouTube Short"
FIRST_COMMENT_HEADING = "First comment"
REMINDERS_LINE = "Before posting:"
YOUTUBE_FIELDS = ("Title", "Description", "Tags")


def read_post(text: str, destinations: Collection[Destination]) -> PostText:
    """Turn the text of a `post.md` into a PostText, or raise BriefWrongError with every problem."""
    return _PostReader(frozenset(destinations)).read(text)


class _PostReader:
    def __init__(self, destinations: frozenset[Destination]) -> None:
        self._destinations = destinations
        self._problems: list[str] = []

    def read(self, text: str) -> PostText:
        intro, sections = self._split_sections(text.splitlines())
        facebook = None
        youtube = None
        if Destination.FACEBOOK in self._destinations:
            facebook = self._read_facebook(sections.get(FACEBOOK_HEADING))
        if Destination.YOUTUBE in self._destinations:
            youtube = self._read_youtube(sections.get(YOUTUBE_HEADING))
        first_comment = self._first_comment(sections)
        reminders = self._read_reminders(intro)
        if self._problems:
            raise BriefWrongError(self._problems)
        return PostText(
            facebook=facebook, youtube=youtube, first_comment=first_comment, reminders=reminders
        )

    # --- the parts ---

    def _split_sections(self, lines: list[str]) -> tuple[list[str], dict[str, list[str]]]:
        """Split at `## ` headings. `##tag` or `#tag` lines are text, not headings."""
        intro: list[str] = []
        sections: dict[str, list[str]] = {}
        current = intro
        for line in lines:
            if line.startswith(HEADING_PREFIX):
                name = line[len(HEADING_PREFIX) :].strip()
                key = FIRST_COMMENT_HEADING if name.startswith(FIRST_COMMENT_HEADING) else name
                if key in sections and key in self._wanted_headings():
                    self._problems.append(f'"## {name}" is written twice: keep only one')
                current = sections.setdefault(key, [])
            else:
                current.append(line)
        return intro, sections

    def _wanted_headings(self) -> set[str]:
        wanted = {FIRST_COMMENT_HEADING}
        if Destination.FACEBOOK in self._destinations:
            wanted.add(FACEBOOK_HEADING)
        if Destination.YOUTUBE in self._destinations:
            wanted.add(YOUTUBE_HEADING)
        return wanted

    def _read_facebook(self, lines: list[str] | None) -> str | None:
        heading = f'"## {FACEBOOK_HEADING}"'
        if lines is None:
            self._problems.append(f"{heading} is missing: add it with the Facebook text under it")
            return None
        body = _trim_blank_edges(lines)
        if not body:
            self._problems.append(f"{heading} is empty: write the Facebook text under it")
            return None
        return body

    def _read_youtube(self, lines: list[str] | None) -> YoutubeText | None:
        heading = f'"## {YOUTUBE_HEADING}"'
        if lines is None:
            self._problems.append(
                f"{heading} is missing: add it with **Title**, **Description** and **Tags**"
            )
            return None
        fields = self._split_youtube_fields(lines)
        title = self._read_title(fields.get("Title"))
        description = self._read_description(fields.get("Description"))
        tags = self._read_tags(fields.get("Tags"))
        if title is None or description is None or tags is None:
            return None
        return YoutubeText(title=title, description=description, tags=tags)

    def _split_youtube_fields(self, lines: list[str]) -> dict[str, list[str]]:
        fields: dict[str, list[str]] = {}
        current: list[str] | None = None
        for line in lines:
            name = _field_name(line)
            if name is None:
                if current is not None:
                    current.append(line)
                continue
            if name in fields:
                self._problems.append(f"**{name}** is written twice: keep only one")
            current = fields.setdefault(name, [])
        return fields

    def _read_title(self, lines: list[str] | None) -> str | None:
        title = self._required_field("Title", lines)
        if title is None:
            return None
        ok = True
        if "\n" in title:
            self._problems.append("**Title** must be one line: put the whole title on one line")
            ok = False
        ok = self._check_length("Title", title, TITLE_LIMIT) and ok
        ok = self._check_brackets("Title", title) and ok
        return title if ok else None

    def _read_description(self, lines: list[str] | None) -> str | None:
        description = self._required_field("Description", lines)
        if description is None:
            return None
        ok = self._check_length("Description", description, DESCRIPTION_LIMIT)
        ok = self._check_brackets("Description", description) and ok
        return description if ok else None

    def _read_tags(self, lines: list[str] | None) -> tuple[str, ...] | None:
        """Name the first tag problem only: the size means nothing until an empty tag is fixed."""
        text = self._required_field("Tags", lines)
        if text is None:
            return None
        if "\n" in text:
            self._problems.append(
                "**Tags** must be one line: put all tags on one line, with commas between them"
            )
            return None
        tags = tuple(part.strip() for part in text.split(","))
        if "" in tags:
            self._problems.append(
                "**Tags** has an empty tag (two commas in a row, or a comma at an end): "
                "remove the extra comma"
            )
            return None
        size = tags_size(tags)
        if size > TAGS_LIMIT:
            self._problems.append(
                f"**Tags** count {size} characters, YouTube allows {TAGS_LIMIT}: remove "
                f"{size - TAGS_LIMIT} or more (a tag with a space counts {SPACE_TAG_EXTRA} "
                f"more, each comma counts {COMMA_COST})"
            )
            return None
        return tags

    def _required_field(self, name: str, lines: list[str] | None) -> str | None:
        if lines is None:
            self._problems.append(f'**{name}** is missing under "## {YOUTUBE_HEADING}": add it')
            return None
        body = _trim_blank_edges(lines)
        if not body:
            self._problems.append(f"**{name}** is empty: write it under the **{name}** line")
            return None
        return body

    def _check_length(self, name: str, value: str, limit: int) -> bool:
        if len(value) <= limit:
            return True
        over = len(value) - limit
        self._problems.append(
            f"**{name}** has {len(value)} characters, YouTube allows {limit}: cut at least {over}"
        )
        return False

    def _check_brackets(self, name: str, value: str) -> bool:
        found = [mark for mark in FORBIDDEN_IN_TEXT if mark in value]
        if not found:
            return True
        self._problems.append(
            f"**{name}** has {' and '.join(found)}, which YouTube does not allow: remove them"
        )
        return False

    def _first_comment(self, sections: dict[str, list[str]]) -> str | None:
        lines = sections.get(FIRST_COMMENT_HEADING)
        if lines is None:
            return None
        return _trim_blank_edges(lines) or None

    def _read_reminders(self, intro: list[str]) -> tuple[str, ...]:
        """The `- ` lines under `Before posting:`; the list may be absent or empty."""
        reminders: list[str] = []
        inside = False
        for line in intro:
            stripped = line.strip()
            if stripped == REMINDERS_LINE:
                inside = True
            elif inside and stripped.startswith("- "):
                reminders.append(stripped[2:].strip())
        return tuple(reminder for reminder in reminders if reminder)


def tags_size(tags: tuple[str, ...]) -> int:
    """YouTube's count of the tags: each tag's length, 2 more for a space, 1 per comma."""
    letters = sum(len(tag) + (SPACE_TAG_EXTRA if " " in tag else 0) for tag in tags)
    return letters + COMMA_COST * (len(tags) - 1)


def _field_name(line: str) -> str | None:
    stripped = line.strip()
    for name in YOUTUBE_FIELDS:
        if stripped == f"**{name}**":
            return name
    return None


def _trim_blank_edges(lines: list[str]) -> str:
    """Join lines, dropping blank lines at the start and end only; the inside stays as written."""
    start = 0
    end = len(lines)
    while start < end and not lines[start].strip():
        start += 1
    while end > start and not lines[end - 1].strip():
        end -= 1
    return "\n".join(lines[start:end])
