"""The ElevenLabs voice: speaks a line through ElevenLabs' web API (README 104, 107).

It speaks HTTP with Python's built-in web client (decision 47). Every voice choice is an option
of the profile, none is in this file (README 107).

The profile's options:
- `voice` (required): the voice id used when a mood has no voice of its own.
- `mood_voices`: `["excited = <voice id>"]`, which voice speaks a mood.
- `mood_tags`: `["excited = [excited]"]`, an audio tag put before the text sent to ElevenLabs.
  The tag is never part of the line's spoken text, so the aligner and the job do not see it.
- `nearest_moods`: `["softly = warmly"]`, a mood the profile lacks borrows another mood's
  voice and tag (B33).
- `model`, `language`: the ElevenLabs model and the language code. `eleven_v3` and
  `eleven_v4` speak Bangla; `eleven_multilingual_v2` refuses it. The default is `eleven_v3`.
- `stability`, `similarity_boost`, `style`, `speed`: voice settings; only those set are sent.
  `eleven_v4` takes only `stability` and `similarity_boost`;
  `style` and `speed` are for `eleven_v3`.
- `output_format`: `pcm_<rate>`, raw 16 bit mono sound, which is written as a WAV file.
- `url`, `timeout_seconds`, `ready_timeout_seconds`: where to call and how long to wait.

The API key is not an option: the wiring reads it from the project's `.env` and passes it in.
Nothing here reads files or the environment, prints the key, or puts it in a message.
"""

import http.client
import json
import re
import urllib.error
import urllib.parse
import urllib.request
import wave
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

from reelfactory.domain.errors import TemporaryError, ToolNotReadyError

KEY_VARIABLE = "ELEVENLABS_API_KEY"
PUT_KEY_IN_ENV = f"put {KEY_VARIABLE}=... in the project's .env"
PAID_PLAN_FIX = (
    "this voice needs a paid ElevenLabs plan; use a built-in voice such as George "
    "(JBFqnCBsd6RMkjVDRZzb) or upgrade"
)
BAD_KEY_FIX = f"the key in .env is not accepted: check {KEY_VARIABLE} in .env"
CHECK_CONNECTION = "check the internet connection"
SAMPLE_BYTES = 2  # one 16 bit sample
PCM_FORMAT = re.compile(r"pcm_(\d+)")
VOICE_SETTING_NAMES = ("stability", "similarity_boost", "style", "speed")


def _read_pairs(option: str, entries: list[str]) -> dict[str, str]:
    """Turn `["excited = [excited]"]` into `{"excited": "[excited]"}`; raise ValueError if bad."""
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


def _require_text(option: str, value: object) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"option '{option}' must be text that is not empty")


def _require_seconds(option: str, value: object) -> None:
    if isinstance(value, bool) or not isinstance(value, int | float) or value <= 0:
        raise ValueError(f"option '{option}' must be a number above zero")


def _sample_rate_of(output_format: str) -> int:
    """The rate in `pcm_24000`; raise ValueError for any other kind of format."""
    matched = PCM_FORMAT.fullmatch(output_format) if isinstance(output_format, str) else None
    if matched is None:
        raise ValueError("option 'output_format' must look like pcm_24000 (raw sound, rate in Hz)")
    return int(matched.group(1))


class ElevenLabsSpeechSynthesizer:
    """Speaks with ElevenLabs."""

    def __init__(
        self,
        voice: str,
        api_key: str | None = None,
        url: str = "https://api.elevenlabs.io",
        mood_voices: list[str] | None = None,
        mood_tags: list[str] | None = None,
        nearest_moods: list[str] | None = None,
        model: str = "eleven_v3",
        language: str = "bn",
        stability: float | None = None,
        similarity_boost: float | None = None,
        style: float | None = None,
        speed: float | None = None,
        output_format: str = "pcm_24000",
        timeout_seconds: float = 120,
        ready_timeout_seconds: float = 15,
    ) -> None:
        for option, text in (
            ("voice", voice),
            ("url", url),
            ("model", model),
            ("language", language),
        ):
            _require_text(option, text)
        if not url.startswith(("http://", "https://")):
            raise ValueError("option 'url' must start with http:// or https://")
        _require_seconds("timeout_seconds", timeout_seconds)
        _require_seconds("ready_timeout_seconds", ready_timeout_seconds)
        self._voice_settings = self._read_voice_settings(
            {
                "stability": stability,
                "similarity_boost": similarity_boost,
                "style": style,
                "speed": speed,
            }
        )
        self._sample_rate = _sample_rate_of(output_format)
        self._output_format = output_format
        self._api_key = api_key
        self._url = url.rstrip("/")
        self._model = model
        self._language = language
        self._default_voice = voice
        self._mood_voices = _read_pairs("mood_voices", [] if mood_voices is None else mood_voices)
        self._mood_tags = _read_pairs("mood_tags", [] if mood_tags is None else mood_tags)
        nearest = _read_pairs("nearest_moods", [] if nearest_moods is None else nearest_moods)
        self._nearest_moods = {mood: other.lower() for mood, other in nearest.items()}
        for mood, other in self._nearest_moods.items():
            if other not in self._mood_voices and other not in self._mood_tags:
                raise ValueError(
                    f"option 'nearest_moods': '{mood} = {other}' points to a mood "
                    f"that has no voice in 'mood_voices' and no tag in 'mood_tags'"
                )
        self._timeout_seconds = timeout_seconds
        self._ready_timeout_seconds = ready_timeout_seconds

    @staticmethod
    def _read_voice_settings(chosen: Mapping[str, float | None]) -> dict[str, float]:
        """The voice settings that are set; raise ValueError for one that is not a number."""
        settings: dict[str, float] = {}
        for name in VOICE_SETTING_NAMES:
            value = chosen[name]
            if value is None:
                continue
            if isinstance(value, bool) or not isinstance(value, int | float):
                raise ValueError(f"option '{name}' must be a number")
            settings[name] = value
        return settings

    def voice_for_mood(self, mood: str | None) -> str:
        """The voice id for a mood: its own, else its nearest mood's, else the default (B33)."""
        found = self._lookup(self._mood_voices, mood)
        return self._default_voice if found is None else found

    def tag_for_mood(self, mood: str | None) -> str | None:
        """The audio tag for a mood, found the same way as its voice, or None when it has none."""
        return self._lookup(self._mood_tags, mood)

    def text_to_send(self, spoken_text: str, mood: str | None) -> str:
        """The line with its mood's audio tag in front, when the mood has one."""
        tag = self.tag_for_mood(mood)
        return spoken_text if tag is None else f"{tag} {spoken_text}"

    def speak(self, spoken_text: str, mood: str | None, output_path: Path) -> bool:
        # A backstop: the text normalizer already guarantees no digits. It protects credits, so a
        # bug upstream stops here instead of spending them on a line read wrongly.
        if any(character.isdigit() for character in spoken_text):
            raise ValueError(f"a voice never receives digits: {spoken_text!r}")
        voice = self.voice_for_mood(mood)
        payload: dict[str, object] = {
            "text": self.text_to_send(spoken_text, mood),
            "model_id": self._model,
            "language_code": self._language,
        }
        if self._voice_settings:
            payload["voice_settings"] = self._voice_settings
        path = f"/v1/text-to-speech/{urllib.parse.quote(voice, safe='')}"
        query = urllib.parse.urlencode({"output_format": self._output_format})
        status, headers, body = self._send(f"{path}?{query}", payload, self._timeout_seconds)
        if status != 200:
            raise self._error_for_speaking(status, headers, body, voice)
        if len(body) < SAMPLE_BYTES:
            # Answered but made no sound: a weak result, the station flags it (README 32).
            return False
        self._write_wav(body, output_path)
        return True

    def check_ready(self) -> None:
        """Check the key is there and accepted, and that every voice the profile uses exists.

        Only voice lookups are asked, which cost no credits (decision 48). It cannot know that a
        library voice is refused on a free plan: speaking reports that.
        """
        for voice in self._voices_used():
            path = f"/v1/voices/{urllib.parse.quote(voice, safe='')}"
            status, _, body = self._ask_for_readiness(path)
            if status == 200:
                continue
            raise self._not_ready_for_voice(status, voice, body)

    def release(self) -> None:
        """Nothing is loaded on this machine, so there is nothing to free."""

    def _lookup(self, table: Mapping[str, str], mood: str | None) -> str | None:
        """The table's value for a mood or its nearest mood; a mood nobody planned for is none."""
        if mood is None:
            return None
        name = mood.strip().lower()
        if name in table:
            return table[name]
        nearest = self._nearest_moods.get(name)
        return None if nearest is None else table.get(nearest)

    def _voices_used(self) -> list[str]:
        """The default voice and every mood voice, each once."""
        return list(dict.fromkeys([self._default_voice, *self._mood_voices.values()]))

    def _write_wav(self, pcm: bytes, output_path: Path) -> None:
        """Wrap the raw sound in a WAV header, so the next stations get what other voices give."""
        whole_samples = len(pcm) - len(pcm) % SAMPLE_BYTES
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with wave.open(str(output_path), "wb") as audio:
            audio.setnchannels(1)
            audio.setsampwidth(SAMPLE_BYTES)
            audio.setframerate(self._sample_rate)
            audio.writeframes(pcm[:whole_samples])

    def _error_for_speaking(
        self, status: int, headers: Mapping[str, str], body: bytes, voice: str
    ) -> TemporaryError | ToolNotReadyError:
        """Sort a refused request: wait and retry, or stop with a hint to fix."""
        detail = _detail_of(body)
        known = _stop_for_known_code(status, detail)
        if known is not None:
            return known
        if status == 429 or status >= 500:
            # Too many requests at once, or a busy server: the manager waits (B93).
            return TemporaryError(
                f"ElevenLabs answered with status {status}: {detail.message}",
                _retry_time_of(headers),
            )
        return ToolNotReadyError(
            f"ElevenLabs refused the request (voice '{voice}', status {status}): {detail.message}",
            "check the voice and the other options of the speech synthesizer in settings.toml",
        )

    def _not_ready_for_voice(self, status: int, voice: str, body: bytes) -> ToolNotReadyError:
        detail = _detail_of(body)
        known = _stop_for_known_code(status, detail)
        if known is not None:
            return known
        if status in (400, 404):
            return ToolNotReadyError(
                f"ElevenLabs has no voice '{voice}' (option 'voice' or 'mood_voices')",
                "pick a voice id from your ElevenLabs voice list and put it in settings.toml",
            )
        return ToolNotReadyError(
            f"ElevenLabs answered the voice lookup with status {status}: {detail.message}",
            f"try again later, or {CHECK_CONNECTION}",
        )

    def _ask_for_readiness(self, path: str) -> tuple[int, Mapping[str, str], bytes]:
        """Send a readiness question; any trouble is "not ready", never another error kind."""
        try:
            return self._send(path, None, self._ready_timeout_seconds)
        except TemporaryError as error:
            raise ToolNotReadyError(str(error), CHECK_CONNECTION) from error

    def _send(
        self, path: str, payload: Mapping[str, object] | None, timeout_seconds: float
    ) -> tuple[int, Mapping[str, str], bytes]:
        """Send one request and give back the status, headers and body, whatever the status is.

        A GET when there is no payload, else a POST of the payload as JSON.
        Raises ToolNotReadyError when there is no key or ElevenLabs cannot be reached,
        TemporaryError on a timeout or a connection that drops.
        """
        if not self._api_key:
            raise ToolNotReadyError(f"{KEY_VARIABLE} is not set", PUT_KEY_IN_ENV)
        if not _can_be_sent_as_a_key(self._api_key):
            # The message never holds the key: Python would quote it in its own error.
            raise ToolNotReadyError(
                f"{KEY_VARIABLE} has a character a key never has (a space, a line break or "
                "a curly quote)",
                BAD_KEY_FIX,
            )
        data = None if payload is None else json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(
            self._url + path,
            data=data,
            headers={"Content-Type": "application/json", "xi-api-key": self._api_key},
        )
        try:
            return self._exchange(request, timeout_seconds)
        except TimeoutError as error:
            raise _too_slow(timeout_seconds) from error
        except (ConnectionError, http.client.IncompleteRead) as error:
            raise TemporaryError("ElevenLabs dropped the connection while answering") from error
        except http.client.HTTPException as error:
            # What is left of HTTPException (a bad status line): not a drop, not ElevenLabs.
            raise ToolNotReadyError(
                f"the server at {self._url} does not speak HTTP", CHECK_CONNECTION
            ) from error
        except urllib.error.URLError as error:
            if isinstance(error.reason, TimeoutError):
                raise _too_slow(timeout_seconds) from error
            if _is_a_dropped_connection(error.reason):
                # urllib wraps a drop while the request is still being sent in a URLError.
                raise TemporaryError("ElevenLabs dropped the connection while answering") from error
            raise ToolNotReadyError(
                f"ElevenLabs cannot be reached at {self._url}", CHECK_CONNECTION
            ) from error

    @staticmethod
    def _exchange(
        request: urllib.request.Request, timeout_seconds: float
    ) -> tuple[int, Mapping[str, str], bytes]:
        """Do the request and read the whole answer, an error answer too.

        Kept apart from `_send` so that every read, the error body's as well, falls under
        the one set of timeout and dropped-connection handling there.
        """
        try:
            with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
                return response.status, dict(response.headers), response.read()
        except urllib.error.HTTPError as error:
            # An answer with an error status is still an answer: the caller decides on it.
            with error:
                return error.code, dict(error.headers), error.read()


def _can_be_sent_as_a_key(key: str) -> bool:
    """Printable ASCII with no space: the only characters a header can carry safely."""
    return key.isascii() and key.isprintable() and " " not in key


def _is_a_dropped_connection(reason: object) -> bool:
    """True for a connection that was made and then lost (reset, broken pipe, aborted).

    A refused connection is also a ConnectionError, but nothing is listening: that is
    "cannot be reached", not a drop.
    """
    return isinstance(reason, ConnectionError) and not isinstance(reason, ConnectionRefusedError)


@dataclass(frozen=True)
class _Detail:
    """What ElevenLabs said about an error: its short code and its message."""

    code: str
    message: str


def _detail_of(body: bytes) -> _Detail:
    """Read an error body in either shape ElevenLabs uses; fall back to the start of the body.

    Newer: `{"detail": {"code": "quota_exceeded", "message": ...}}`.
    Older: `{"detail": {"status": "quota_exceeded", "message": ...}}`, where `status` is the code.
    ElevenLabs' own help says to go by this code, not by the HTTP status number.
    """
    try:
        detail = json.loads(body)["detail"]
        if isinstance(detail, str):
            return _Detail("", detail)
        code = detail.get("code")
        if not isinstance(code, str):
            code = detail.get("status")
        return _Detail(code if isinstance(code, str) else "", str(detail["message"]))
    except json.JSONDecodeError, KeyError, TypeError, AttributeError, UnicodeDecodeError:
        return _Detail("", body[:200].decode("utf-8", errors="replace"))


def _bad_key_stop(message: str) -> ToolNotReadyError:
    """The one place that says the key is not accepted."""
    return ToolNotReadyError(f"ElevenLabs does not accept the key: {message}", BAD_KEY_FIX)


def _stop_for_known_code(status: int, detail: _Detail) -> ToolNotReadyError | None:
    """A stop for an error whose code ElevenLabs documents, decided by the code before the status.

    Out of credits is never a temporary wait: the owner has to wait for the monthly reset or
    upgrade. Returns None for a code not known here; the caller then goes by the status.
    """
    if detail.code == "quota_exceeded":
        return ToolNotReadyError(
            f"ElevenLabs refused the request: {detail.message}",
            "the ElevenLabs credits are used up: wait for the monthly reset or upgrade the plan",
        )
    if detail.code == "detected_unusual_activity":
        return ToolNotReadyError(
            f"ElevenLabs blocked free use (detected_unusual_activity): {detail.message}",
            "ElevenLabs blocked free use from this account or network; read its message above",
        )
    if detail.code == "paid_plan_required":
        return ToolNotReadyError(f"ElevenLabs refused the voice: {detail.message}", PAID_PLAN_FIX)
    if detail.code == "invalid_api_key" or status == 401:
        return _bad_key_stop(detail.message)
    return None


def _retry_time_of(headers: Mapping[str, str]) -> datetime | None:
    """When the answer's `Retry-After` header (in seconds) says to try again, else None."""
    wait = {name.lower(): value for name, value in headers.items()}.get("retry-after")
    if wait is None or not wait.isdigit():
        return None
    return datetime.now(UTC) + timedelta(seconds=int(wait))


def _too_slow(timeout_seconds: float) -> TemporaryError:
    return TemporaryError(f"ElevenLabs did not answer in {timeout_seconds:g} seconds")
