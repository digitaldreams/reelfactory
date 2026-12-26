"""B112: a lost connection is waited out, not "not running" (README 142), for Ollama's server.

The tests use real local servers (tests/dropping_server.py), never a real Ollama.
"""

import socket
from pathlib import Path

import pytest
from dropping_server import (
    BIG_BODY_BYTES,
    a_server_that_does_not_speak_http,
    a_server_that_resets_while_the_request_is_sent,
    a_server_with_a_broken_answer,
)
from PIL import Image

from reelfactory.adapters.ollama import MolmoVisionModel, PhononSpeechSynthesizer
from reelfactory.adapters.ollama.server import OllamaServer
from reelfactory.domain.errors import TemporaryError, ToolNotReadyError
from reelfactory.domain.picture_questions import QuestionKind

BIG = {"prompt": "x" * BIG_BODY_BYTES}


def test_b112_a_drop_while_the_request_is_sent_is_a_temporary_error() -> None:
    with (
        a_server_that_resets_while_the_request_is_sent() as url,
        pytest.raises(TemporaryError, match="dropped the connection"),
    ):
        OllamaServer(url, 5).send("/api/chat", BIG, 5)


def test_b112_a_drop_while_a_voice_line_is_sent_is_a_temporary_error(tmp_path: Path) -> None:
    with a_server_that_resets_while_the_request_is_sent() as url:
        voice = PhononSpeechSynthesizer(url=url, timeout_seconds=5)
        with pytest.raises(TemporaryError, match="dropped the connection"):
            voice.speak("a" * BIG_BODY_BYTES, None, tmp_path / "a.wav")


def test_b112_the_readiness_question_turns_a_drop_into_not_ready() -> None:
    with (
        a_server_that_resets_while_the_request_is_sent() as url,
        pytest.raises(ToolNotReadyError, match="dropped the connection") as raised,
    ):
        OllamaServer(url, 5).ask_for_readiness("/api/show", BIG)
    assert "ollama serve" in raised.value.fix_hint


@pytest.mark.parametrize(("cut_off", "text"), [(False, "did not answer"), (True, "dropped")])
@pytest.mark.parametrize("status", [404, 503])
def test_b112_an_error_answer_that_stalls_or_is_cut_off_is_a_temporary_error(
    cut_off: bool, text: str, status: int
) -> None:
    with (
        a_server_with_a_broken_answer(status, cut_off) as url,
        pytest.raises(TemporaryError, match=text),
    ):
        OllamaServer(url, 0.2).send("/api/chat", {"model": "m"}, 0.2)


@pytest.mark.parametrize("cut_off", [False, True])
def test_b112_release_raises_nothing_when_the_answer_breaks(cut_off: bool) -> None:
    with a_server_with_a_broken_answer(503, cut_off) as url:
        PhononSpeechSynthesizer(url=url, ready_timeout_seconds=0.2).release()


def test_b112_the_readiness_question_turns_a_stalled_error_answer_into_not_ready() -> None:
    with (
        a_server_with_a_broken_answer(503, cut_off=False) as url,
        pytest.raises(ToolNotReadyError, match="did not answer"),
    ):
        OllamaServer(url, 0.2).ask_for_readiness("/api/show", {"model": "m"})


def test_b112_a_refused_connection_is_still_not_running() -> None:
    with socket.socket() as taken:
        taken.bind(("127.0.0.1", 0))
        port = taken.getsockname()[1]
    with pytest.raises(ToolNotReadyError, match="is not running"):
        OllamaServer(f"http://127.0.0.1:{port}", 1).send("/api/chat", {"model": "m"}, 1)


def test_b112_a_server_that_does_not_speak_http_is_not_ready_for_a_request_and_readiness() -> None:
    with a_server_that_does_not_speak_http() as url:
        with pytest.raises(ToolNotReadyError, match="does not speak HTTP") as sent:
            OllamaServer(url, 1).send("/api/chat", {"model": "m"}, 1)
        with pytest.raises(ToolNotReadyError, match="does not speak HTTP"):
            OllamaServer(url, 1).ask_for_readiness("/api/show", {"model": "m"})
    assert "ollama serve" in sent.value.fix_hint


def test_b112_release_of_phonon_raises_nothing_for_a_server_that_does_not_speak_http() -> None:
    with a_server_that_does_not_speak_http() as url:
        PhononSpeechSynthesizer(url=url, ready_timeout_seconds=1).release()


def test_b112_release_of_molmo_raises_nothing_when_the_answer_is_cut_off(
    tmp_path: Path,
) -> None:
    """Molmo asks one question first, so its release really reaches the server."""
    path = tmp_path / "a.png"
    Image.new("RGB", (20, 20)).save(path)
    first = b'{"message": {"content": "Yes"}}'
    seen: list[bytes] = []
    with a_server_with_a_broken_answer(
        200, cut_off=True, first_answer=first, requests_seen=seen
    ) as url:
        molmo = MolmoVisionModel(url, ready_timeout_seconds=0.2)
        molmo.answer_yes_no(path, ["A?"], "Judge.", "x", QuestionKind.CHECK)
        molmo.release()
    assert len(seen) == 2


def test_b112_release_of_molmo_raises_nothing_for_a_server_that_does_not_speak_http(
    tmp_path: Path,
) -> None:
    path = tmp_path / "a.png"
    Image.new("RGB", (20, 20)).save(path)
    with a_server_that_does_not_speak_http(first_answer=b'{"message": {"content": "Yes"}}') as url:
        molmo = MolmoVisionModel(url, ready_timeout_seconds=1)
        molmo.answer_yes_no(path, ["A?"], "Judge.", "x", QuestionKind.CHECK)
        molmo.release()
