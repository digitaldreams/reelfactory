"""A small shared setup for the station tests: fakes, a profile and the stations before Render.

Fakes write real files under `tmp_path`, so the asset lookup is the real disk one.
Tests import this module by its plain name: pytest puts the test folder on the path.
"""

from pathlib import Path

from reelfactory.adapters.fakes import (
    FakeAligner,
    FakeImageGenerator,
    FakeMotionGenerator,
    FakeRenderer,
    FakeSpeechSynthesizer,
    FakeTextNormalizer,
    FakeVideoFinisher,
)
from reelfactory.adapters.local_disk.project_files import LocalDiskProjectFiles
from reelfactory.application.brief_reader import read_brief
from reelfactory.application.motion import MotionStation
from reelfactory.application.pictures import PicturesStation
from reelfactory.application.profile_loader import load_profile
from reelfactory.application.render import RenderStation
from reelfactory.application.voice import VoiceStation
from reelfactory.domain.job import Job
from reelfactory.domain.profile import PROFILE_FILES

SAMPLE = Path(__file__).parents[2] / "profiles" / "sample"
FRONT = '+++\nschema = 1\nid = "demo"\nprofile = "sample"\ntitle = "T"\n+++\n\n'


def job_of(*scenes: str) -> Job:
    """A job for a brief whose scenes are given as `Line | Picture | Motion` (motion optional)."""
    text = FRONT
    for number, scene in enumerate(scenes, start=1):
        line, picture, *motion = (part.strip() for part in scene.split("|"))
        text += f"## Scene {number}\n- Line: {line}\n- Picture: {picture}\n"
        text += "".join(f"- Motion: {part}\n" for part in motion) + "\n"
    return Job(brief=read_brief(text))


class FactoryLine:
    """The fakes and the stations built from them, all working in one video folder."""

    def __init__(self, root: Path) -> None:
        texts = {path: (SAMPLE / path).read_text() for path in PROFILE_FILES}
        profile = load_profile("sample", texts)
        files = LocalDiskProjectFiles(root)
        folder = root / "videos" / "demo"
        self.video_folder = folder
        self.painter = FakeImageGenerator()
        self.synthesizer = FakeSpeechSynthesizer()
        self.animator = FakeMotionGenerator()
        self.renderer = FakeRenderer()
        self.finisher = FakeVideoFinisher()
        self.pictures = PicturesStation(self.painter, profile, folder, files)
        self.voice = VoiceStation(
            FakeTextNormalizer(), self.synthesizer, FakeAligner(), profile, folder
        )
        self.motion = MotionStation(self.animator, profile, folder, files)
        self.render = RenderStation(self.renderer, self.finisher, profile, folder, files)

    def made_before_motion(self, job: Job) -> Job:
        """Run Pictures and Voice, as the pipeline does before Motion."""
        return self.voice.run(self.pictures.run(job))
