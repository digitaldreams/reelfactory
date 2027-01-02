"""The rules of `reel list`: each reel's status, date and numbers, and the next reel (B147, B148).

It reads only our own files and the cache the last sync saved, so it works without the internet
and never asks a place. Where a reel stands on a place comes from its records in `exports.json`
and the cache; what it still needs comes from the detail page's rules. Nothing is printed here.
"""

from collections.abc import Collection
from dataclasses import dataclass
from pathlib import Path

from reelfactory.application.channels_cache import read_channels_cache
from reelfactory.application.reel_detail import read_reel_facts
from reelfactory.application.reel_facts import EXPORT_FLAG_ORDER, ReelFacts
from reelfactory.application.reel_making import making_status, needs_of
from reelfactory.domain.channels import CachedPlace, CachedVideo, ChannelsCache
from reelfactory.domain.errors import UnknownError
from reelfactory.domain.export import ExportRecord
from reelfactory.domain.insights import VideoNumbers, VideoState
from reelfactory.domain.job import Job
from reelfactory.domain.post import Destination
from reelfactory.domain.project_layout import BRIEF_FILE
from reelfactory.domain.reel_detail import NextStep
from reelfactory.domain.reel_list import (
    ListRow,
    NextReel,
    PageList,
    ReelEntry,
    ReelLists,
    ReelNumber,
    ReelStatus,
    UnplacedFolder,
)
from reelfactory.domain.thumbnail import reel_number_of
from reelfactory.ports.clock import Clock
from reelfactory.ports.job_store import JobStore
from reelfactory.ports.project_files import ProjectFiles

EVERY_PLACE = EXPORT_FLAG_ORDER

# The best record of a place is the one furthest along; a deleted video never counts.
_RANK = {VideoState.PUBLIC: 3, VideoState.SCHEDULED: 2, VideoState.DRAFT: 1}
_STATUS_ON_PLACE = {
    VideoState.PUBLIC: ReelStatus.PUBLISHED,
    VideoState.SCHEDULED: ReelStatus.SCHEDULED,
    VideoState.DRAFT: ReelStatus.DRAFT,
}


@dataclass(frozen=True)
class _Standing:
    """A record and what we know of its video: the cache's copy, else only our own record."""

    record: ExportRecord
    cached: CachedVideo | None
    state: VideoState

    @property
    def rank(self) -> tuple[int, bool]:
        return _RANK[self.state], self.cached is not None


@dataclass(frozen=True)
class _Candidate:
    """A folder of a page, with whether it holds a `post.toml` (it decides between twin folders).

    `page` is None when the page cannot be told; `why_page_unknown` then says why (detail 20).
    """

    page: str | None
    entry: ReelEntry
    has_post_file: bool
    why_page_unknown: str | None = None
    places: tuple[Destination, ...] = ()


def read_reel_lists(files: ProjectFiles, job_store: JobStore, clock: Clock) -> ReelLists:
    """The list of every page with `[export]`, from the video folders and the cache."""
    cache, cache_problem = read_channels_cache(files)
    by_page: dict[str, list[_Candidate]] = {}
    without_page: list[_Candidate] = []
    for folder in files.list_video_folders():
        candidate = _candidate_of(folder, files, job_store, cache)
        if candidate is None:
            continue
        if candidate.page is None:
            without_page.append(candidate)
        else:
            by_page.setdefault(candidate.page, []).append(candidate)
    # A numbered folder whose page is unknown may belong to any page, so none may jump over it.
    numbered = [candidate for candidate in without_page if candidate.entry.number is not None]
    pages = tuple(_page_list(page, [*found, *numbered]) for page, found in sorted(by_page.items()))
    unplaced = _unplaced_of(without_page)
    synced_at = {place: part.synced_at for place, part in cache.places.items()}
    cache_note = None
    if cache_problem is not None:
        cache_note = f"{cache_problem}: run `uv run reel sync` to make it again"
    return ReelLists(pages, synced_at, cache_note, clock.now(), unplaced)


def _unplaced_of(without_page: list[_Candidate]) -> tuple[UnplacedFolder, ...]:
    """The folders with no number and no known page: only named, with the reason."""
    found: list[UnplacedFolder] = []
    for candidate in without_page:
        if candidate.entry.number is None and candidate.why_page_unknown is not None:
            found.append(UnplacedFolder(candidate.entry.folder, candidate.why_page_unknown))
    return tuple(sorted(found, key=lambda folder: folder.folder))


def next_reel(page: PageList, places: Collection[Destination]) -> NextReel | None:
    """The lowest number that is on none of these places (B148); None when none is left.

    It is still next when it is not ready: a reel is never jumped over. Then `needs` says what
    it lacks and `first_ready` names the first number after it that could go out.
    """
    open_numbers = [number for number in page.numbers if not number.is_on(places)]
    if not open_numbers:
        return None
    first = open_numbers[0]
    if first.is_ready:
        return NextReel(first, None, None)
    first_ready = next((number for number in open_numbers[1:] if number.is_ready), None)
    return NextReel(first, _needs_of_number(first), first_ready)


# --- one folder ---


def _candidate_of(
    folder: Path, files: ProjectFiles, job_store: JobStore, cache: ChannelsCache
) -> _Candidate | None:
    """The folder as a list entry, or None when its page is known and has no `[export]`."""
    job, job_is_broken = _load_job(folder, job_store)
    facts = read_reel_facts(folder, job, files)
    brief = facts.named_by
    if facts.profile is not None and facts.export is None:
        return None
    standing = _standing(facts, cache)
    status = _status_of(facts, job_is_broken)
    rows = tuple(_row_of(place, found) for place, found in standing.items())
    entry = ReelEntry(
        folder=folder.name,
        number=reel_number_of(folder.name),
        making=status,
        needs=needs_of(facts, status, files),
        rows=rows or (ListRow(place=None, status=status),),
    )
    has_post_file = facts.post is not None or bool(facts.post_problems)
    if brief is None:
        why = f"it has no job and no readable {BRIEF_FILE}, so its page is not known"
        return _Candidate(None, entry, has_post_file, why)
    if facts.profile is None:
        why = f"the profile `{brief.profile}` its brief names cannot be read"
        return _Candidate(None, entry, has_post_file, why)
    return _Candidate(brief.profile, entry, has_post_file, places=_places_named(facts))


def _places_named(facts: ReelFacts) -> tuple[Destination, ...]:
    """The places the page's `[export]` names an id for, in export order."""
    export = facts.export
    if export is None:
        return ()
    return tuple(place for place in EXPORT_FLAG_ORDER if export.channel_id_for(place))


def _load_job(folder: Path, job_store: JobStore) -> tuple[Job | None, bool]:
    """The job, and whether `job.json` is broken (the page is then known from `brief.md`)."""
    try:
        return job_store.load(folder), False
    except UnknownError:
        return None, True


def _status_of(facts: ReelFacts, job_is_broken: bool) -> ReelStatus:
    """What the reel needs: a fault in its files first, else the detail page's making status."""
    if job_is_broken:
        return ReelStatus.JOB_BROKEN
    if facts.records_problem is not None:
        return ReelStatus.RECORDS_UNREADABLE
    return making_status(facts)


# --- where a reel stands on the places ---


def _standing(facts: ReelFacts, cache: ChannelsCache) -> dict[Destination, _Standing]:
    """The best record on each place that counts; a place with none is not in the result."""
    best: dict[Destination, _Standing] = {}
    for place in EXPORT_FLAG_ORDER:
        part = cache.places.get(place)
        standings: list[_Standing] = []
        for record in facts.records:
            if record.destination is not place:
                continue
            standing = _standing_of(record, part)
            if standing is not None:
                standings.append(standing)
        if standings:
            best[place] = max(standings, key=lambda found: found.rank)
    return best


def _standing_of(record: ExportRecord, part: CachedPlace | None) -> _Standing | None:
    """The cache's word when it knows the video, else what our own record says (detail 14)."""
    cached = None
    if part is not None:
        cached = next((video for video in part.videos if video.video_id == record.video_id), None)
    state = _state_of(record, cached)
    if state is VideoState.DELETED:
        return None
    return _Standing(record, cached, state)


def _state_of(record: ExportRecord, cached: CachedVideo | None) -> VideoState:
    if cached is not None:
        return cached.state
    if record.was_found:
        return VideoState.PUBLIC
    return VideoState.SCHEDULED if record.scheduled_for is not None else VideoState.DRAFT


def _row_of(place: Destination, standing: _Standing) -> ListRow:
    cached = standing.cached
    numbers = VideoNumbers() if cached is None else cached.numbers
    is_public = standing.state is VideoState.PUBLIC
    is_scheduled = standing.state is VideoState.SCHEDULED
    return ListRow(
        place=place,
        status=_STATUS_ON_PLACE[standing.state],
        published_at=cached.published_at if is_public and cached is not None else None,
        scheduled_for=standing.record.scheduled_for if is_scheduled else None,
        views=numbers.views,
        likes=numbers.likes,
        comments=numbers.comments,
    )


# --- the numbers of a page ---


def _page_list(page: str, candidates: list[_Candidate]) -> PageList:
    by_number: dict[int, list[_Candidate]] = {}
    unnumbered: list[ReelEntry] = []
    for candidate in candidates:
        number = candidate.entry.number
        if number is None:
            if candidate.entry.is_on(EVERY_PLACE):
                unnumbered.append(candidate.entry)
        else:
            by_number.setdefault(number, []).append(candidate)
    numbers: list[ReelNumber] = []
    left_out: list[str] = []
    for number in sorted(by_number):
        ordered = sorted(by_number[number], key=lambda candidate: candidate.entry.folder)
        standing, undecided = _folders_that_stand(ordered)
        numbers.append(ReelNumber(number, tuple(c.entry for c in standing), undecided))
        left_out.extend(c.entry.folder for c in ordered if c not in standing)
    return PageList(
        page=page,
        numbers=tuple(numbers),
        unnumbered=tuple(sorted(unnumbered, key=lambda entry: entry.folder)),
        left_out=tuple(left_out),
        places=next((c.places for c in candidates if c.page == page), ()),
    )


def _folders_that_stand(ordered: list[_Candidate]) -> tuple[list[_Candidate], bool]:
    """The folders for a number, and whether none was chosen.

    A lone folder; else those on a place; else the one with a `post.toml`; else all of them.
    """
    if len(ordered) == 1:
        return ordered, False
    on_a_place = [candidate for candidate in ordered if candidate.entry.is_on(EVERY_PLACE)]
    if on_a_place:
        return on_a_place, False
    with_post = [candidate for candidate in ordered if candidate.has_post_file]
    if len(with_post) == 1:
        return with_post, False
    return ordered, True


def _needs_of_number(number: ReelNumber) -> NextStep:
    """Why a number that is not ready cannot go out yet."""
    lone_needs = number.reels[0].needs
    if len(number.reels) > 1:
        names = ", ".join(reel.folder for reel in number.reels)
        sentence = (
            f"Choose the folder of #{number.number}: {names}. Keep post.toml in that one only."
        )
        return NextStep(sentence=sentence)
    if lone_needs is None:
        raise ValueError("a number that is ready has nothing left to do")
    return lone_needs
