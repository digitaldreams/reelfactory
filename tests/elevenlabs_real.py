"""The real ElevenLabs voice for the tests marked `real`: George, the key from the `.env`."""

from pathlib import Path

from reelfactory.adapters.elevenlabs import ElevenLabsSpeechSynthesizer
from reelfactory.wiring.secrets import read_secrets

KEY_NAME = "ELEVENLABS_API_KEY"
GEORGE = "JBFqnCBsd6RMkjVDRZzb"
PROJECT = Path(__file__).parents[1]


def real_elevenlabs_voice() -> ElevenLabsSpeechSynthesizer:
    key = read_secrets(PROJECT, [KEY_NAME]).get(KEY_NAME)
    return ElevenLabsSpeechSynthesizer(voice=GEORGE, api_key=key)
