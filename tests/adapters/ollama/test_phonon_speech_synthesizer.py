"""The phonon voice: mood mapping (B33), its answers to Ollama's replies, readiness and release.

The HTTP cases run against a tiny stand-in server on this machine, so the adapter's own web
code is tested and no real Ollama is needed. Real calls are in `test_phonon_real.py`.
"""

import json
import socket
import struct
import threading
import wave
from collections.abc import Callable, Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import cast

import pytest

from reelfactory.adapters.ollama import PhononSpeechSynthesizer
from reelfactory.domain.errors import TemporaryError, ToolNotReadyError

PLACEHOLDER = 0xFFFFFFFF
AUDIO = bytes(range(200)) * 2  # 400 bytes, 200 frames of 16 bit mono sound


def streamed_wav() -> bytes:
    """A WAV the way phonon sends it: the file and audio sizes are placeholders."""
    format_chunk = struct.pack("<4sIHHIIHH", b"fmt ", 16, 1, 1, 24000, 48000, 2, 16)
    return (
        struct.pack("<4sI4s", b"RIFF", PLACEHOLDER, b"WAVE")
        + format_chunk
        + struct.pack("<4sI", b"data", PLACEHOLDER)
        + AUDIO
    )


class StandInServer(HTTPServer):
    """A fake Ollama: gives the reply the test set, and keeps the requests it got."""

    def __init__(self) -> None:
        super().__init__(("127.0.0.1", 0), Handler)
        self.status = 200
        self.body = b""
        self.bodies_by_path: dict[str, bytes] = {}
        self.requests: list[tuple[str, str, dict[str, object]]] = []
        self.url = f"http://127.0.0.1:{self.server_port}"
        threading.Thread(
            target=self.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True
        ).start()

    def reply(self, status: int, body: bytes) -> None:
        """Answer every request with this."""
        self.status = status
        self.body = body

    def reply_to(self, path: str, body: bytes) -> None:
        """Answer requests to one path with this body (status 200)."""
        self.bodies_by_path[path] = body

    def stop(self) -> None:
        self.shutdown()
        self.server_close()


class Handler(BaseHTTPRequestHandler):
    """Answers a request from what the `StandInServer` was told to say."""

    @property
    def stand_in(self) -> StandInServer:
        return cast("StandInServer", self.server)

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length") or 0)
        sent = json.loads(self.rfile.read(length)) if length else {}
        self.stand_in.requests.append((self.command, self.path, sent))
        own_body = self.stand_in.bodies_by_path.get(self.path)
        status = self.stand_in.status if own_body is None else 200
        body = self.stand_in.body if own_body is None else own_body
        self.send_response(status)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        self.do_POST()

    def log_message(self, format: str, *args: object) -> None:
        """Keep the test output free of the server's log lines."""


@pytest.fixture
def ollama() -> Iterator[StandInServer]:
    server = StandInServer()
    yield server
    server.stop()


def voice_at(
    ollama: StandInServer, voice: str = "Hugh", mood_voices: list[str] | None = None
) -> PhononSpeechSynthesizer:
    return PhononSpeechSynthesizer(url=ollama.url, voice=voice, mood_voices=mood_voices)


# ---- B33: moods are mapped, never rejected -------------------------------------------------


@pytest.fixture
def moody() -> PhononSpeechSynthesizer:
    return PhononSpeechSynthesizer(
        voice="Hugh",
        mood_voices=["curious = Bryony", "warmly = Freya"],
        nearest_moods=["softly = warmly"],
    )


def test_b33_a_mood_with_its_own_voice_gets_it(moody: PhononSpeechSynthesizer) -> None:
    assert moody.voice_for_mood("curious") == "Bryony"


def test_b33_a_mood_matches_without_regard_to_case_and_spaces(
    moody: PhononSpeechSynthesizer,
) -> None:
    assert moody.voice_for_mood("  Curious ") == "Bryony"


def test_b33_a_mood_the_voice_lacks_borrows_its_nearest_mood(
    moody: PhononSpeechSynthesizer,
) -> None:
    assert moody.voice_for_mood("softly") == "Freya"


@pytest.mark.parametrize("mood", [None, "furious"])
def test_b33_an_unknown_mood_or_no_mood_uses_the_default_voice(
    moody: PhononSpeechSynthesizer, mood: str | None
) -> None:
    assert moody.voice_for_mood(mood) == "Hugh"


@pytest.mark.parametrize(
    ("build", "message"),
    [
        (lambda: PhononSpeechSynthesizer(mood_voices=["curious"]), "'curious' must look like"),
        (lambda: PhononSpeechSynthesizer(mood_voices=["curious = "]), "needs a mood and a value"),
        (
            lambda: PhononSpeechSynthesizer(mood_voices=["a = X", "A = Y"]),
            "'a' is listed more than",
        ),
        (lambda: PhononSpeechSynthesizer(nearest_moods=["a = b", "a = c"]), "'a' is listed more"),
        (lambda: PhononSpeechSynthesizer(mood_voices=cast("list[str]", "a = b")), "must be a list"),
        (lambda: PhononSpeechSynthesizer(url="ftp://example.com"), "must start with http"),
        (lambda: PhononSpeechSynthesizer(url=cast("str", 5)), "'url' must be text"),
        (lambda: PhononSpeechSynthesizer(model=cast("str", 5)), "'model' must be text"),
        (lambda: PhononSpeechSynthesizer(voice=cast("str", None)), "'voice' must be text"),
        (lambda: PhononSpeechSynthesizer(url="  "), "'url' must be text that is not empty"),
        (lambda: PhononSpeechSynthesizer(model=""), "'model' must be text that is not empty"),
        (lambda: PhononSpeechSynthesizer(voice=" "), "'voice' must be text that is not empty"),
        (lambda: PhononSpeechSynthesizer(timeout_seconds=0), "'timeout_seconds' must be"),
        (lambda: PhononSpeechSynthesizer(ready_timeout_seconds=0), "'ready_timeout_seconds'"),
        (
            lambda: PhononSpeechSynthesizer(mood_voices=["a = X"], nearest_moods=["b = warmy"]),
            "'b = warmy' points to a mood that has no voice",
        ),
    ],
)
def test_a_bad_option_is_refused_with_a_message_naming_it(
    build: Callable[[], PhononSpeechSynthesizer], message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        build()


# ---- speaking -----------------------------------------------------------------------------


def test_speak_posts_the_text_and_the_mood_voice_and_writes_the_wav(
    ollama: StandInServer, tmp_path: Path
) -> None:
    ollama.reply(200, streamed_wav())
    voice = voice_at(ollama, mood_voices=["curious = Bryony"])
    output = tmp_path / "voice" / "scene-1.wav"

    assert voice.speak("Hello there.", "curious", output) is True

    assert output.read_bytes().endswith(AUDIO)
    assert ollama.requests == [
        (
            "POST",
            "/v1/audio/speech",
            {"model": "phonon", "input": "Hello there.", "voice": "Bryony"},
        )
    ]


def test_a_streamed_wav_is_written_with_its_true_lengths(
    ollama: StandInServer, tmp_path: Path
) -> None:
    ollama.reply(200, streamed_wav())
    output = tmp_path / "scene-1.wav"

    voice_at(ollama).speak("Hello.", None, output)

    written = output.read_bytes()
    assert struct.unpack_from("<I", written, 4) == (len(written) - 8,)
    with wave.open(str(output)) as audio:
        assert audio.getnframes() == 200
        assert audio.getframerate() == 24000


@pytest.mark.parametrize(
    "body",
    [
        b"",
        b"<html>not audio</html>",
        b"RIFF\x00\x00\x00\x00WAVE" + b"fmt ",
        streamed_wav()[: -len(AUDIO)],  # the data chunk holds no sound
    ],
)
def test_an_answer_that_is_not_a_wav_is_a_weak_result_and_writes_nothing(
    ollama: StandInServer, tmp_path: Path, body: bytes
) -> None:
    ollama.reply(200, body)
    output = tmp_path / "scene-1.wav"

    assert voice_at(ollama).speak("Hello.", None, output) is False
    assert not output.exists()


def test_a_server_error_is_a_temporary_error_for_the_manager_to_retry(
    ollama: StandInServer, tmp_path: Path
) -> None:
    ollama.reply(503, b"busy")

    with pytest.raises(TemporaryError, match="503"):
        voice_at(ollama).speak("Hello.", None, tmp_path / "a.wav")


def test_a_refused_voice_names_the_voice_and_where_to_pick_another(
    ollama: StandInServer, tmp_path: Path
) -> None:
    body = b'{"error":{"message":"voice \\"Zed\\" not found"}}'
    ollama.reply(404, body)

    with pytest.raises(ToolNotReadyError, match="voice 'Zed', status 404") as raised:
        voice_at(ollama, voice="Zed").speak("Hello.", None, tmp_path / "a.wav")

    assert "not found" in str(raised.value)
    assert "ollama show phonon" in raised.value.fix_hint


def test_a_server_that_is_not_running_says_how_to_start_it(tmp_path: Path) -> None:
    gone = PhononSpeechSynthesizer(url="http://127.0.0.1:9", timeout_seconds=2)

    with pytest.raises(ToolNotReadyError, match="not running") as raised:
        gone.speak("Hello.", None, tmp_path / "a.wav")

    assert "ollama serve" in raised.value.fix_hint


@pytest.fixture
def silent_url() -> Iterator[str]:
    """A server that accepts a connection and never answers."""
    silent = HTTPServer(("127.0.0.1", 0), BaseHTTPRequestHandler)
    yield f"http://127.0.0.1:{silent.server_port}"
    silent.server_close()


def test_a_server_that_does_not_answer_in_time_is_a_temporary_error(
    silent_url: str, tmp_path: Path
) -> None:
    voice = PhononSpeechSynthesizer(url=silent_url, timeout_seconds=0.2)

    with pytest.raises(TemporaryError, match="did not answer"):
        voice.speak("Hello.", None, tmp_path / "a.wav")


def test_a_connection_dropped_mid_answer_is_a_temporary_error(tmp_path: Path) -> None:
    dropping = socket.create_server(("127.0.0.1", 0))
    port = dropping.getsockname()[1]

    def accept_and_hang_up() -> None:
        connection, _ = dropping.accept()
        connection.recv(65536)
        connection.close()

    threading.Thread(target=accept_and_hang_up, daemon=True).start()
    voice = PhononSpeechSynthesizer(url=f"http://127.0.0.1:{port}")

    with pytest.raises(TemporaryError, match="dropped the connection"):
        voice.speak("Hello.", None, tmp_path / "a.wav")
    dropping.close()


# ---- readiness and release ----------------------------------------------------------------


def tell_ready(ollama: StandInServer, voices: list[str]) -> None:
    """Make the stand-in list the phonon model and the given voices."""
    ollama.reply_to("/api/tags", json.dumps({"models": [{"name": "phonon:latest"}]}).encode())
    ollama.reply_to("/api/show", json.dumps({"voices": voices}).encode())


def test_ready_when_the_model_and_its_voices_are_listed_and_the_model_is_not_loaded(
    ollama: StandInServer,
) -> None:
    tell_ready(ollama, ["Hugh", "Bryony"])

    voice_at(ollama, mood_voices=["curious = Bryony"]).check_ready()

    assert ollama.requests == [
        ("GET", "/api/tags", {}),
        ("POST", "/api/show", {"model": "phonon"}),
    ]


def test_not_ready_when_the_model_is_missing_names_the_pull_fix(ollama: StandInServer) -> None:
    ollama.reply(200, json.dumps({"models": [{"name": "llama3:latest"}]}).encode())

    with pytest.raises(ToolNotReadyError, match="not installed") as raised:
        voice_at(ollama).check_ready()

    assert raised.value.fix_hint == "install it: `ollama pull phonon`"


def test_not_ready_names_every_voice_the_model_lacks(ollama: StandInServer) -> None:
    tell_ready(ollama, ["Hugh"])
    voice = voice_at(ollama, voice="Zed", mood_voices=["curious = Bryony", "warmly = Hugh"])

    with pytest.raises(ToolNotReadyError, match="'Zed', 'Bryony'") as raised:
        voice.check_ready()

    assert "ollama show phonon" in raised.value.fix_hint


def test_not_ready_when_ollama_does_not_answer_in_time_names_the_start_fix(
    silent_url: str,
) -> None:
    voice = PhononSpeechSynthesizer(url=silent_url, ready_timeout_seconds=0.2)

    with pytest.raises(ToolNotReadyError, match="did not answer") as raised:
        voice.check_ready()

    assert raised.value.fix_hint == "start Ollama: `ollama serve`"


def test_not_ready_when_ollama_is_not_running_names_the_start_fix() -> None:
    with pytest.raises(ToolNotReadyError, match="not running") as raised:
        PhononSpeechSynthesizer(url="http://127.0.0.1:9", timeout_seconds=2).check_ready()

    assert raised.value.fix_hint == "start Ollama: `ollama serve`"


def test_not_ready_when_the_model_list_cannot_be_read(ollama: StandInServer) -> None:
    ollama.reply(200, b"not json")

    with pytest.raises(ToolNotReadyError, match="cannot read"):
        voice_at(ollama).check_ready()


def test_release_unloads_the_model_and_is_safe_twice(ollama: StandInServer) -> None:
    ollama.reply(200, b"{}")
    voice = voice_at(ollama)

    voice.release()
    voice.release()

    assert ollama.requests[0] == ("POST", "/api/generate", {"model": "phonon", "keep_alive": 0})
    assert len(ollama.requests) == 2


def test_release_raises_nothing_when_ollama_is_gone() -> None:
    PhononSpeechSynthesizer(url="http://127.0.0.1:9", timeout_seconds=2).release()
