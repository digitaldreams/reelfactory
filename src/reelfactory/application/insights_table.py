"""The rows `reel insights` shows: one per place and video, never a total (B130).

A number a place does not give is shown as `-`, never as 0.
"""

from dataclasses import dataclass

from reelfactory.domain.insights import VideoNumbers, VideoState
from reelfactory.domain.post import Destination

MISSING = "-"
HEADER = (
    "reel",
    "place",
    "state",
    "views",
    "avg watch (s)",
    "of reel",
    "likes",
    "comments",
    "shares",
    "new followers",
)


@dataclass(frozen=True)
class InsightRow:
    """One line of the table. `share_percent` is the average watch time over the reel's length."""

    reel: str
    place: Destination
    state: VideoState
    numbers: VideoNumbers
    share_percent: int | None


def share_of_reel(average_seconds: float, reel_seconds: float) -> int | None:
    """The average watch time as a whole percent of the reel; it may be over 100."""
    if reel_seconds <= 0:
        return None
    return round(average_seconds / reel_seconds * 100)


def format_table(rows: list[InsightRow]) -> str:
    """The header and the rows, each column as wide as its widest cell."""
    return align_columns([HEADER, *(_cells_of(row) for row in rows)])


def align_columns(lines: list[tuple[str, ...]]) -> str:
    """Lines of cells as text, each column as wide as its widest cell (`reel list` shares it)."""
    widths = [max(len(line[column]) for line in lines) for column in range(len(lines[0]))]
    return "\n".join(
        "  ".join(cell.ljust(width) for cell, width in zip(line, widths, strict=True)).rstrip()
        for line in lines
    )


def _cells_of(row: InsightRow) -> tuple[str, ...]:
    numbers = row.numbers
    seconds = numbers.average_watch_seconds
    return (
        row.reel,
        row.place.value,
        row.state.value,
        _count(numbers.views),
        MISSING if seconds is None else f"{seconds:.1f}",
        MISSING if row.share_percent is None else f"{row.share_percent}%",
        _count(numbers.likes),
        _count(numbers.comments),
        _count(numbers.shares),
        _count(numbers.new_followers),
    )


def _count(number: int | None) -> str:
    return MISSING if number is None else str(number)
