"""What `reel list` knows about the reels of a page, as plain data (README 156, B147, B148).

The rules that fill these live in `application/reel_list.py`. Nothing here asks a place: the
numbers come from the cache the last sync saved, so a missing number stays `None`, never 0 (B130).
"""

from collections.abc import Collection, Mapping
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from reelfactory.domain.post import Destination
from reelfactory.domain.reel_detail import NextStep


class ReelStatus(StrEnum):
    """Where a reel stands: on a place, else what it needs next to be made (the first that fits)."""

    PUBLISHED = "published"
    SCHEDULED = "scheduled"
    DRAFT = "draft waiting"
    NEEDS_SCRIPT = "needs script"
    NEEDS_PICTURES = "needs pictures"
    NEEDS_VOICE_TAKE = "needs voice take"
    NEEDS_VIDEO = "needs video"
    NEEDS_POST_TEXT = "needs post text"
    READY = "ready to publish"
    JOB_BROKEN = "job.json cannot be read"
    PAGE_UNREADABLE = "page cannot be read"
    RECORDS_UNREADABLE = "exports.json cannot be read"


@dataclass(frozen=True)
class ListRow:
    """One line of the list: a reel on one place, or a reel on none (then `place` is None).

    `scheduled_for` is None for a reel scheduled by hand: its time is not known to us.
    """

    place: Destination | None
    status: ReelStatus
    published_at: datetime | None = None
    scheduled_for: datetime | None = None
    views: int | None = None
    likes: int | None = None
    comments: int | None = None


@dataclass(frozen=True)
class ReelEntry:
    """One video folder in the list.

    `making` is what the reel needs next by the detail page's rules, whatever places it is on.
    `needs` is that with its command, and None when the reel is ready to publish.
    """

    folder: str
    number: int | None
    making: ReelStatus
    needs: NextStep | None
    rows: tuple[ListRow, ...]

    def is_on(self, places: Collection[Destination]) -> bool:
        """True when the reel is published, scheduled or waiting as a draft on one of these."""
        return any(row.place in places for row in self.rows)


@dataclass(frozen=True)
class ReelNumber:
    """One number of the page: the folder that stands for it, or every folder when none was chosen.

    `undecided` is true when several folders share the number and nothing tells which one is
    the reel: the number cannot be sent until the owner keeps one folder.
    """

    number: int
    reels: tuple[ReelEntry, ...]
    undecided: bool

    def is_on(self, places: Collection[Destination]) -> bool:
        return any(reel.is_on(places) for reel in self.reels)

    @property
    def is_ready(self) -> bool:
        return not self.undecided and len(self.reels) == 1 and self.reels[0].needs is None


@dataclass(frozen=True)
class PageList:
    """The reels of one page with `[export]`, by number, then unnumbered ones that are on a place.

    `left_out` names the folders that lost their number to another folder.
    `places` are the places its `[export]` names an id for, in export order (none before
    `reel connect`).
    """

    page: str
    numbers: tuple[ReelNumber, ...]
    unnumbered: tuple[ReelEntry, ...]
    left_out: tuple[str, ...]
    places: tuple[Destination, ...] = ()

    def entries(self) -> tuple[ReelEntry, ...]:
        """Every folder shown: the numbered ones in order, then the unnumbered ones."""
        numbered = tuple(reel for number in self.numbers for reel in number.reels)
        return numbered + self.unnumbered


@dataclass(frozen=True)
class NextReel:
    """The next number to publish, what it needs, and the first ready number after it.

    `needs` is None when the number is ready: then `number.reels[0]` is the reel to send.
    """

    number: ReelNumber
    needs: NextStep | None
    first_ready: ReelNumber | None


@dataclass(frozen=True)
class UnplacedFolder:
    """A folder with no number whose page cannot be told: named in one line, with the reason."""

    folder: str
    reason: str


@dataclass(frozen=True)
class ReelLists:
    """Every page's list, when each place was last synced, and why the cache was not used.

    `cache_note` says only that the cache could not be read; the caller adds what to do.
    `unplaced` are the unnumbered folders whose page cannot be told.
    """

    pages: tuple[PageList, ...]
    synced_at: Mapping[Destination, datetime]
    cache_note: str | None
    read_at: datetime
    unplaced: tuple[UnplacedFolder, ...] = ()
