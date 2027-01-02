"""The top of a reel's detail page, worked out from its files and its page (B138, B140).

It only reads: the job, `brief.md`, the page's profile, `post.toml`, `exports.json` and the clock.
It decides everything the page says, so the template decides nothing: states, counts, the voice,
the sentence on where the reel is, and the next step. A file that cannot be read is told in the
value and hides nothing else; only a broken `job.json` stops, as an error the command reports.
"""

from pathlib import Path

from reelfactory.application.brief_reader import read_brief
from reelfactory.application.export import (
    find_video_folder,
    no_video_folder_message,
    read_export_records,
)
from reelfactory.application.insights import read_insight_entries
from reelfactory.application.local_time import LOCAL_TIME_FORM
from reelfactory.application.post_reader import read_post_file
from reelfactory.application.profile_loader import load_profile_named_by_brief
from reelfactory.application.reel_detail_tabs import build_tabs
from reelfactory.application.reel_facts import (
    EXPORT_FLAG_ORDER,
    ReelFacts,
    check_command,
    export_command,
    insights_command,
    make_command,
    video_older_than_voice,
)
from reelfactory.application.status import asks_for, stations_done
from reelfactory.application.voice_take import is_cut_from_take
from reelfactory.domain.brief import Brief
from reelfactory.domain.errors import BriefWrongError
from reelfactory.domain.export import ExportRecord
from reelfactory.domain.insights import InsightEntry
from reelfactory.domain.job import Job, Station
from reelfactory.domain.profile import ExportSettings, Profile
from reelfactory.domain.project_layout import BRIEF_FILE, EXPORTS_FILE, INSIGHTS_FILE, POST_FILE
from reelfactory.domain.reel_detail import (
    NextStep,
    ReelDetail,
    StepKind,
    StepName,
    StepState,
    VoiceLabel,
)
from reelfactory.ports.clock import Clock
from reelfactory.ports.job_store import JobStore
from reelfactory.ports.project_files import ProjectFiles

# The stations each step of the line covers (D2). Script, Post and Sent have their own rules.
STEP_STATIONS = {
    StepName.PICTURES: (Station.PICTURES, Station.CHANGES, Station.MOTION),
    StepName.VOICE: (Station.VOICE,),
    StepName.VIDEO: (Station.RENDER, Station.CHECK),
    StepName.REVIEW: (Station.REVIEW,),
}


def collect_reel_detail(
    video_id: str, files: ProjectFiles, job_store: JobStore, clock: Clock
) -> ReelDetail:
    """Gather the top of the page for one reel.

    Raises BriefWrongError when there is no such video folder, and the job store's UnknownError
    when `job.json` cannot be read: nothing true can be said about the reel then.
    """
    folder = _folder_of(video_id, files)
    facts, script_problems, profile_problems = _read_with_problems(
        folder, job_store.load(folder), files
    )
    steps = _steps(facts)
    now = clock.now()
    tabs = build_tabs(facts, files, now)
    return ReelDetail(
        video_id=video_id,
        title=_title_of(facts),
        language=None if facts.profile is None else facts.profile.settings.language,
        voice=voice_label_of(facts),
        steps=steps,
        where=_where(facts, steps),
        next_step=next_step_of(facts, files),
        written_at=now.astimezone().strftime(LOCAL_TIME_FORM),
        script_problems=tuple(script_problems),
        profile_problems=tuple(profile_problems),
        post_problems=tuple(_post_tab_problems(facts)),
        overview=tabs.overview,
        storyboard=tabs.storyboard,
        script=tabs.script,
        video_tab=tabs.video,
        review=tabs.review,
        post=tabs.post,
    )


# --- reading the files ---


def read_reel_facts(folder: Path, job: Job | None, files: ProjectFiles) -> ReelFacts:
    """Read everything the rules need from one folder, as the detail page and the list both do.

    The job is given, not loaded, so the list can tell a broken `job.json` from a reel never
    built. A file that cannot be read is told inside the facts and hides nothing else.
    """
    return _read_with_problems(folder, job, files)[0]


def _read_with_problems(
    folder: Path, job: Job | None, files: ProjectFiles
) -> tuple[ReelFacts, list[str], list[str]]:
    """The facts, and the words on why `brief.md` or the profile could not be read."""
    current, script_problems = _brief_now(folder, files)
    named_by = current if job is None else job.brief
    profile, profile_problems = _profile_of(named_by, files)
    post, post_problems = read_post_file(files, folder)
    records, records_problem = _sends_of(folder, files)
    insights, insights_problem = _insights_of(folder, files)
    facts = ReelFacts(
        folder,
        job,
        current,
        profile,
        post,
        tuple(post_problems),
        records,
        records_problem,
        insights,
        insights_problem,
    )
    return facts, script_problems, profile_problems


def _folder_of(video_id: str, files: ProjectFiles) -> Path:
    folder = find_video_folder(files, video_id)
    if folder is None:
        raise BriefWrongError([no_video_folder_message(video_id)])
    return folder


def _brief_now(folder: Path, files: ProjectFiles) -> tuple[Brief | None, list[str]]:
    """The brief as `brief.md` says now, or why it cannot be read."""
    try:
        return read_brief(files.read_brief(folder / BRIEF_FILE)), []
    except BriefWrongError as error:
        return None, [f"{BRIEF_FILE}: {problem}" for problem in error.problems]


def _profile_of(brief: Brief | None, files: ProjectFiles) -> tuple[Profile | None, list[str]]:
    if brief is None:
        return None, []
    try:
        return load_profile_named_by_brief(brief, files), []
    except BriefWrongError as error:
        return None, list(error.problems)


def _sends_of(folder: Path, files: ProjectFiles) -> tuple[tuple[ExportRecord, ...], str | None]:
    """Every send in `exports.json`, or why the file cannot be used."""
    records = read_export_records(files, folder)
    if records is None:
        return (), f"{EXPORTS_FILE} cannot be read as the list of sends: fix it"
    return tuple(records), None


def _insights_of(folder: Path, files: ProjectFiles) -> tuple[tuple[InsightEntry, ...], str | None]:
    """The numbers kept in `insights.json`, or why the file cannot be used."""
    entries = read_insight_entries(files, folder)
    if entries is None:
        return (), f"{INSIGHTS_FILE} cannot be read as the numbers kept: fix it"
    return tuple(entries), None


def _post_tab_problems(facts: ReelFacts) -> list[str]:
    problems = list(facts.post_problems)
    for problem in (facts.records_problem, facts.insights_problem):
        if problem is not None:
            problems.append(problem)
    return problems


# --- the line of steps ---


def _steps(facts: ReelFacts) -> tuple[StepState, ...]:
    return (
        _script_step(facts),
        station_step(facts, StepName.PICTURES),
        station_step(facts, StepName.VOICE),
        station_step(facts, StepName.VIDEO),
        _review_step(facts),
        _post_step(facts),
        _sent_step(facts),
    )


def _script_step(facts: ReelFacts) -> StepState:
    if facts.job is None:
        return StepState(step=StepName.SCRIPT, kind=StepKind.NOT_RUN)
    warnings = len(facts.job.warnings)
    if facts.out_of_date:
        return StepState(step=StepName.SCRIPT, kind=StepKind.OUT_OF_DATE, count=warnings)
    return StepState(step=StepName.SCRIPT, kind=_done_kind(warnings), count=warnings)


def station_step(facts: ReelFacts, step: StepName) -> StepState:
    """Done when `reel status` lists every station the step needs; half made is not run yet."""
    job = facts.job
    if job is None:
        return StepState(step=step, kind=StepKind.NOT_RUN)
    stations = STEP_STATIONS[step]
    done = stations_done(job)
    needed = [
        station
        for station in stations
        if any(asks_for(scene, station) for scene in job.brief.scenes)
    ]
    if not all(station in done for station in needed):
        return StepState(step=step, kind=StepKind.NOT_RUN)
    flags = len(job.flags_from(stations))
    if step is StepName.VIDEO and video_older_than_voice(facts):
        return StepState(step=step, kind=StepKind.OUT_OF_DATE, count=flags)
    return StepState(step=step, kind=_done_kind(flags), count=flags)


def _review_step(facts: ReelFacts) -> StepState:
    if facts.profile is None:
        return StepState(step=StepName.REVIEW, kind=StepKind.NOT_NEEDED)
    return station_step(facts, StepName.REVIEW)


def _post_step(facts: ReelFacts) -> StepState:
    if facts.export is None:
        return StepState(step=StepName.POST, kind=StepKind.NOT_NEEDED)
    kind = StepKind.DONE if facts.post_written else StepKind.NOT_RUN
    return StepState(step=StepName.POST, kind=kind)


def _sent_step(facts: ReelFacts) -> StepState:
    if facts.export is None:
        return StepState(step=StepName.SENT, kind=StepKind.NOT_NEEDED)
    kind = StepKind.DONE if facts.sent else StepKind.NOT_RUN
    return StepState(step=StepName.SENT, kind=kind)


def _done_kind(flags: int) -> StepKind:
    return StepKind.DONE_WITH_FLAGS if flags else StepKind.DONE


# --- the voice ---


def voice_label_of(facts: ReelFacts) -> VoiceLabel | None:
    """D6: only scenes with a voice record count; a page without a take has no label."""
    if facts.job is None or facts.voice_take is None:
        return None
    voices = [facts.job.record_for(scene.number, Station.VOICE) for scene in facts.job.brief.scenes]
    made = [voice for voice in voices if voice is not None]
    if any(not is_cut_from_take(voice) for voice in made):
        return VoiceLabel.DRAFT
    if made and len(made) == len(voices):
        return VoiceLabel.REAL_TAKE
    return None


# --- the words ---


def _title_of(facts: ReelFacts) -> str:
    """The title the last build used, else the one `brief.md` says now, else none."""
    brief = facts.current if facts.job is None else facts.job.brief
    return "" if brief is None else brief.title


def _where(facts: ReelFacts, steps: tuple[StepState, ...]) -> str:
    """One sentence on where the reel is. It never guesses why a run stopped (point 8)."""
    if facts.job is None:
        return "Never built: nothing has been made yet."
    if not facts.finished:
        return f"Not finished: it stopped after {_last_done(steps)}. No reason is saved."
    if facts.profile_unreadable:
        return "Built, but the page's profile cannot be read: what is left cannot be told."
    if video_older_than_voice(facts):
        return "Finished, but the video was made from an older voice."
    if facts.out_of_date:
        return "Finished, but the brief has changed since this build."
    if voice_label_of(facts) is VoiceLabel.DRAFT:
        return "Finished with a draft voice: it must never be posted."
    if facts.export is None:
        return "Finished."
    if facts.sent:
        places = ", ".join(record.destination.display_name for record in facts.sent)
        return f"Finished and sent to {places}."
    return "Finished and not sent yet."


def _last_done(steps: tuple[StepState, ...]) -> str:
    """The last of the making steps (Script to Review) that is done, in words."""
    making = (StepName.SCRIPT, StepName.PICTURES, StepName.VOICE, StepName.VIDEO, StepName.REVIEW)
    done = [
        state.step.value
        for state in steps
        if state.step in making
        and state.kind in (StepKind.DONE, StepKind.DONE_WITH_FLAGS, StepKind.OUT_OF_DATE)
    ]
    return f"the {done[-1]}" if done else "the start"


# --- the next step ---


def next_step_of(facts: ReelFacts, files: ProjectFiles) -> NextStep:
    """D7 and point 4: the first that fits."""
    make = make_command(facts)
    if facts.profile_unreadable:
        check = check_command(facts)
        return NextStep(sentence="Fix the page's profile: it cannot be read.", command=check)
    if facts.job is None or not facts.finished:
        return NextStep(sentence="Make the reel.", command=make)
    if video_older_than_voice(facts):
        sentence = "Make the reel again: the video was made from an older voice."
        return NextStep(sentence=sentence, command=make)
    if facts.out_of_date:
        return NextStep(sentence="Make the reel again: the brief has changed.", command=make)
    take = facts.voice_take
    if take is not None and voice_label_of(facts) is VoiceLabel.DRAFT:
        return _draft_voice_step(facts, take.file, files, make)
    if facts.export is None:
        return NextStep(sentence="Nothing left: the reel is finished.")
    if facts.post_problems:
        check = check_command(facts)
        return NextStep(sentence=f"Fix {POST_FILE}: it cannot be read.", command=check)
    if not facts.post_written:
        return NextStep(sentence=f"Write {POST_FILE}, the text that goes with the reel.")
    return _sending_step(facts, facts.export)


def _draft_voice_step(facts: ReelFacts, take_file: str, files: ProjectFiles, make: str) -> NextStep:
    if files.file_exists(facts.folder / take_file):
        sentence = f"The voice take {take_file} is there: make the reel again to cut it."
    else:
        sentence = f"Save the voice take as {take_file}, then make the reel again."
    return NextStep(sentence=sentence, command=make)


def _sending_step(facts: ReelFacts, export: ExportSettings) -> NextStep:
    if facts.records_problem is not None:
        return NextStep(sentence=f"Fix {EXPORTS_FILE}: it cannot be read.")
    command = export_command(facts, export)
    if command is not None:
        return NextStep(sentence="Send it as a draft.", command=command)
    if not any(export.channel_id_for(place) for place in EXPORT_FLAG_ORDER):
        return NextStep(sentence="The page names no channel in [export]: it cannot be sent.")
    return NextStep(sentence="See how it does.", command=insights_command(facts))
