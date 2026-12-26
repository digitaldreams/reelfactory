"""Times a human reads are this Mac's own time, never UTC (README 140)."""

from datetime import datetime


def local_time_text(moment: datetime, now: datetime) -> str:
    """`HH:MM` in this Mac's time zone, with the date in front when it is not today.

    `now` is given, not read here, so a test with a fake clock gets the same answer.
    """
    local = moment.astimezone()
    if local.date() == now.astimezone().date():
        return f"{local:%H:%M}"
    return f"{local:%Y-%m-%d %H:%M}"


def log_time_line(moment: datetime) -> str:
    """The first line of `error.log`: the time, with this Mac's zone offset."""
    return f"Time: {moment.astimezone():%Y-%m-%d %H:%M:%S %z}"


def pictures_text(count: int) -> str:
    """ "1 picture" or "3 pictures", for the lines that say how many are checked."""
    return "1 picture" if count == 1 else f"{count} pictures"
