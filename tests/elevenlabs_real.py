"""The real ElevenLabs voice for the tests marked `real`, built from the coffee-bd profile.

The paid test hears exactly what the page will use: the profile's voice, model, language and
voice settings. Only the key comes from the `.env`, as in the wiring.
"""

from pathlib import Path

from reelfactory.adapters.elevenlabs import ElevenLabsSpeechSynthesizer
from reelfactory.application.profile_loader import load_profile
from reelfactory.domain.profile import PROFILE_FILES
from reelfactory.wiring.adapters import build_tools
from reelfactory.wiring.secrets import read_secrets

KEY_NAME = "ELEVENLABS_API_KEY"
PROJECT = Path(__file__).parents[1]
PAGE = "coffee-bd"


def real_elevenlabs_voice() -> ElevenLabsSpeechSynthesizer:
    folder = PROJECT / "profiles" / PAGE
    files = {path: (folder / path).read_text(encoding="utf-8") for path in PROFILE_FILES}
    secrets = read_secrets(PROJECT, [KEY_NAME])
    voice = build_tools(load_profile(PAGE, files), secrets).speech_synthesizer
    assert isinstance(voice, ElevenLabsSpeechSynthesizer)
    return voice
