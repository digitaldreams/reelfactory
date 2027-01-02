"""`reel sync`: read each place's videos, match them to our reels and save what they said.

The files come first and every problem is named at once (exit 2); only then is a place asked.
Each place is read alone, so one that fails keeps its old part of the cache and does not stop
the other (exit 3). A match is kept in the reel's `exports.json` as a found record; nothing is
guessed, so a video that fits no reel or several is only named. It only reads the channels.
"""

import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from reelfactory.application.brief_reader import read_brief
from reelfactory.application.channels_cache import read_channels_cache, write_channels_cache
from reelfactory.application.export import read_export_records, words_of
from reelfactory.application.export_send import append_record
from reelfactory.application.insights import (
    check_logged_in,
    keep_readings,
    problems_message,
    read_every_answer,
    read_insight_entries,
    unreadable_message,
)
from reelfactory.application.outcome import RunOutcome
from reelfactory.application.post_reader import read_post_file
from reelfactory.application.profile_loader import load_profile_named_by_brief
from reelfactory.domain.brief import Brief
from reelfactory.domain.channels import CachedPlace, CachedVideo
from reelfactory.domain.errors import BriefWrongError, ReelfactoryError, UnknownError
from reelfactory.domain.exit_codes import ExitCode
from reelfactory.domain.export import ExportRecord
from reelfactory.domain.insights import InsightEntry, ListedVideo, VideoReading, VideoState
from reelfactory.domain.post import Destination, PostText
from reelfactory.domain.profile import ExportSettings
from reelfactory.domain.project_layout import BRIEF_FILE, EXPORTS_FILE, INSIGHTS_FILE
from reelfactory.ports.clock import Clock
from reelfactory.ports.insights import Insights
from reelfactory.ports.job_store import JobStore
from reelfactory.ports.project_files import ProjectFiles

# What the text is called at each place, for the words of a message.
TEXT_NAME = {Destination.YOUTUBE: "title", Destination.FACEBOOK: "text"}
SHOWN_TEXT_LIMIT = 60


@dataclass(frozen=True)
class _Reel:
    """One video folder whose page is synced: its records, what is kept and its post text."""

    folder: Path
    page: str
    export: ExportSettings
    records: list[ExportRecord]
    kept: list[InsightEntry]
    post: PostText | None


@dataclass
class _PlaceRead:
    """What one place gave: the lines to show, the answers, the records found and its cache part."""

    lines: list[str]
    answers: Mapping[str, VideoReading]
    found: list[tuple[Path, ExportRecord]]
    part: CachedPlace


@dataclass
class _Files:
    """The video folders that count, and what was wrong or worth a line while reading them."""

    reels: list[_Reel] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


class SyncRun:
    """Reads the places of the pages the video folders name and saves the result."""

    def __init__(
        self,
        files: ProjectFiles,
        job_store: JobStore,
        clock: Clock,
        places: Mapping[Destination, Insights],
    ) -> None:
        self._files = files
        self._job_store = job_store
        self._clock = clock
        self._places = places

    def run(self) -> RunOutcome:
        """Read every place some page names, match, keep, and say how it went."""
        folders = self._read_files()
        problems = [*folders.problems, *self._playlist_problems(folders.reels)]
        if problems:
            return RunOutcome(ExitCode.BRIEF_WRONG, problems_message(problems))
        # Only the places this run was given readers for: `reel export next` asks just its own.
        asked = [
            place
            for place in Destination
            if place in self._places and _members(place, folders.reels)
        ]
        if not asked:
            return RunOutcome(ExitCode.BUILT_CLEAN, _nothing_to_ask_message(folders.notes))
        return self._sync(folders, asked)

    def _playlist_problems(self, reels: list[_Reel]) -> list[str]:
        """The playlist is needed only when YouTube is among the places asked."""
        if Destination.YOUTUBE not in self._places:
            return []
        return _playlist_problems(reels)

    # --- the files ---

    def _read_files(self) -> _Files:
        result = _Files()
        for folder in self._files.list_video_folders():
            reel = self._reel_of(folder, result)
            if reel is not None:
                result.reels.append(reel)
        return result

    def _reel_of(self, folder: Path, found: _Files) -> _Reel | None:
        """The reel of a folder, or None when its page is not synced (or cannot be known)."""
        records = read_export_records(self._files, folder)
        has_records = records != []  # unreadable records count as records: they must not be lost
        brief, why_not = self._brief_of(folder)
        if brief is None:
            if has_records and why_not is not None:
                found.problems.append(why_not)
            return None
        export, profile_problems = self._export_of(brief)
        if export is None:
            if has_records:
                found.problems.extend(profile_problems)
            return None
        if not _has_any_id(export):
            return None
        return self._reel_with_files(folder, export, brief, records, found)

    def _reel_with_files(
        self,
        folder: Path,
        export: ExportSettings,
        brief: Brief,
        records: list[ExportRecord] | None,
        found: _Files,
    ) -> _Reel:
        if records is None:
            found.problems.append(unreadable_message(folder, EXPORTS_FILE))
        kept = read_insight_entries(self._files, folder)
        if kept is None:
            found.problems.append(unreadable_message(folder, INSIGHTS_FILE))
        post, post_problems = read_post_file(self._files, folder)
        for problem in post_problems:
            found.notes.append(
                f"{folder.name}: {problem}; its videos are not matched by text until then"
            )
        return _Reel(folder, brief.profile, export, records or [], kept or [], post)

    def _brief_of(self, folder: Path) -> tuple[Brief | None, str | None]:
        """The brief the job kept, else `brief.md`; when neither, why the page is not known."""
        try:
            job = self._job_store.load(folder)
        except UnknownError as error:
            return None, f"{folder.name}: its job cannot be read ({error}): fix or remove it"
        if job is not None:
            return job.brief, None
        try:
            return read_brief(self._files.read_brief(folder / BRIEF_FILE)), None
        except BriefWrongError:
            return (
                None,
                f"{folder.name} has no job and no readable {BRIEF_FILE}: its page is not known",
            )

    def _export_of(self, brief: Brief) -> tuple[ExportSettings | None, list[str]]:
        """The page's `[export]`, or None with the problems that stopped its profile loading."""
        try:
            profile = load_profile_named_by_brief(brief, self._files)
        except BriefWrongError as error:
            return None, list(error.problems)
        return profile.settings.export, []

    # --- the places, each alone ---

    def _sync(self, folders: _Files, asked: list[Destination]) -> RunOutcome:
        reels = folders.reels
        cache, cache_problem = read_channels_cache(self._files)
        now = self._clock.now()
        lines = [
            *folders.notes,
            *([f"{cache_problem}: it was made again"] if cache_problem else []),
        ]
        failed = False
        readings: dict[Destination, Mapping[str, VideoReading]] = {}
        new_records: dict[Path, list[ExportRecord]] = {}
        for place in asked:
            try:
                read = self._read_place(place, _members(place, reels), now)
            except ReelfactoryError as error:
                lines.append(f"{place.value}: not read: {words_of(error)}")
                failed = True
                continue
            lines.extend(read.lines)
            readings[place] = read.answers
            cache = cache.with_place(place, read.part)
            for folder, record in read.found:
                new_records.setdefault(folder, []).append(record)
        for reel in reels:
            problem = self._keep(reel, new_records.get(reel.folder, []), readings, now)
            if problem is not None:
                lines.append(problem)
                failed = True
        write_channels_cache(self._files, cache)
        code = ExitCode.STOPPED_BY_ERROR if failed else ExitCode.BUILT_CLEAN
        return RunOutcome(code, "\n".join(lines))

    def _read_place(self, place: Destination, members: list[_Reel], now: datetime) -> _PlaceRead:
        asked = self._places[place]
        check_logged_in(asked, place, {reel.export.channel_id_for(place) for reel in members})
        listed = _listed_by_page(place, asked, members)
        recorded = _recorded_ids(place, members)
        # ids in order, each once (a dict keeps the order of its keys)
        ids = list(dict.fromkeys([*(v.video_id for _, v in listed), *recorded]))
        answers = read_every_answer(asked, place, ids)
        matching = _Matching(place, members, answers, now)
        for page_reels, video in listed:
            matching.match(page_reels, video)
        return _PlaceRead(
            matching.lines(),
            answers,
            matching.found,
            _cache_part(place, listed, recorded, answers, now),
        )

    # --- keeping ---

    def _keep(
        self,
        reel: _Reel,
        found: list[ExportRecord],
        readings: Mapping[Destination, Mapping[str, VideoReading]],
        now: datetime,
    ) -> str | None:
        """Write the reel's found records, then today's numbers of every record it has."""
        written: list[ExportRecord] = []
        problem = None
        for record in found:
            problem = append_record(self._files, reel.folder, record)
            if problem is not None:
                break
            written.append(record)
        read_places = {place for place in readings if _is_member(place, reel)}
        records = [r for r in [*reel.records, *written] if r.destination in read_places]
        keep_readings(self._files, reel.folder, reel.kept, records, readings, now)
        if problem is None:
            return None
        return f"{reel.folder.name}: {problem}; look at it before the next sync or send"


class _Matching:
    """Matches one place's listed videos to reels and counts what it did."""

    def __init__(
        self,
        place: Destination,
        members: list[_Reel],
        answers: Mapping[str, VideoReading],
        now: datetime,
    ) -> None:
        self._place = place
        self._answers = answers
        self._now = now
        self._owner_by_id = {
            record.video_id: reel.folder
            for reel in members
            for record in reel.records
            if record.destination is place
        }
        self.found: list[tuple[Path, ExportRecord]] = []
        self._read = 0
        self._ours = 0
        self._unmatched: list[str] = []

    def match(self, page_reels: list[_Reel], video: ListedVideo) -> None:
        """By id first, then by exact text; a video that fits no reel or several is named."""
        if self._answers[video.video_id].state is VideoState.DELETED:
            return
        self._read += 1
        if video.video_id in self._owner_by_id:
            self._ours += 1
            return
        fitting = [reel for reel in page_reels if self._text_of(reel) == _same_form(video.text)]
        if len(fitting) == 1:
            self._keep_found(fitting[0], video)
        else:
            self._unmatched.append(self._unmatched_line(video, fitting))

    def lines(self) -> list[str]:
        place = self._place.value
        # each reel once, in the order found (a dict keeps the order of its keys)
        found_now = list(dict.fromkeys(folder.name for folder, _ in self.found))
        ours = f"{self._ours} {'is' if self._ours == 1 else 'are'} our reel{_s(self._ours)}"
        head = f"{place}: {self._read} video{_s(self._read)} read, {ours}"
        if found_now:
            head += f" ({len(self.found)} found now: {', '.join(found_now)})"
        return [head, *self._unmatched]

    def _text_of(self, reel: _Reel) -> str | None:
        """The exact text the reel's `post.toml` gives this place, in the same form."""
        if reel.post is None:
            return None
        if self._place is Destination.YOUTUBE:
            return None if reel.post.youtube is None else _same_form(reel.post.youtube.title)
        return None if reel.post.facebook is None else _same_form(reel.post.facebook)

    def _keep_found(self, reel: _Reel, video: ListedVideo) -> None:
        record = ExportRecord(
            destination=self._place, found_at=self._now, video_id=video.video_id, link=video.link
        )
        self.found.append((reel.folder, record))
        self._ours += 1

    def _unmatched_line(self, video: ListedVideo, fitting: list[_Reel]) -> str:
        name = TEXT_NAME[self._place]
        where = f'{self._place.value}: "{_shown(video.text)}" ({video.link})'
        if not fitting:
            return f"{where} fits no reel: give its post.toml this exact {name}, or leave it"
        names = ", ".join(reel.folder.name for reel in fitting)
        return f"{where} fits {len(fitting)} reels ({names}): keep the {name} in one post.toml only"


# --- small helpers ---


def _has_any_id(export: ExportSettings) -> bool:
    return any(export.channel_id_for(place) for place in Destination)


def _is_member(place: Destination, reel: _Reel) -> bool:
    return bool(reel.export.channel_id_for(place))


def _members(place: Destination, reels: list[_Reel]) -> list[_Reel]:
    """The reels whose page names an id for this place: only their pages are asked."""
    return [reel for reel in reels if _is_member(place, reel)]


def _listing_id(place: Destination, export: ExportSettings) -> str:
    """Where the page's list is: YouTube's playlist, or the Facebook Page itself."""
    if place is Destination.YOUTUBE:
        return export.youtube_playlist_id.strip()
    return export.channel_id_for(place)


def _listed_by_page(
    place: Destination, asked: Insights, members: list[_Reel]
) -> list[tuple[list[_Reel], ListedVideo]]:
    """Each page's list once, every video with the reels of the page it was listed for."""
    pages: dict[str, list[_Reel]] = {}
    for reel in members:
        pages.setdefault(reel.page, []).append(reel)
    listed: list[tuple[list[_Reel], ListedVideo]] = []
    seen: set[str] = set()
    for page_reels in pages.values():
        for video in asked.list_videos(_listing_id(place, page_reels[0].export)):
            if video.video_id not in seen:
                seen.add(video.video_id)
                listed.append((page_reels, video))
    return listed


def _recorded_ids(place: Destination, members: list[_Reel]) -> dict[str, str]:
    """Each id in a record at this place, with its link, for a video a list does not show."""
    return {
        record.video_id: record.link
        for reel in members
        for record in reel.records
        if record.destination is place
    }


def _cache_part(
    place: Destination,
    listed: list[tuple[list[_Reel], ListedVideo]],
    recorded: Mapping[str, str],
    answers: Mapping[str, VideoReading],
    now: datetime,
) -> CachedPlace:
    """What the place said: each listed video, then each recorded one the list did not show."""
    videos = [_cached(v.video_id, v.text, v.link, answers) for _, v in listed]
    shown = {video.video_id for video in videos}
    videos += [_cached(i, None, link, answers) for i, link in recorded.items() if i not in shown]
    return CachedPlace(synced_at=now, videos=tuple(videos))


def _cached(
    video_id: str, text: str | None, link: str, answers: Mapping[str, VideoReading]
) -> CachedVideo:
    reading = answers[video_id]
    return CachedVideo(
        video_id=video_id,
        text=text,
        link=link,
        published_at=reading.published_at,
        state=reading.state,
        numbers=reading.numbers,
    )


def _same_form(text: str) -> str:
    """One Unicode form and no blank edges, so the same text written two ways is equal."""
    return unicodedata.normalize("NFC", text).strip()


def _shown(text: str) -> str:
    """The text on one short line for a message."""
    line = " ".join(text.split())
    if len(line) <= SHOWN_TEXT_LIMIT:
        return line
    return line[: SHOWN_TEXT_LIMIT - 3] + "..."


def _s(count: int) -> str:
    return "" if count == 1 else "s"


def _playlist_problems(reels: list[_Reel]) -> list[str]:
    """A page that names a YouTube channel but no playlist: one line for each page."""
    pages = {
        reel.page
        for reel in reels
        if reel.export.channel_id_for(Destination.YOUTUBE)
        and not reel.export.youtube_playlist_id.strip()
    }
    return [
        f"the page '{page}' names no youtube_playlist_id in [export]: add the id of its "
        "playlist, the part after `list=` in the playlist's link"
        for page in sorted(pages)
    ]


def _nothing_to_ask_message(notes: list[str]) -> str:
    none = (
        "Nothing to read: no page names a YouTube channel or a Facebook Page in [export] "
        "for the videos here."
    )
    return "\n".join([*notes, none])


def stopped_outcome(error: ReelfactoryError) -> RunOutcome:
    """Something other than a wrong file stopped the sync before it was finished (exit 3)."""
    return RunOutcome(ExitCode.STOPPED_BY_ERROR, f"Sync stopped: {words_of(error)}")
