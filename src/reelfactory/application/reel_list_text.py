"""The words of `reel list`: each page's table, what was left out, the next reel and the cache.

It only turns what `read_reel_lists` found into text. A number a place did not give is shown as
`-`, never 0 (B130, B147), and times are this Mac's time.
"""

from collections.abc import Sequence
from datetime import datetime

from reelfactory.application.insights_table import MISSING, align_columns
from reelfactory.application.local_time import local_time_text
from reelfactory.application.reel_facts import EXPORT_FLAG_ORDER
from reelfactory.application.reel_list import EVERY_PLACE, next_reel
from reelfactory.domain.post import Destination
from reelfactory.domain.reel_list import ListRow, NextReel, PageList, ReelEntry, ReelLists
from reelfactory.domain.thumbnail import reel_number_of

HEADER = ("#", "reel", "place", "status", "date", "views", "likes", "comments")
UNDECIDED_STATUS = "choose one folder"
INDENT = "  "
SYNC_COMMAND = "uv run reel sync"
EXPORT_NEXT_COMMAND = "uv run reel export next"
NO_PLACE_WORDS = (
    "ready, but the page names no channel: add youtube_channel_id or facebook_page_id "
    "to its [export], using what `uv run reel connect` prints"
)


def format_reel_lists(lists: ReelLists) -> str:
    """The whole answer of `reel list`."""
    blocks = [_page_text(page, lists.read_at) for page in lists.pages]
    if not lists.pages:
        blocks.append("No page has [export] in its settings, so there is nothing to list.")
    if lists.unplaced:
        names = ", ".join(f"{folder.folder} ({folder.reason})" for folder in lists.unplaced)
        blocks.append(f"Not in the list: {names}")
    blocks.append(_cache_text(lists))
    return "\n\n".join(block for block in blocks if block)


# --- one page ---


def _page_text(page: PageList, now: datetime) -> str:
    lines = [page.page, *_table_lines(page, now)]
    if page.left_out:
        lines.append(f"Left out: {', '.join(_left_out_name(folder) for folder in page.left_out)}")
    lines.extend(_next_lines(page))
    return "\n".join(lines)


def _left_out_name(folder: str) -> str:
    number = reel_number_of(folder)
    return folder if number is None else f"{folder} (#{number})"


def _table_lines(page: PageList, now: datetime) -> list[str]:
    cells: list[tuple[str, ...]] = [HEADER]
    for number in page.numbers:
        for entry in number.reels:
            cells.extend(_cells_of(entry, number.undecided, now))
    for entry in page.unnumbered:
        cells.extend(_cells_of(entry, False, now))
    if len(cells) == 1:
        return [f"{INDENT}No reels yet."]
    return [f"{INDENT}{line}" for line in align_columns(cells).splitlines()]


def _cells_of(entry: ReelEntry, undecided: bool, now: datetime) -> list[tuple[str, ...]]:
    """One line for each place the reel is on, else one line saying what it needs."""
    number = "" if entry.number is None else str(entry.number)
    return [_row_cells(number, entry.folder, row, undecided, now) for row in entry.rows]


def _row_cells(
    number: str, folder: str, row: ListRow, undecided: bool, now: datetime
) -> tuple[str, ...]:
    status = UNDECIDED_STATUS if undecided and row.place is None else row.status.value
    return (
        number,
        folder,
        MISSING if row.place is None else row.place.value,
        status,
        _date_of(row, now),
        _count(row.views),
        _count(row.likes),
        _count(row.comments),
    )


def _date_of(row: ListRow, now: datetime) -> str:
    moment = row.published_at or row.scheduled_for
    return MISSING if moment is None else local_time_text(moment, now)


def _count(number: int | None) -> str:
    """A real 0 stays 0; a number the place did not give is `-`."""
    return MISSING if number is None else str(number)


# --- the next reel ---


def _next_lines(page: PageList) -> list[str]:
    found = next_reel(page, page.places or EVERY_PLACE)
    if found is None:
        return ["Next: nothing left to publish."]
    number = found.number
    if found.needs is None:
        return [f"Next: #{number.number} {number.reels[0].folder}, {_ready_words(page.places)}"]
    lines = [f"Next: {_name_of(found)}{found.needs.sentence}"]
    if found.needs.command is not None:
        lines.append(f"{INDENT}{found.needs.command}")
    if found.first_ready is not None:
        ready = found.first_ready
        lines.append(f"First ready after it: #{ready.number} {ready.reels[0].folder}")
    return lines


def _name_of(found: NextReel) -> str:
    """`#N folder: ` in front of what it needs; nothing when several folders share the number.

    The sentence for that case already names the number and every folder.
    """
    number = found.number
    if len(number.reels) == 1:
        return f"#{number.number} {number.reels[0].folder}: "
    return ""


def _ready_words(places: Sequence[Destination]) -> str:
    """The export command, or what to do first when the page names no place to send to."""
    if not places:
        return NO_PLACE_WORDS
    flags = " ".join(f"--{place.value}" for place in places)
    return f"ready: {EXPORT_NEXT_COMMAND} {flags} --show"


# --- the cache ---


def _cache_text(lists: ReelLists) -> str:
    named = {place for page in lists.pages for place in page.places}
    lines: list[str] = []
    for place in EXPORT_FLAG_ORDER:
        if place not in named:
            continue
        synced = lists.synced_at.get(place)
        if synced is None:
            lines.append(f"{place.value}: not read yet: run {SYNC_COMMAND}")
        else:
            lines.append(f"{place.value}: read {local_time_text(synced, lists.read_at)}")
    if lists.cache_note is not None:
        lines.append(lists.cache_note)
    return "\n".join(lines)
