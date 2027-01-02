"""Sending a checked plan, one place at a time, and telling the human how it went (B122).

Each place runs alone: an error of one is noted and the next still runs. After each success the
record is written at once, so a later failure keeps the earlier record. A record that cannot be
written counts as a failure, so the owner looks before sending the same build again.

The thumbnail goes after the record, because it can wait minutes for the platform. A thumbnail
that is not set does not undo the arrival: it is a thing to look at (exit 1, B126).
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path

from pydantic import ValidationError

from reelfactory.application.export import EXPORT_RECORDS, words_of
from reelfactory.application.local_time import local_time_text
from reelfactory.application.outcome import RunOutcome
from reelfactory.domain.errors import BriefWrongError, ReelfactoryError
from reelfactory.domain.exit_codes import ExitCode
from reelfactory.domain.export import ExportPlan, ExportRecord
from reelfactory.domain.post import Destination
from reelfactory.domain.project_layout import EXPORTS_FILE
from reelfactory.ports.channel import Channel
from reelfactory.ports.clock import Clock
from reelfactory.ports.progress import Progress
from reelfactory.ports.project_files import ProjectFiles


@dataclass(frozen=True)
class PlaceResult:
    """How one place went: `arrived` with its link, or a `failure` in words.

    `thumbnail_problem` says why a video that arrived did not get its thumbnail.
    """

    destination: Destination
    link: str | None
    failure: str | None
    thumbnail_problem: str | None = None

    @property
    def arrived(self) -> bool:
        return self.failure is None


def refusal_outcome(error: BriefWrongError) -> RunOutcome:
    """The export check said no: nothing was sent (exit 2)."""
    problems = "\n".join(f"- {problem}" for problem in error.problems)
    return RunOutcome(ExitCode.BRIEF_WRONG, f"Nothing was sent:\n{problems}")


def stopped_outcome(error: ReelfactoryError) -> RunOutcome:
    """Something other than a refusal stopped the export before any send (exit 3)."""
    return RunOutcome(ExitCode.STOPPED_BY_ERROR, f"Nothing was sent: {words_of(error)}")


def send_plan(
    plan: ExportPlan,
    channels: Mapping[Destination, Channel],
    files: ProjectFiles,
    clock: Clock,
    progress: Progress,
    open_link: Callable[[str], object],
) -> RunOutcome:
    """Send to each place of the plan in turn, record each success, and say how it went.

    At the end `open_link` is given the link of every video that arrived, to show it (B127).
    """
    results = [
        _send_one(place, plan, plan.folder, channels[place], files, clock, progress)
        for place in plan.destinations
    ]
    for result in results:
        if result.link is not None:
            open_link(result.link)
    return RunOutcome(_exit_code_of(results), _message_of(plan, results, clock))


def _send_one(
    place: Destination,
    plan: ExportPlan,
    folder: Path,
    channel: Channel,
    files: ProjectFiles,
    clock: Clock,
    progress: Progress,
) -> PlaceResult:
    progress.say(f"{place.value}: sending the video")
    try:
        arrival = channel.send(plan.video, plan.post, plan.moment)
    except ReelfactoryError as error:
        return PlaceResult(place, None, words_of(error))
    record = ExportRecord(
        destination=place,
        build=plan.build,
        sent_at=clock.now(),
        scheduled_for=plan.moment,
        video_id=arrival.video_id,
        link=arrival.link,
    )
    problem = append_record(files, folder, record)
    failure = None
    if problem is not None:
        failure = (
            f"it arrived, but the record could not be written: {problem}; "
            "look at it before sending again"
        )
    thumbnail_problem = _set_thumbnail(place, arrival.video_id, plan.thumbnail, channel, progress)
    return PlaceResult(place, arrival.link, failure, thumbnail_problem)


# Where the owner sets a thumbnail by hand when ours was not taken.
BY_HAND_IN = {
    Destination.YOUTUBE: "YouTube Studio",
    Destination.FACEBOOK: "Meta Business Suite",
}
# What each place may still be doing with the video when the thumbnail goes.
WAIT_NOTE = {
    Destination.YOUTUBE: "the thumbnail goes when YouTube has processed it (up to 10 minutes)",
    Destination.FACEBOOK: "sending the thumbnail",
}


def _set_thumbnail(
    place: Destination, video_id: str, picture: Path | None, channel: Channel, progress: Progress
) -> str | None:
    """Give the video its thumbnail; return what went wrong in words, or None."""
    if picture is None:
        return None
    progress.say(f"{place.value}: the video arrived; {WAIT_NOTE[place]}")
    try:
        channel.set_thumbnail(video_id, picture)
    except ReelfactoryError as error:
        return f"{words_of(error)}. Set it by hand in {BY_HAND_IN[place]}: {picture}"
    return None


def append_record(files: ProjectFiles, folder: Path, record: ExportRecord) -> str | None:
    """Add the record to `exports.json`; return what went wrong in words, or None.

    The words say what failed; each caller adds what to do about it.
    Shared by a send and by `reel sync` (a found record), so both write the file one way.
    """
    path = folder / EXPORTS_FILE
    try:
        text = files.read_text(folder, path)
        records = [] if text is None else EXPORT_RECORDS.validate_json(text)
        records.append(record)
        files.write_text(folder, path, EXPORT_RECORDS.dump_json(records, indent=2).decode() + "\n")
    except (OSError, ValidationError) as error:
        return f"{type(error).__name__} for {path}"
    return None


def _exit_code_of(results: list[PlaceResult]) -> ExitCode:
    if not all(result.arrived for result in results):
        return ExitCode.STOPPED_BY_ERROR
    if any(result.thumbnail_problem is not None for result in results):
        return ExitCode.BUILT_WITH_THINGS_TO_LOOK_AT
    return ExitCode.BUILT_CLEAN


def _message_of(plan: ExportPlan, results: list[PlaceResult], clock: Clock) -> str:
    when = "a draft"
    if plan.moment is not None:
        when = f"scheduled for {local_time_text(plan.moment, clock.now())}"
    lines: list[str] = []
    for result in results:
        lines.append(_place_line(result, when))
        if result.thumbnail_problem is not None:
            place = result.destination.value
            lines.append(f"{place}: the thumbnail was not set: {result.thumbnail_problem}")
    if any(result.arrived for result in results):
        lines.extend(_after_text(plan))
    return "\n".join(lines)


def _place_line(result: PlaceResult, when: str) -> str:
    place = result.destination.value
    if result.failure is None:
        return f"{place}: {when}: {result.link}"
    link = "" if result.link is None else f" Link: {result.link}"
    failure = result.failure if result.failure.endswith(".") else f"{result.failure}."
    return f"{place}: did not arrive: {failure}{link}"


def _after_text(plan: ExportPlan) -> list[str]:
    lines: list[str] = []
    if plan.post.reminders:
        lines.append("")
        lines.append("Before posting:")
        lines.extend(f"- {reminder}" for reminder in plan.post.reminders)
    if plan.post.first_comment is not None:
        lines.append("")
        lines.append("First comment, to paste by hand and pin:")
        lines.append(plan.post.first_comment)
    return lines
