"""`reel insights`: read how the exported reels do, show it, and keep it (B130, B131, B132).

Only ids written in `exports.json` are asked, so a reel not made here is never seen. The files
come first and every problem is named at once; then each place is read alone, so one that fails
does not stop the other. Nothing here sends or costs money.
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from pydantic import TypeAdapter, ValidationError

from reelfactory.application.export import (
    no_video_folder_message,
    read_export_records,
    words_of,
    wrong_account_message,
)
from reelfactory.application.insights_table import InsightRow, format_table, share_of_reel
from reelfactory.application.outcome import RunOutcome
from reelfactory.application.profile_loader import load_profile_named_by_brief
from reelfactory.domain.errors import (
    BriefWrongError,
    ReelfactoryError,
    UnknownError,
)
from reelfactory.domain.exit_codes import ExitCode
from reelfactory.domain.export import ExportRecord
from reelfactory.domain.insights import InsightEntry, VideoNumbers, VideoReading, VideoState
from reelfactory.domain.post import Destination
from reelfactory.domain.project_layout import EXPORTS_FILE, INSIGHTS_FILE
from reelfactory.ports.clock import Clock
from reelfactory.ports.insights import Insights
from reelfactory.ports.job_store import JobStore
from reelfactory.ports.project_files import ProjectFiles
from reelfactory.ports.video_inspector import VideoInspector

INSIGHT_ENTRIES = TypeAdapter(list[InsightEntry])


@dataclass(frozen=True)
class _Reel:
    """One exported reel: its records, what is kept for it and the id each place must be."""

    folder: Path
    records: list[ExportRecord]
    kept: list[InsightEntry]
    wanted: dict[Destination, str]


def read_insight_entries(files: ProjectFiles, folder: Path) -> list[InsightEntry] | None:
    """The entries kept in `insights.json`: none when the file is not there, None when unusable.

    One reader for `reel insights` and the reel's detail page; each words the fault its own way.
    """
    text = files.read_text(folder, folder / INSIGHTS_FILE)
    if text is None:
        return None if files.file_exists(folder / INSIGHTS_FILE) else []
    try:
        return INSIGHT_ENTRIES.validate_json(text)
    except ValidationError:
        return None


class InsightsRun:
    """Reads the numbers of every exported reel, or of one."""

    def __init__(
        self,
        files: ProjectFiles,
        job_store: JobStore,
        clock: Clock,
        inspector: VideoInspector,
        places: Mapping[Destination, Insights],
    ) -> None:
        self._files = files
        self._job_store = job_store
        self._clock = clock
        self._inspector = inspector
        self._places = places

    def run(self, video_id: str | None) -> RunOutcome:
        """Read, show and keep. `video_id` is None for every reel."""
        folders, problems = self._folders_asked(video_id)
        reels = self._reels_of(folders, problems)
        if problems:
            return RunOutcome(ExitCode.BRIEF_WRONG, problems_message(problems))
        if not reels:
            return RunOutcome(ExitCode.BUILT_CLEAN, _nothing_exported_message(video_id))
        lengths = self._lengths_of(reels)
        readings, failures = self._read_places(reels)
        now = self._clock.now()
        for reel in reels:
            self._keep(reel, readings, now)
        rows = self._rows_of(reels, readings, lengths)
        message = "\n".join([*([format_table(rows)] if rows else []), *failures])
        code = ExitCode.STOPPED_BY_ERROR if failures else ExitCode.BUILT_CLEAN
        return RunOutcome(code, message)

    # --- the files ---

    def _folders_asked(self, video_id: str | None) -> tuple[list[Path], list[str]]:
        folders = self._files.list_video_folders()
        if video_id is None:
            return folders, []
        chosen = [folder for folder in folders if folder.name == video_id]
        return chosen, ([] if chosen else [no_video_folder_message(video_id)])

    def _reels_of(self, folders: list[Path], problems: list[str]) -> list[_Reel]:
        reels: list[_Reel] = []
        for folder in folders:
            records = self._records_of(folder, problems)
            kept = self._kept_of(folder, problems)
            if records:
                wanted = self._wanted_ids(folder, records, problems)
                reels.append(_Reel(folder, records, kept, wanted))
        return reels

    def _records_of(self, folder: Path, problems: list[str]) -> list[ExportRecord]:
        records = read_export_records(self._files, folder)
        if records is None:
            problems.append(unreadable_message(folder, EXPORTS_FILE))
            return []
        return records

    def _kept_of(self, folder: Path, problems: list[str]) -> list[InsightEntry]:
        kept = read_insight_entries(self._files, folder)
        if kept is None:
            problems.append(unreadable_message(folder, INSIGHTS_FILE))
            return []
        return kept

    def _wanted_ids(
        self, folder: Path, records: list[ExportRecord], problems: list[str]
    ) -> dict[Destination, str]:
        """The channel or Page id the reel's page names for each place it was sent to."""
        try:
            job = self._job_store.load(folder)
        except UnknownError as error:
            problems.append(f"{folder.name}: its job cannot be read ({error}): fix or remove it")
            return {}
        if job is None:
            problems.append(f"{folder.name} has no job, so its page is not known: run `reel make`")
            return {}
        try:
            profile = load_profile_named_by_brief(job.brief, self._files)
        except BriefWrongError as error:
            problems.extend(error.problems)
            return {}
        export = profile.settings.export
        if export is None:
            problems.append(
                f"the page '{profile.name}' has no [export] part in its settings.toml, "
                "so its numbers cannot be read: add one"
            )
            return {}
        wanted: dict[Destination, str] = {}
        for place in sorted({record.destination for record in records}):
            wanted[place] = export.channel_id_for(place)
            if not wanted[place]:
                problems.append(
                    f"the page '{profile.name}' names no {place.value} id in [export]: "
                    f"run `reel connect --{place.value}` first and paste the id it prints"
                )
        return wanted

    def _lengths_of(self, reels: list[_Reel]) -> dict[Path, float]:
        """Measure each recorded build once, before any place is asked.

        A build file that is gone is left out (its share is missing). An error of the video
        inspector goes up from here, so nothing is asked and nothing is written.
        """
        lengths: dict[Path, float] = {}
        for reel in reels:
            for record in reel.records:
                if record.build is None:
                    continue  # a found record has no known build, so its share is missing
                build = reel.folder / record.build
                if build not in lengths and self._files.file_exists(build):
                    lengths[build] = self._inspector.measure(build).seconds
        return lengths

    # --- the places, each alone ---

    def _read_places(
        self, reels: list[_Reel]
    ) -> tuple[dict[Destination, Mapping[str, VideoReading]], list[str]]:
        readings: dict[Destination, Mapping[str, VideoReading]] = {}
        failures: list[str] = []
        for place in Destination:
            ids = _ids_sent_to(place, reels)
            if not ids:
                continue
            try:
                readings[place] = self._read_place(place, reels, ids)
            except ReelfactoryError as error:
                failures.append(f"{place.value}: not read: {words_of(error)}")
        return readings, failures

    def _read_place(
        self, place: Destination, reels: list[_Reel], ids: list[str]
    ) -> Mapping[str, VideoReading]:
        asked = self._places[place]
        wanted = {reel.wanted[place] for reel in reels if place in reel.wanted}
        check_logged_in(asked, place, wanted)
        return read_every_answer(asked, place, ids)

    # --- keeping ---

    def _keep(
        self, reel: _Reel, readings: dict[Destination, Mapping[str, VideoReading]], now: datetime
    ) -> None:
        """Write `insights.json` when this run changed it; a place that failed changes nothing."""
        keep_readings(self._files, reel.folder, reel.kept, reel.records, readings, now)

    # --- the rows ---

    def _rows_of(
        self,
        reels: list[_Reel],
        readings: dict[Destination, Mapping[str, VideoReading]],
        lengths: dict[Path, float],
    ) -> list[InsightRow]:
        rows: list[InsightRow] = []
        for reel in reels:
            for record in reel.records:
                reading = _reading_of(record, readings)
                if reading is None:
                    continue
                build = None if record.build is None else reel.folder / record.build
                share = _share_of(
                    lengths.get(build) if build is not None else None, reading.numbers
                )
                rows.append(
                    InsightRow(
                        reel.folder.name, record.destination, reading.state, reading.numbers, share
                    )
                )
        return rows


def check_logged_in(asked: Insights, place: Destination, wanted_ids: Iterable[str]) -> None:
    """Ask who is logged in at a place and require the id every page names for it.

    Shared by `reel insights` and `reel sync`, so both refuse a login that is another channel's.
    Raises ToolNotReadyError (no login) or BriefWrongError (the wrong account).
    """
    account = asked.who_is_logged_in()
    for wanted in sorted(set(wanted_ids)):
        if account.id != wanted:
            raise BriefWrongError([wrong_account_message(place, account, wanted)])


def read_every_answer(
    asked: Insights, place: Destination, ids: list[str]
) -> Mapping[str, VideoReading]:
    """Ask for the numbers of all `ids` at once and refuse an answer that leaves one out."""
    answers = asked.read_numbers(ids)
    unanswered = [video_id for video_id in ids if video_id not in answers]
    if unanswered:
        raise UnknownError(f"{place.value} gave no answer for {', '.join(unanswered)}")
    return answers


def keep_readings(
    files: ProjectFiles,
    folder: Path,
    kept: list[InsightEntry],
    records: list[ExportRecord],
    readings: Mapping[Destination, Mapping[str, VideoReading]],
    now: datetime,
) -> None:
    """Put today's numbers of each record into `insights.json`, only when that changes the file.

    A record whose place is not in `readings` (it failed or was not asked) changes nothing.
    """
    entries = list(kept)
    for record in records:
        reading = _reading_of(record, readings)
        if reading is not None:
            entries = _with_reading(entries, record, reading, now)
    entries.sort(key=lambda entry: (entry.day, entry.place.value, entry.video_id))
    if entries != kept:
        text = INSIGHT_ENTRIES.dump_json(entries, indent=2).decode() + "\n"
        files.write_text(folder, folder / INSIGHTS_FILE, text)


def _share_of(reel_seconds: float | None, numbers: VideoNumbers) -> int | None:
    """The share of the reel, or None when the average or the recorded build is missing."""
    average = numbers.average_watch_seconds
    if average is None or reel_seconds is None:
        return None
    return share_of_reel(average, reel_seconds)


def _reading_of(
    record: ExportRecord, readings: Mapping[Destination, Mapping[str, VideoReading]]
) -> VideoReading | None:
    answers = readings.get(record.destination)
    return None if answers is None else answers[record.video_id]


def _with_reading(
    entries: list[InsightEntry], record: ExportRecord, reading: VideoReading, now: datetime
) -> list[InsightEntry]:
    """Today's entry replaces the same place, video and day; a gone YouTube video loses all."""
    place, video_id = record.destination, record.video_id
    if place is Destination.YOUTUBE and reading.state is VideoState.DELETED:
        return [e for e in entries if not (e.place is place and e.video_id == video_id)]
    today = now.astimezone().date()
    others = [
        e for e in entries if not (e.place is place and e.video_id == video_id and e.day == today)
    ]
    entry = InsightEntry(
        place=place,
        video_id=video_id,
        day=today,
        read_at=now,
        state=reading.state,
        numbers=reading.numbers,
    )
    return [*others, entry]


def _ids_sent_to(place: Destination, reels: list[_Reel]) -> list[str]:
    """Each id once, in the order the records give them."""
    ids: dict[str, None] = {}
    for reel in reels:
        for record in reel.records:
            if record.destination is place:
                ids[record.video_id] = None
    return list(ids)


def unreadable_message(folder: Path, file_name: str) -> str:
    """Only `fix it`: both files are records that cannot be made again, so none is to be deleted."""
    return f"{folder.name}/{file_name} cannot be read: fix it"


def problems_message(problems: list[str]) -> str:
    """The exit 2 message: every problem, and the word that nothing was asked."""
    return "Nothing was asked. Fix these first:\n" + "\n".join(f"- {p}" for p in problems)


def stopped_outcome(error: ReelfactoryError) -> RunOutcome:
    """Something other than a wrong file stopped the run before anything was read (exit 3)."""
    return RunOutcome(ExitCode.STOPPED_BY_ERROR, f"Insights stopped: {words_of(error)}")


def _nothing_exported_message(video_id: str | None) -> str:
    if video_id is None:
        return "Nothing was exported yet: there is nothing to read."
    return f"{video_id} was not exported yet: there is nothing to read."
