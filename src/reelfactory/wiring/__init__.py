"""The wiring: the only code that creates concrete adapters and joins the parts into a run.

It gives the CLI two plain functions, `make_video` and `check_brief`. Each returns the outcome
to print and the exit code, and prints nothing itself. What an error means is the manager's
decision: the wiring only hands it the setup and the pipeline to run.
"""

from dataclasses import dataclass
from pathlib import Path

from reelfactory.adapters.local_disk import LocalDiskJobStore, LocalDiskProjectFiles
from reelfactory.adapters.system import SystemClock
from reelfactory.application.brief_reader import read_brief
from reelfactory.application.check import CheckStation
from reelfactory.application.manager import run_managed, run_setup
from reelfactory.application.motion import MotionStation
from reelfactory.application.outcome import RunOutcome
from reelfactory.application.pictures import PicturesStation
from reelfactory.application.pipeline import run_pipeline
from reelfactory.application.profile_loader import load_profile_named_by_brief
from reelfactory.application.render import RenderStation
from reelfactory.application.report import ReportStation
from reelfactory.application.review import ReviewStation
from reelfactory.application.station import StationRunner
from reelfactory.application.validate import ValidateStation, check_outcome, run_validate
from reelfactory.application.voice import VoiceStation
from reelfactory.domain.brief import Brief
from reelfactory.domain.job import Job
from reelfactory.domain.profile import Profile
from reelfactory.domain.project_layout import BriefPlace, locate_brief
from reelfactory.domain.validation import ValidationWarning
from reelfactory.ports.clock import Clock
from reelfactory.ports.job_store import JobStore
from reelfactory.ports.notifier import Notifier
from reelfactory.ports.project_files import ProjectFiles
from reelfactory.wiring.adapters import build_tools, check_choices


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
    stations: list[StationRunner]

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
        )


def make_video(brief_path: Path) -> RunOutcome:
    """Build the video of this brief through the manager, and say how it ended (B83)."""
    prepared = run_setup(lambda: prepare_run(brief_path))
    if isinstance(prepared, RunOutcome):
        return prepared
    return run_managed(
        prepared.run_once,
        prepared.project.profile.settings.waiting,
        prepared.clock,
        prepared.notifier,
        prepared.project.files,
        prepared.project.place.video_folder,
    )


def check_brief(brief_path: Path) -> RunOutcome:
    """Intake, the profile's choices and validate only: no tool is built, so it is fast (B06)."""
    warnings = run_setup(lambda: _warnings_of(brief_path))
    if isinstance(warnings, RunOutcome):
        return warnings
    return check_outcome(warnings)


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
    return run_validate(project.brief, project.profile, project.place.video_folder, project.files)


def prepare_run(brief_path: Path) -> PreparedRun:
    """Read the brief, load the profile, build the adapters and the stations (public for tests)."""
    project = _open_project(brief_path)
    profile = project.profile
    files = project.files
    tools = build_tools(profile)
    clock = SystemClock()
    folder = project.place.video_folder
    stations: list[StationRunner] = [
        ValidateStation(profile, folder, files),
        PicturesStation(tools.image_generator, profile, folder, files),
        VoiceStation(
            tools.text_normalizer, tools.speech_synthesizer, tools.aligner, profile, folder
        ),
        MotionStation(tools.motion_generator, profile, folder, files),
        RenderStation(tools.renderer, tools.video_finisher, profile, folder, files),
        CheckStation(),
        ReviewStation(),
        ReportStation(folder, files, clock),
    ]
    return PreparedRun(project, LocalDiskJobStore(), clock, tools.notifier, stations)
