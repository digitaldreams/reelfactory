"""Fake adapters for tests: the same behaviour as the real ones, with nothing real behind them."""

from reelfactory.adapters.fakes.aligner import FakeAligner
from reelfactory.adapters.fakes.art_reviewer import FakeArtReviewer
from reelfactory.adapters.fakes.channel import FakeChannel
from reelfactory.adapters.fakes.clock import FakeClock
from reelfactory.adapters.fakes.image_generator import FakeImageGenerator
from reelfactory.adapters.fakes.insights import FakeInsights
from reelfactory.adapters.fakes.job_store import FakeJobStore
from reelfactory.adapters.fakes.motion_generator import FakeMotionGenerator
from reelfactory.adapters.fakes.notifier import FakeNotifier
from reelfactory.adapters.fakes.picture_changer import FakePictureChanger
from reelfactory.adapters.fakes.picture_inspector import FakePictureInspector
from reelfactory.adapters.fakes.progress import FakeProgress
from reelfactory.adapters.fakes.project_files import FakeProjectFiles
from reelfactory.adapters.fakes.reel_page_drawer import FakeReelPageDrawer
from reelfactory.adapters.fakes.renderer import FakeRenderer
from reelfactory.adapters.fakes.speech_synthesizer import FakeSpeechSynthesizer
from reelfactory.adapters.fakes.take_cutter import FakeTakeCutter
from reelfactory.adapters.fakes.text_normalizer import FakeTextNormalizer
from reelfactory.adapters.fakes.thumbnail_maker import FakeThumbnailMaker
from reelfactory.adapters.fakes.video_finisher import FakeVideoFinisher
from reelfactory.adapters.fakes.video_inspector import FakeVideoInspector
from reelfactory.adapters.fakes.vision_model import FakeVisionModel

__all__ = [
    "FakeAligner",
    "FakeArtReviewer",
    "FakeChannel",
    "FakeClock",
    "FakeImageGenerator",
    "FakeInsights",
    "FakeJobStore",
    "FakeMotionGenerator",
    "FakeNotifier",
    "FakePictureChanger",
    "FakePictureInspector",
    "FakeProgress",
    "FakeProjectFiles",
    "FakeReelPageDrawer",
    "FakeRenderer",
    "FakeSpeechSynthesizer",
    "FakeTakeCutter",
    "FakeTextNormalizer",
    "FakeThumbnailMaker",
    "FakeVideoFinisher",
    "FakeVideoInspector",
    "FakeVisionModel",
]
