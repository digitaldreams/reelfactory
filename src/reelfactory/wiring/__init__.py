"""The wiring: the only code that creates concrete adapters and joins the parts into a run.

It gives the CLI plain functions (`make_video`, `check_brief`, `check_tools`, `show_status`,
`clean_up`, `show_script`, `export_video`, `read_insights`, `sync_channels`,
`show_reel_list`, `show_reel_detail`, `connect_login`). Each returns the outcome to print and
the exit code, and prints nothing itself.
What an error means is the manager's decision:
the wiring only hands it the setup and the pipeline to run.
"""

from dataclasses import dataclass, replace
from pathlib import Path

from reelfactory.adapters.local_disk import LocalDiskJobStore, LocalDiskProjectFiles
from reelfactory.adapters.system import SystemClock
from reelfactory.adapters.terminal import TerminalProgress
from reelfactory.application.brief_reader import read_brief
from reelfactory.application.changes import ChangesStation
from reelfactory.application.check import CheckStation
from reelfactory.application.clean import clean_videos
from reelfactory.application.manager import check_tools_ready, run_managed, run_setup
from reelfactory.application.motion import MotionStation
from reelfactory.application.outcome import Ending, RunOutcome, full_run_ending
from reelfactory.application.pictures import PicturesStation
from reelfactory.application.pictures_only import PICTURES_ONLY_STATIONS, pictures_only_ending
from reelfactory.application.pipeline import run_pipeline
from reelfactory.application.profile_loader import load_profile_named_by_brief
from reelfactory.application.render import RenderStation
from reelfactory.application.report import ReportStation
from reelfactory.application.review import ReviewStation
from reelfactory.application.station import StationRunner
from reelfactory.application.status import describe_videos
from reelfactory.application.validate import ValidateStation, check_outcome, validate_for_check
from reelfactory.application.voice import VoiceStation
from reelfactory.application.voice_script import write_voice_script
from reelfactory.application.voice_take import VoiceTakeStation
from reelfactory.domain.brief import Brief
from reelfactory.domain.exit_codes import ExitCode
from reelfactory.domain.job import Job
from reelfactory.domain.profile import Profile, ToolPort
from reelfactory.domain.project_layout import BriefPlace, locate_brief
from reelfactory.domain.validation import ValidationWarning
from reelfactory.ports.clock import Clock
from reelfactory.ports.job_store import JobStore
from reelfactory.ports.notifier import Notifier
from reelfactory.ports.progress import Progress
from reelfactory.ports.project_files import ProjectFiles
from reelfactory.ports.tool import Tool
from reelfactory.wiring.adapters import (
    SECRET_NAMES,
    Tools,
    build_picture_inspector,
    build_renderer,
    build_script_tools,
    build_take_cutter,
    build_tools,
    check_choices,
)
from reelfactory.wiring.connecting import connect_login as connect_login  # the CLI's entry
from reelfactory.wiring.detail import show_reel_detail as show_reel_detail  # the CLI's entry
from reelfactory.wiring.exporting import export_video as export_video  # the CLI's entry
from reelfactory.wiring.insights import read_insights as read_insights  # the CLI's entry
from reelfactory.wiring.secrets import read_secrets
from reelfactory.wiring.syncing import show_reel_list as show_reel_list  # the CLI's entry
from reelfactory.wiring.syncing import sync_channels as sync_channels  # the CLI's entry

# The take cutter is not a profile port; `reel doctor` names it by this.
VOICE_TAKE_NAME = "voice_take"


@dataclass(frozen=True)
class OpenProject:
    """A brief read once from disk, with the profile it names: what both commands start from."""

    place: BriefPlace
    files: ProjectFiles
    brief_text: str
    brief: Brief
    profile: Profile


@dataclass(frozen=True)
class PreparedRun:
    """Everything `reel make` needs, built by the setup step before the manager starts."""

    project: OpenProject
    job_store: JobStore
    clock: Clock
    notifier: Notifier
    progress: Progress
    stations: list[StationRunner]
    tools: dict[str, Tool]
    voice_warning: str | None = None  # the voice take is missing, so the page's own voice speaks

    def only_pictures(self) -> PreparedRun:
        """The same run with only Validate, Pictures and Changes, and only their tools asked.

        The notifier is asked too: the run still tells the owner how it ended. A tool of a
        station left out (the voice take, the finisher, the art reviewer) is not asked, so it
        cannot stop a run that never uses it (B111).
        """
        kept = [station for station in self.stations if station.name in PICTURES_ONLY_STATIONS]
        used = [tool for station in kept for tool in station.tools_used]
        asked = {
            name: tool
            for name, tool in self.tools.items()
            if tool is self.notifier or any(tool is user for user in used)
        }
        return replace(self, stations=kept, tools=asked)

    def run_once(self) -> Job:
        """One run of the pipeline; the manager may call it again after a temporary error.

        Every call uses the brief text read at the start, so a retry is the same run (B92).
        """
        return run_pipeline(
            self.project.brief_text,
            self.project.place.video_folder,
            self.job_store,
            self.stations,
            self.clock,
            self.progress,
        )


def make_video(brief_path: Path, pictures_only: bool = False) -> RunOutcome:
    """Build the video of this brief through the manager, and say how it ended (B83).

    With `pictures_only` only the pictures are painted and the job is saved (B111): the same
    manager, waiting and notifying, with fewer stations and another ending.
    """
    prepared = run_setup(lambda: prepare_run(brief_path))
    if isinstance(prepared, RunOutcome):
        return prepared
    ending = full_run_ending(prepared.project.place.video_folder)
    if pictures_only:
        prepared = prepared.only_pictures()
        ending = _pictures_only_ending_of(prepared, brief_path)
    readiness = run_setup(lambda: check_tools_ready(prepared.tools))
    if readiness.exit_code is not ExitCode.BUILT_CLEAN:
        return readiness  # a tool is not ready: nothing is made, no job is saved
    if prepared.voice_warning is not None and not pictures_only:
        prepared.progress.say(prepared.voice_warning)
    return run_managed(
        prepared.run_once,
        prepared.project.profile.settings.waiting,
        prepared.clock,
        prepared.notifier,
        prepared.project.files,
        prepared.project.place.video_folder,
        prepared.progress,
        ending,
    )


def _pictures_only_ending_of(prepared: PreparedRun, brief_path: Path) -> Ending:
    folder = prepared.project.place.video_folder
    take = prepared.project.profile.settings.voice_take
    return pictures_only_ending(
        brief_path,
        folder,
        None if take is None else folder / take.file,
        prepared.project.files,
    )


def check_tools(brief_path: Path) -> RunOutcome:
    """`reel doctor`: build the profile's tools and ask each one if it is ready (B95).

    The exit code 0 means "all ready"; 3 means at least one tool is not ready. No work is done.
    """
    prepared = run_setup(lambda: prepare_run(brief_path))
    if isinstance(prepared, RunOutcome):
        return prepared
    return run_setup(lambda: check_tools_ready(prepared.tools))


def show_status(project_folder: Path) -> RunOutcome:
    """`reel status`: where each video's saved job is, for the project in this folder."""
    text = run_setup(
        lambda: describe_videos(
            LocalDiskProjectFiles(project_folder.resolve()), LocalDiskJobStore()
        )
    )
    if isinstance(text, RunOutcome):
        return text
    return RunOutcome(ExitCode.BUILT_CLEAN, text)


def clean_up(project_folder: Path, delete: bool) -> RunOutcome:
    """`reel clean`: free the work folders of finished videos, or only say what could be freed."""
    text = run_setup(
        lambda: clean_videos(
            LocalDiskProjectFiles(project_folder.resolve()),
            LocalDiskJobStore(),
            SystemClock().now().astimezone(),  # this Mac's time zone: "today" is the human's day
            delete,
        )
    )
    if isinstance(text, RunOutcome):
        return text
    return RunOutcome(ExitCode.BUILT_CLEAN, text)


def check_brief(brief_path: Path) -> RunOutcome:
    """Intake, the profile's choices and validate only, so it is fast (B06).

    Only the renderer is built, to ask it two things about the text: which characters the font
    cannot draw (B05, decision 54) and which words are wider than a line (B60, decision 96).
    Nothing is checked for readiness and nothing is loaded, so a stopped tool never stops
    `reel check`.
    """
    warnings = run_setup(lambda: _warnings_of(brief_path))
    if isinstance(warnings, RunOutcome):
        return warnings
    return check_outcome(warnings)


def show_script(brief_path: Path) -> RunOutcome:
    """`reel script`: the reel's whole spoken text, to paste into a voice website (README 122)."""
    text = run_setup(lambda: _script_of(brief_path))
    if isinstance(text, RunOutcome):
        return text
    return RunOutcome(ExitCode.BUILT_CLEAN, text)


def _script_of(brief_path: Path) -> str:
    project = _open_project(brief_path)
    text_normalizer, speech_synthesizer = build_script_tools(project.profile)
    line_break = project.profile.settings.voice_script.line_break
    return write_voice_script(project.brief, text_normalizer, speech_synthesizer, line_break)


def _open_project(brief_path: Path) -> OpenProject:
    """Read the brief once and load the profile it names."""
    place = locate_brief(brief_path.resolve())
    files = LocalDiskProjectFiles(place.root)
    brief_text = files.read_brief(place.brief_path)
    brief = read_brief(brief_text)
    return OpenProject(place, files, brief_text, brief, load_profile_named_by_brief(brief, files))


def _warnings_of(brief_path: Path) -> tuple[ValidationWarning, ...]:
    project = _open_project(brief_path)
    check_choices(project.profile)
    renderer = build_renderer(project.profile)
    return validate_for_check(
        project.brief, project.profile, project.place.video_folder, project.files, renderer
    )


def prepare_run(brief_path: Path) -> PreparedRun:
    """Read the brief, load the profile, build the adapters and the stations (public for tests)."""
    project = _open_project(brief_path)
    profile = project.profile
    files = project.files
    tools = build_tools(profile, read_secrets(project.place.root, SECRET_NAMES))
    clock = SystemClock()
    progress = TerminalProgress(clock)  # fixed, not a profile choice, like the clock
    folder = project.place.video_folder
    missing_take = _missing_take_to_speak_for(profile, folder, files)
    voice_station, tools_by_port = _voice_of(
        profile, tools, folder, files, speaks=missing_take is not None
    )
    stations: list[StationRunner] = [
        ValidateStation(profile, folder, files, tools.renderer),
        PicturesStation(
            tools.image_generator,
            tools.vision_model,
            build_picture_inspector(profile),
            profile,
            folder,
            files,
            progress,
        ),
        *_changes_of(profile, tools, folder, files, progress),
        voice_station,
        MotionStation(tools.motion_generator, profile, folder),
        RenderStation(tools.renderer, tools.video_finisher, profile, folder, files),
        CheckStation(
            tools.video_inspector, tools.renderer, tools.vision_model, profile, folder, files
        ),
        ReviewStation(
            tools.video_inspector, tools.renderer, tools.art_reviewer, profile, folder, files
        ),
        ReportStation(folder, files, clock),
    ]
    return PreparedRun(
        project,
        LocalDiskJobStore(),
        clock,
        tools.notifier,
        progress,
        stations,
        tools_by_port,
        None if missing_take is None else _voice_warning(profile, missing_take),
    )


def _changes_of(
    profile: Profile, tools: Tools, folder: Path, files: ProjectFiles, progress: Progress
) -> list[StationRunner]:
    """The Changes station, or none: Validate refuses a Change on a page without a changer (134)."""
    if tools.picture_changer is None:
        return []
    inspector = build_picture_inspector(profile)
    return [
        ChangesStation(
            tools.picture_changer, tools.vision_model, inspector, profile, folder, files, progress
        )
    ]


def _missing_take_to_speak_for(profile: Profile, folder: Path, files: ProjectFiles) -> Path | None:
    """Where the missing take should be, when the page says to speak without it (README 143)."""
    take = profile.settings.voice_take
    if take is None or take.when_missing == "stop" or files.file_exists(folder / take.file):
        return None
    return folder / take.file


def _voice_warning(profile: Profile, missing_take: Path) -> str:
    voice = profile.settings.adapters[ToolPort.SPEECH_SYNTHESIZER].use
    return f"WARNING: there is no voice take at {missing_take}, so '{voice}' speaks the lines"


def _voice_of(
    profile: Profile, tools: Tools, folder: Path, files: ProjectFiles, *, speaks: bool
) -> tuple[StationRunner, dict[str, Tool]]:
    """The station that makes the voice, and every tool the run needs ready.

    A page with a `[voice_take]` cuts its lines out of a supplied file (README 123). Its voice
    adapter only writes the text of `reel script`, so it need not be ready and is never spoken to.
    With `speaks` the take is missing and the page's own voice speaks instead (README 143).
    """
    by_port = tools.by_port()
    take = profile.settings.voice_take
    if take is None or speaks:
        station = VoiceStation(
            tools.text_normalizer,
            tools.speech_synthesizer,
            tools.aligner,
            profile,
            folder,
            files,
        )
        return station, by_port
    cutter = build_take_cutter(profile, folder / take.file)
    del by_port[ToolPort.SPEECH_SYNTHESIZER.value]
    by_port[VOICE_TAKE_NAME] = cutter
    return (
        VoiceTakeStation(
            tools.text_normalizer, cutter, tools.aligner, profile, take, folder, files
        ),
        by_port,
    )
