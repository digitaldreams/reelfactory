"""Fake adapters for tests: the same behaviour as the real ones, with nothing real behind them."""

from reelfactory.adapters.fakes.aligner import FakeAligner
from reelfactory.adapters.fakes.clock import FakeClock
from reelfactory.adapters.fakes.job_store import FakeJobStore
from reelfactory.adapters.fakes.notifier import FakeNotifier
from reelfactory.adapters.fakes.project_files import FakeProjectFiles
from reelfactory.adapters.fakes.speech_synthesizer import FakeSpeechSynthesizer
from reelfactory.adapters.fakes.text_normalizer import FakeTextNormalizer

__all__ = [
    "FakeAligner",
    "FakeClock",
    "FakeJobStore",
    "FakeNotifier",
    "FakeProjectFiles",
    "FakeSpeechSynthesizer",
    "FakeTextNormalizer",
]
