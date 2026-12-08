"""The phonon voice: speaks a line through the phonon model that Ollama serves.

Ollama runs as its own program, so no voice library is an engine dependency (B35). It speaks
HTTP, and Python's built-in web client is enough for that (decision 47).

The profile's options (all optional):
- `url`, `model`: where Ollama listens and which model speaks.
- `voice`: the voice used when a mood has no voice of its own (decision 46).
- `mood_voices`: `["curious = Hugh"]`, which voice speaks a mood.
- `nearest_moods`: `["softly = warmly"]`, a mood the voice lacks borrows another mood's voice.
- `timeout_seconds`: how long to wait for one line.
- `ready_timeout_seconds`: how long the readiness check waits for each answer.
"""

import http.client
import json
import struct
import urllib.error
import urllib.request
from collections.abc import Mapping
from pathlib import Path

from reelfactory.domain.errors import TemporaryError, ToolNotReadyError

START_OLLAMA = "start Ollama: `ollama serve`"
RIFF_HEADER_SIZE = 8  # "RIFF" and its size field
CHUNK_HEADER_SIZE = 8  # a chunk's name and its size field


def _with_real_lengths(wav: bytes) -> bytes | None:
    """Give a streamed WAV its true lengths, or None when it is not a WAV with audio.

    Phonon streams its audio, so it cannot know the length up front: the file's size and the
    audio chunk's size hold placeholders (0xFFFFFFFF). Left alone, a reader sees a file of
    over 24 hours. The fix stays here so no other adapter needs to know this about phonon.
    """
    if wav[:4] != b"RIFF" or wav[8:12] != b"WAVE":
        return None
    fixed = bytearray(wav)
    position = 12
    while position + CHUNK_HEADER_SIZE <= len(wav):
        name = wav[position : position + 4]
        (size,) = struct.unpack_from("<I", wav, position + 4)
        audio_start = position + CHUNK_HEADER_SIZE
        if name == b"data":
            if len(wav) == audio_start:
                return None  # a data chunk with no sound in it
            struct.pack_into("<I", fixed, 4, len(wav) - RIFF_HEADER_SIZE)
            struct.pack_into("<I", fixed, position + 4, len(wav) - audio_start)
            return bytes(fixed)
        position = audio_start + size + size % 2  # chunks start on even positions
    return None


def _read_pairs(option: str, entries: list[str]) -> dict[str, str]:
    """Turn `["curious = Hugh"]` into `{"curious": "Hugh"}`; raise ValueError naming a bad entry."""
    if not isinstance(entries, list):
        raise ValueError(f"option '{option}' must be a list of text like \"mood = value\"")
    pairs: dict[str, str] = {}
    for entry in entries:
        if not isinstance(entry, str) or "=" not in entry:
            raise ValueError(f"option '{option}': '{entry}' must look like \"mood = value\"")
        mood, _, value = (part.strip() for part in entry.partition("="))
        if not mood or not value:
            raise ValueError(f"option '{option}': '{entry}' needs a mood and a value")
        mood = mood.lower()
        if mood in pairs:
            raise ValueError(f"option '{option}': the mood '{mood}' is listed more than once")
        pairs[mood] = value
    return pairs


class PhononSpeechSynthesizer:
    """Speaks with Ollama's phonon model."""

    def __init__(
        self,
        url: str = "http://127.0.0.1:11434",
        model: str = "phonon",
        voice: str = "Hugh",
        mood_voices: list[str] | None = None,
        nearest_moods: list[str] | None = None,
        timeout_seconds: float = 180,
        ready_timeout_seconds: float = 10,
    ) -> None:
        for option, text in (("url", url), ("model", model), ("voice", voice)):
            if not isinstance(text, str) or not text.strip():
                raise ValueError(f"option '{option}' must be text that is not empty")
        if not url.startswith(("http://", "https://")):
            raise ValueError("option 'url' must start with http:// or https://")
        for option, seconds in (
            ("timeout_seconds", timeout_seconds),
            ("ready_timeout_seconds", ready_timeout_seconds),
        ):
            if not isinstance(seconds, int | float) or seconds <= 0:
                raise ValueError(f"option '{option}' must be a number above zero")
        self._url = url.rstrip("/")
        self._model = model
        self._default_voice = voice
        self._mood_voices = _read_pairs("mood_voices", [] if mood_voices is None else mood_voices)
        nearest = _read_pairs("nearest_moods", [] if nearest_moods is None else nearest_moods)
        self._nearest_moods = {mood: other.lower() for mood, other in nearest.items()}
        for mood, other in self._nearest_moods.items():
            if other not in self._mood_voices:
                raise ValueError(
                    f"option 'nearest_moods': '{mood} = {other}' points to a mood "
                    f"that has no voice in 'mood_voices'"
                )
        self._timeout_seconds = timeout_seconds
        self._ready_timeout_seconds = ready_timeout_seconds

    def voice_for_mood(self, mood: str | None) -> str:
        """The voice for a mood: its own, else its nearest mood's, else the default (B33).

        A mood is never rejected: a mood nobody planned for is spoken in the default voice.
        """
        if mood is None:
            return self._default_voice
        name = mood.strip().lower()
        if name in self._mood_voices:
            return self._mood_voices[name]
        nearest = self._nearest_moods.get(name)
        if nearest is not None:
            return self._mood_voices[nearest]
        return self._default_voice

    def speak(self, spoken_text: str, mood: str | None, output_path: Path) -> bool:
        voice = self.voice_for_mood(mood)
        payload = {"model": self._model, "input": spoken_text, "voice": voice}
        status, body = self._send("/v1/audio/speech", payload, self._timeout_seconds)
        if status >= 500:
            # Ollama is busy or hit a snag: the manager waits and tries again.
            raise TemporaryError(f"Ollama failed with status {status}: {_server_message(body)}")
        if status >= 400:
            # The request itself was refused, for example a voice the model does not have.
            raise ToolNotReadyError(
                f"Ollama refused the request (voice '{voice}', status {status}): "
                f"{_server_message(body)}",
                f"pick a voice from `ollama show {self._model}` and check the model is "
                f"installed: `ollama pull {self._model}`",
            )
        wav = _with_real_lengths(body)
        if wav is None:
            # Ollama answered but made no audio: a weak result, the station flags it (README 32).
            return False
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(wav)
        return True

    def check_ready(self) -> None:
        """Check Ollama is up, has the model, and the model has every voice the profile uses.

        Nothing here loads the model (decision 48): `/api/tags` and `/api/show` only read lists.
        """
        tags = self._ask_for_readiness("/api/tags", None)
        if self._model_name() not in _listed(tags, "models", "name"):
            raise ToolNotReadyError(
                f"the model '{self._model}' is not installed in Ollama",
                f"install it: `ollama pull {self._model}`",
            )
        details = self._ask_for_readiness("/api/show", {"model": self._model})
        has_voices = _listed(details, "voices")
        lacking = [voice for voice in self._voices_used() if voice not in has_voices]
        if lacking:
            raise ToolNotReadyError(
                f"the model '{self._model}' has no voice named "
                + ", ".join(f"'{voice}'" for voice in lacking),
                f"pick voices from the list in `ollama show {self._model}`",
            )

    def release(self) -> None:
        """Ask Ollama to unload the model now (`keep_alive` 0). Raises nothing.

        If Ollama cannot be reached, nothing of ours is loaded, so there is nothing to free.
        """
        payload = {"model": self._model, "keep_alive": 0}
        try:
            self._send("/api/generate", payload, self._ready_timeout_seconds)
        except ToolNotReadyError, TemporaryError:
            return

    def _model_name(self) -> str:
        """Ollama lists `phonon` as `phonon:latest`."""
        return self._model if ":" in self._model else f"{self._model}:latest"

    def _voices_used(self) -> list[str]:
        """The default voice and every mood voice, each once."""
        return list(dict.fromkeys([self._default_voice, *self._mood_voices.values()]))

    def _ask_for_readiness(self, path: str, payload: Mapping[str, object] | None) -> bytes:
        """Send a readiness question; any trouble is "not ready", never another error kind."""
        try:
            status, body = self._send(path, payload, self._ready_timeout_seconds)
        except TemporaryError as error:
            raise ToolNotReadyError(str(error), START_OLLAMA) from error
        if status != 200:
            raise ToolNotReadyError(
                f"Ollama answered {path} with status {status}",
                f"check that {self._url} is Ollama: `ollama serve`",
            )
        return body

    def _send(
        self, path: str, payload: Mapping[str, object] | None, timeout_seconds: float
    ) -> tuple[int, bytes]:
        """Send one request and give back the status and body, whatever the status is.

        A GET when there is no payload, else a POST of the payload as JSON.
        Raises ToolNotReadyError when Ollama cannot be reached, TemporaryError on a timeout
        or a connection that drops.
        """
        data = None if payload is None else json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(
            self._url + path, data=data, headers={"Content-Type": "application/json"}
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
                return response.status, response.read()
        except urllib.error.HTTPError as error:
            # An answer with an error status is still an answer: the caller decides on it.
            return error.code, error.read()
        except TimeoutError as error:
            raise _too_slow(timeout_seconds) from error
        except (ConnectionError, http.client.IncompleteRead) as error:
            raise TemporaryError("Ollama dropped the connection while answering") from error
        except urllib.error.URLError as error:
            if isinstance(error.reason, TimeoutError):
                raise _too_slow(timeout_seconds) from error
            raise ToolNotReadyError(
                f"Ollama is not running at {self._url}", START_OLLAMA
            ) from error


def _server_message(body: bytes) -> str:
    """The error text Ollama sent, or the start of the body when it is not Ollama's usual JSON."""
    try:
        message = json.loads(body)["error"]["message"]
    except json.JSONDecodeError, KeyError, TypeError:
        return body[:200].decode("utf-8", errors="replace")
    return str(message)


def _too_slow(timeout_seconds: float) -> TemporaryError:
    return TemporaryError(f"Ollama did not answer in {timeout_seconds} seconds")


def _listed(body: bytes, key: str, field: str | None = None) -> set[str]:
    """The names under `key` in an Ollama answer; each item's `field` when the items are objects."""
    try:
        items = json.loads(body)[key]
        return {item if field is None else item[field] for item in items}
    except (json.JSONDecodeError, KeyError, TypeError) as error:
        raise ToolNotReadyError(
            "Ollama gave an answer this engine cannot read", START_OLLAMA
        ) from error
