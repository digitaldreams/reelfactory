"""A small shared setup for the tests: the fakes, a profile, every station and the pipeline run.

Fakes write real files under `tmp_path`, so the asset lookup is the real disk one.
Tests import this module by its plain name: pytest puts the test folder on the path.
"""

from datetime import UTC, datetime
from pathlib import Path

from reelfactory.adapters.fakes import (
    FakeAligner,
    FakeArtReviewer,
    FakeClock,
    FakeImageGenerator,
    FakeJobStore,
    FakeMotionGenerator,
    FakePictureChanger,
    FakePictureInspector,
    FakeProgress,
    FakeRenderer,
    FakeSpeechSynthesizer,
    FakeTextNormalizer,
    FakeVideoFinisher,
    FakeVideoInspector,
    FakeVisionModel,
)
from reelfactory.adapters.fakes.fake_tool import Call, FakeTool
from reelfactory.adapters.local_disk.project_files import LocalDiskProjectFiles
from reelfactory.application.brief_reader import read_brief
from reelfactory.application.changes import ChangesStation
from reelfactory.application.check import CheckStation
from reelfactory.application.motion import MotionStation
from reelfactory.application.pictures import PicturesStation
from reelfactory.application.pipeline import run_pipeline
from reelfactory.application.profile_loader import load_profile
from reelfactory.application.render import RenderStation
from reelfactory.application.report import ReportStation
from reelfactory.application.review import ReviewStation
from reelfactory.application.station import StationRunner
from reelfactory.application.validate import ValidateStation
from reelfactory.application.voice import VoiceStation
from reelfactory.domain.job import Job
from reelfactory.domain.profile import PROFILE_FILES, Profile
from reelfactory.ports.job_store import JobStore

RUN_START = datetime(2026, 12, 8, 9, 0, tzinfo=UTC)
SAMPLE = Path(__file__).parents[1] / "profiles" / "sample"


def sample_profile() -> Profile:
    """The sample profile, loaded from its files on disk."""
    texts = {path: (SAMPLE / path).read_text() for path in PROFILE_FILES}
    return load_profile("sample", texts)


# The hook (scene 1) is painted in every option (B12), so it is the profile's option count.
HOOK_PAINTS = sample_profile().settings.pictures.options
FRONT = '+++\nschema = 1\nid = "demo"\nprofile = "sample"\ntitle = "T"\n+++\n\n'


FACTS = (
    "## Facts and sources\n| Claim | Source | Sure? |\n|---|---|---|\n"
    "| Coffee grows in hills. | https://example.com/coffee | yes |\n"
)


def brief_text_of(*scenes: str) -> str:
    """Brief text whose scenes are given as `Line | Picture | Motion` (motion optional)."""
    text = FRONT
    for number, scene in enumerate(scenes, start=1):
        line, picture, *motion = (part.strip() for part in scene.split("|"))
        text += f"## Scene {number}\n- Line: {line}\n- Picture: {picture}\n"
        text += "".join(f"- Motion: {part}\n" for part in motion) + "\n"
    return text + FACTS


def job_of(*scenes: str) -> Job:
    """A job for a brief whose scenes are given as in `brief_text_of`."""
    return Job(brief=read_brief(brief_text_of(*scenes)))


class DiskWithRoom(LocalDiskProjectFiles):
    """The disk adapter with a free space the test sets: plenty by default (T17.2)."""

    def __init__(self, root: Path) -> None:
        super().__init__(root)
        self.free_bytes = 10**15

    def free_space(self) -> int:
        return self.free_bytes


class FactoryLine:
    """The fakes and the stations built from them, all working in one video folder."""

    def __init__(self, root: Path, profile: Profile | None = None) -> None:
        """`profile` is for a second line on the same root: new fakes, the same disk."""
        profile = profile if profile is not None else sample_profile()
        font = root / "shared" / "fonts" / "InterDisplay-Bold.ttf"
        font.parent.mkdir(parents=True, exist_ok=True)
        reference = root / "profiles" / "sample" / "theme" / "reference" / "sample-reference.mp4"
        reference.parent.mkdir(parents=True, exist_ok=True)
        reference.write_bytes(b"reference video")
        font.write_bytes(b"font")  # the station only finds and fingerprints it; nothing draws
        files = DiskWithRoom(root)
        self.files = files
        self.progress = FakeProgress()
        self.profile = profile
        self.job_store: JobStore = FakeJobStore()
        folder = root / "videos" / "demo"
        self.video_folder = folder
        self.painter = FakeImageGenerator()
        self.changer = FakePictureChanger()
        self.picture_inspector = FakePictureInspector()
        self.synthesizer = FakeSpeechSynthesizer()
        self.animator = FakeMotionGenerator()
        self.renderer = FakeRenderer()
        self.finisher = FakeVideoFinisher()
        self.inspector = FakeVideoInspector()
        self.normalizer = FakeTextNormalizer()
        self.aligner = FakeAligner()
        self.vision = FakeVisionModel()
        self.reviewer = FakeArtReviewer()
        self.tool_fakes: tuple[FakeTool, ...] = (
            self.painter,
            self.changer,
            self.vision,
            self.reviewer,
            self.normalizer,
            self.synthesizer,
            self.aligner,
            self.animator,
            self.renderer,
            self.finisher,
            self.inspector,
        )
        self.pictures = PicturesStation(
            self.painter, self.vision, self.picture_inspector, profile, folder, files, self.progress
        )
        self.changes = ChangesStation(
            self.changer, self.vision, self.picture_inspector, profile, folder, files, self.progress
        )
        self.voice = VoiceStation(
            self.normalizer, self.synthesizer, self.aligner, profile, folder, files
        )
        self.motion = MotionStation(self.animator, profile, folder)
        self.render = RenderStation(self.renderer, self.finisher, profile, folder, files)
        self.check = CheckStation(
            self.inspector, self.renderer, self.vision, profile, folder, files
        )
        self.review = ReviewStation(
            self.inspector, self.renderer, self.reviewer, profile, folder, files
        )
        self.validate = ValidateStation(profile, folder, files, self.renderer)
        self.brief_path = folder / "brief.md"
        self.clock = FakeClock(RUN_START)
        self.report = ReportStation(folder, files, self.clock)

    @property
    def renders(self) -> list[Call]:
        """The renderer's full renders; its sheet calls are counted separately."""
        return [call for call in self.renderer.calls if call.method == "render"]

    def stations(self) -> list[StationRunner]:
        """Every station after Intake, in running order."""
        return [
            self.validate,
            self.pictures,
            self.changes,
            self.voice,
            self.motion,
            self.render,
            self.check,
            self.review,
            self.report,
        ]

    def write_brief(self, *scenes: str) -> None:
        """Write `brief.md` into the video's folder, as the studio would edit it."""
        self.files.write_text(self.video_folder, self.brief_path, brief_text_of(*scenes))

    def run(self, stations: list[StationRunner] | None = None) -> Job:
        """One run of the pipeline over `brief.md`, read at its start, with the same job store."""
        return run_pipeline(
            self.files.read_brief(self.brief_path),
            self.video_folder,
            self.job_store,
            self.stations() if stations is None else stations,
            self.clock,
            self.progress,
        )

    def made_before_motion(self, job: Job) -> Job:
        """Run Pictures, Changes and Voice, as the pipeline does before Motion."""
        return self.voice.run(self.changes.run(self.pictures.run(job)))
