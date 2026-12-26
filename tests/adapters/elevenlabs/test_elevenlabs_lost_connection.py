"""B112: a lost connection is waited out, not "not reached" (README 142), for ElevenLabs.

The tests use real local servers (tests/dropping_server.py), never the real API. A key a header
cannot carry is refused without showing it.
"""

import socket
import traceback
from pathlib import Path

import pytest
from dropping_server import (
    BIG_BODY_BYTES,
    a_server_that_does_not_speak_http,
    a_server_that_resets_while_the_request_is_sent,
    a_server_with_a_broken_answer,
)

from reelfactory.adapters.elevenlabs import ElevenLabsSpeechSynthesizer
from reelfactory.domain.errors import TemporaryError, ToolNotReadyError

KEY = "sk-fine-key"


def voice_at(
    url: str, api_key: str = KEY, timeout_seconds: float = 5
) -> ElevenLabsSpeechSynthesizer:
    return ElevenLabsSpeechSynthesizer(
        voice="JBFqnCBsd6RMkjVDRZzb", api_key=api_key, url=url, timeout_seconds=timeout_seconds
    )


def test_b112_a_drop_while_the_request_is_sent_is_a_temporary_error(tmp_path: Path) -> None:
    with (
        a_server_that_resets_while_the_request_is_sent() as url,
        pytest.raises(TemporaryError, match="dropped the connection"),
    ):
        voice_at(url, timeout_seconds=5).speak("a" * BIG_BODY_BYTES, None, tmp_path / "a.wav")


@pytest.mark.parametrize(("cut_off", "text"), [(False, "did not answer"), (True, "dropped")])
@pytest.mark.parametrize("status", [401, 503])
def test_b112_an_error_answer_that_stalls_or_is_cut_off_is_a_temporary_error(
    tmp_path: Path, cut_off: bool, text: str, status: int
) -> None:
    with (
        a_server_with_a_broken_answer(status, cut_off) as url,
        pytest.raises(TemporaryError, match=text),
    ):
        voice_at(url, timeout_seconds=0.2).speak("hello", None, tmp_path / "a.wav")


def test_b112_a_refused_connection_is_still_cannot_be_reached(tmp_path: Path) -> None:
    with socket.socket() as taken:
        taken.bind(("127.0.0.1", 0))
        port = taken.getsockname()[1]
    with pytest.raises(ToolNotReadyError, match="cannot be reached"):
        voice_at(f"http://127.0.0.1:{port}").speak("hello", None, tmp_path / "a.wav")


@pytest.mark.parametrize(
    "bad_key",
    ["sk-secret-abc123\n", "sk-secret \u201cabc123\u201d", "sk-secret abc123", "sk-secret-\u00e9"],
    ids=["newline", "curly-quote", "space", "non-ascii"],
)
def test_b112_a_key_that_cannot_be_sent_is_refused_and_never_shown(
    tmp_path: Path, bad_key: str
) -> None:
    voice = voice_at("http://127.0.0.1:9", api_key=bad_key)

    for action in (lambda: voice.speak("hello", None, tmp_path / "a.wav"), voice.check_ready):
        with pytest.raises(ToolNotReadyError) as raised:
            action()
        shown = str(raised.value) + raised.value.fix_hint
        shown += "".join(traceback.format_exception(raised.value))
        assert "secret" not in shown
        assert "ELEVENLABS_API_KEY" in raised.value.fix_hint


def test_b112_a_server_that_does_not_speak_http_is_not_ready(tmp_path: Path) -> None:
    with a_server_that_does_not_speak_http() as url:
        voice = voice_at(url, timeout_seconds=1)
        with pytest.raises(ToolNotReadyError, match="does not speak HTTP"):
            voice.speak("hello", None, tmp_path / "a.wav")
        with pytest.raises(ToolNotReadyError, match="does not speak HTTP"):
            voice.check_ready()
