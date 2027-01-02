"""`reel export next`: which reel goes out, and the words of `--show` (B149, B150).

The choice only reads the lists `reel list` shows, so the two always agree on which reel is next.
It never jumps over a reel: when the next one is not ready it says why and names the first ready
one, which the owner may send by its id. Nothing is sent or written here.
"""

from collections.abc import Collection
from dataclasses import dataclass
from datetime import datetime

from reelfactory.application.export import SAY_WHERE_TO_SEND
from reelfactory.application.local_time import local_time_text
from reelfactory.application.outcome import RunOutcome
from reelfactory.application.reel_facts import EXPORT_FLAG_ORDER
from reelfactory.application.reel_list import next_reel
from reelfactory.domain.exit_codes import ExitCode
from reelfactory.domain.export import ExportPlan
from reelfactory.domain.post import Destination
from reelfactory.domain.reel_detail import NextStep
from reelfactory.domain.reel_list import NextReel, ReelLists, ReelNumber

NEXT_WORD = "next"
SYNC_DID_NOT_END_WELL = "Nothing was sent: the sync did not end well."


@dataclass(frozen=True)
class ReelToSend:
    """The reel the choice landed on: its folder and its number."""

    folder: str
    number: int


def refuse_flags(video_id: str, show: bool, again: bool) -> RunOutcome | None:
    """A flag that does not fit the command is refused before anything is asked or written."""
    is_next = video_id == NEXT_WORD
    if show and not is_next:
        return _refusal("--show works only with `reel export next`")
    if again and is_next:
        return _refusal("--again cannot be used with next: send that reel by its id")
    return None


def refuse_no_place() -> RunOutcome:
    """The same words `reel export <id>` gives when no place was asked."""
    return _refusal(f"Nothing was sent:\n- {SAY_WHERE_TO_SEND}")


def stop_for_bad_sync(synced: RunOutcome) -> RunOutcome | None:
    """A sync that did not end with 0 stops the export, with its code and words."""
    if synced.exit_code == ExitCode.BUILT_CLEAN:
        return None
    return RunOutcome(synced.exit_code, f"{synced.message}\n{SYNC_DID_NOT_END_WELL}")


def after_sync(synced: RunOutcome, outcome: RunOutcome) -> RunOutcome:
    """The sync's own lines first, then how the rest went; the rest decides the exit code."""
    message = "\n".join(part for part in (synced.message, outcome.message) if part)
    return RunOutcome(outcome.exit_code, message, outcome.job)


def choose_next(lists: ReelLists, places: Collection[Destination]) -> ReelToSend | RunOutcome:
    """Pick the reel to send on the asked places, or the outcome that says why none goes (B149)."""
    asked = [place for place in EXPORT_FLAG_ORDER if place in places]
    names = _places_text(asked)
    pages = [page for page in lists.pages if all(place in page.places for place in asked)]
    if not pages:
        return _refusal(f"no page names {names} in [export]")
    if len(pages) > 1:
        return _refusal("more than one page exports there: send the reel by its id")
    found = next_reel(pages[0], asked)
    if found is None:
        return RunOutcome(ExitCode.BUILT_CLEAN, f"Nothing left to publish on {names}.")
    if found.needs is not None:
        return _not_ready(found, found.needs, asked)
    return ReelToSend(found.number.reels[0].folder, found.number.number)


def shown_words(plan: ExportPlan, number: int | None, at_text: str | None, now: datetime) -> str:
    """What `--show` prints once the check passed: the reel, its text, the places and the time."""
    name = plan.folder.name
    lines = [f"Next: #{number} {name}" if number is not None else f"Next: {name}"]
    if plan.post.youtube is not None:
        lines.append(f"YouTube title: {plan.post.youtube.title}")
    if plan.post.facebook is not None:
        first_line = (
            plan.post.facebook.strip().splitlines()[0] if plan.post.facebook.strip() else ""
        )
        lines.append(f"Facebook text starts: {first_line}")
    lines.append(f"Places: {_places_text(list(plan.destinations))}")
    lines.append(_when_text(plan, now))
    lines.append(_thumbnail_text(plan))
    lines.append(f"Nothing was sent. To send it: {_next_command(plan.destinations, at_text)}")
    return "\n".join(lines)


def _when_text(plan: ExportPlan, now: datetime) -> str:
    if plan.moment is None:
        return "As a draft"
    return f"Scheduled for {local_time_text(plan.moment, now)}"


def _thumbnail_text(plan: ExportPlan) -> str:
    if plan.thumbnail is None:
        return "Thumbnail: none"
    if plan.numbered is not None:
        return f"Thumbnail: {plan.thumbnail} (it would be made, with the reel's number)"
    return f"Thumbnail: {plan.thumbnail}"


def _next_command(places: Collection[Destination], at_text: str | None) -> str:
    command = f"uv run reel export next {_flags(places)}"
    return command if at_text is None else f'{command} --at "{at_text}"'


def _flags(places: Collection[Destination]) -> str:
    return " ".join(f"--{place.value}" for place in EXPORT_FLAG_ORDER if place in places)


def _places_text(places: Collection[Destination]) -> str:
    return " and ".join(place.value for place in EXPORT_FLAG_ORDER if place in places)


def _not_ready(found: NextReel, needs: NextStep, asked: Collection[Destination]) -> RunOutcome:
    lines = [f"Next is {_name_of(found.number)}: {needs.sentence}"]
    if needs.command is not None:
        lines.append(f"  {needs.command}")
    if found.first_ready is not None:
        ready = found.first_ready
        folder = ready.reels[0].folder
        command = f"uv run reel export {folder} {_flags(asked)}"
        lines.append(f"The first ready one is #{ready.number} {folder}: {command}")
    lines.append("Nothing was sent.")
    return RunOutcome(ExitCode.BRIEF_WRONG, "\n".join(lines))


def _name_of(number: ReelNumber) -> str:
    """`#N folder`; only `#N` when several folders share the number (the sentence names them)."""
    if len(number.reels) == 1:
        return f"#{number.number} {number.reels[0].folder}"
    return f"#{number.number}"


def _refusal(problem: str) -> RunOutcome:
    """A wrong request, refused before anything is asked or written (exit 2)."""
    return RunOutcome(ExitCode.BRIEF_WRONG, problem)
