"""Times a human reads are this Mac's own time, never UTC (README 140)."""

from datetime import datetime

LOCAL_TIME_FORM = "%Y-%m-%d %H:%M"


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


def read_local_time(text: str) -> datetime | None:
    """`YYYY-MM-DD HH:MM` in this Mac's time as an aware moment; None for any other form.

    A naive time passed to `astimezone()` is taken as the Mac's own time. The text must read
    back the same, so `2027-1-5 9:00` is another form.
    """
    try:
        naive = datetime.strptime(text, LOCAL_TIME_FORM)
    except ValueError:
        return None
    if naive.strftime(LOCAL_TIME_FORM) != text:
        return None
    return naive.astimezone()
