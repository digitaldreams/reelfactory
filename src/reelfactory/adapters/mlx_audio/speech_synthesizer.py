"""The mlx-audio voice: speaks a line with a model that runs in its own Python.

mlx-audio lives in `~/mlx-audio` with its own Python, so no voice library is an engine
dependency (as with ComfyUI and IndicF5). The engine starts the program itself when the first
line is spoken (on a free port, for this Mac only, offline) and stops it in `release()`, so
nothing stays running and the memory is free for the next station (decision 149).

The profile's options (all optional):
- `folder`: where mlx-audio is installed (its `.venv` and its `models/` are inside).
- `model`: the name of a folder inside `<folder>/models/`.
- `voice`: the voice used when a mood has no voice of its own.
- `mood_voices`: `["curious = Hugh"]`, which voice speaks a mood.
- `nearest_moods`: `["softly = warmly"]`, a mood the voice lacks borrows another mood's voice.
- `language`: the language sent with a line; empty means none is sent.
- `seed`: a whole number from 0 that makes the voice repeatable; none means a new one each time.
- `timeout_seconds`: how long to wait for one line.
- `start_timeout_seconds`: how long to wait for the program to start.
"""

import json
import time
from collections.abc import Callable
from pathlib import Path

from reelfactory.adapters.mlx_audio import web
from reelfactory.domain.errors import TemporaryError, ToolNotReadyError
from reelfactory.programs.local_server import (
    CannotStartError,
    LocalServer,
    LocalServerError,
    find_free_port,
)

SETUP_HINT = "follow docs/setup.md section 2"
WEIGHTS_SUFFIX = ".safetensors"
ENDING_WAIT_SECONDS = 2.0  # how long a program that broke an answer may take to end
ENDING_POLL_SECONDS = 0.1
LOG_LINES_IN_AN_ERROR = 12
LOG_LINES_TO_SEARCH = 200


def _is_number(value: object) -> bool:
    """A number, but not True or False (in Python a bool is also an int)."""
    return isinstance(value, int | float) and not isinstance(value, bool)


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


def _check_text(option: str, value: object) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"option '{option}' must be text that is not empty")


def _check_model_name(model: str) -> None:
    """The model is one folder name inside `models/`, so it cannot lead anywhere else."""
    if "/" in model or "\\" in model or ".." in model:
        raise ValueError(
            "option 'model' must be a folder name inside the models folder: "
            "no '/', no '\\' and no '..'"
        )


class MlxAudioSpeechSynthesizer:
    """Speaks with a model served by mlx-audio, a program this adapter starts and stops."""

    def __init__(
        self,
        folder: str = "~/mlx-audio",
        model: str = "phonon-31m-en",
        voice: str = "Hugh",
        mood_voices: list[str] | None = None,
        nearest_moods: list[str] | None = None,
        language: str = "",
        seed: int | None = None,
        timeout_seconds: float = 180,
        start_timeout_seconds: float = 60,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        """`sleep` is only for tests, so the short waits need not really happen."""
        for option, text in (("folder", folder), ("model", model), ("voice", voice)):
            _check_text(option, text)
        _check_model_name(model)
        if not isinstance(language, str):
            raise ValueError("option 'language' must be text (empty means none is sent)")
        if seed is not None and (not isinstance(seed, int) or isinstance(seed, bool) or seed < 0):
            raise ValueError("option 'seed' must be a whole number from 0")
        for option, seconds in (
            ("timeout_seconds", timeout_seconds),
            ("start_timeout_seconds", start_timeout_seconds),
        ):
            if not _is_number(seconds) or seconds <= 0:
                raise ValueError(f"option '{option}' must be a number above zero")
        self._folder = Path(folder).expanduser()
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
        self._language = language
        self._seed = seed
        self._timeout_seconds = timeout_seconds
        self._start_timeout_seconds = start_timeout_seconds
        self._sleep = sleep
        self._server = LocalServer(
            "reelfactory-mlx-audio-", "mlx-audio.log", start_timeout_seconds, sleep
        )
        self._url = ""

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

    def text_to_send(self, spoken_text: str, mood: str | None) -> str:
        """The line as it is: a mood is shown by its voice, not by a tag in the text."""
        return spoken_text

    def speak(self, spoken_text: str, mood: str | None, output_path: Path) -> bool:
        """Say the line into `output_path` as a WAV; False when the sound has nothing in it.

        A refusal (a wrong voice or model) is ToolNotReadyError and is never asked again. A
        program that ended, or that did not answer in time, is started again and asked once
        more; the second failure is a TemporaryError (B93).
        """
        voice = self.voice_for_mood(mood)
        body = self._request_body(self.text_to_send(spoken_text, mood), voice)
        why_it_failed = ""
        for _try in range(2):
            self._start_when_not_running()
            try:
                sound = web.post_speech(f"{self._url}/v1/audio/speech", body, self._timeout_seconds)
            except web.NoAnswerError as error:
                why_it_failed = str(error)
            except web.BrokenAnswerError as error:
                why_it_failed = self._explain_broken_answer(error, voice)
            except web.ErrorAnswerError as error:
                raise self._refusal_for(error, voice) from error
            else:
                return self._write_if_sound(sound, output_path)
            self._server.stop()  # a fresh program, folder and port for the next try
        raise TemporaryError(f"mlx-audio stopped twice while speaking a line: {why_it_failed}")

    def release(self) -> None:
        """End the program and delete its folder. Raises nothing; the next line starts it again."""
        self._server.stop()

    # --- starting --------------------------------------------------------------------------

    def _start_when_not_running(self) -> None:
        if self._server.is_running():
            return
        temp = self._server.make_folder()  # also ends what an earlier program left behind
        port = find_free_port()
        self._url = f"http://127.0.0.1:{port}"
        try:
            self._server.start(
                self._command(temp, port),
                working_folder=temp,
                environment={"HF_HUB_OFFLINE": "1"},
                answer_url=f"{self._url}/v1/models",
            )
        except CannotStartError as error:
            raise ToolNotReadyError(
                f"mlx-audio cannot be started from {self._folder}: {error.reason}",
                "check the option 'folder' in settings.toml, and follow docs/setup.md section 2",
            ) from error
        except LocalServerError as error:
            raise ToolNotReadyError(
                f"mlx-audio {error.reason}. The last lines of its log:\n{error.log_end}",
                "check the mlx-audio install (docs/setup.md section 2) and the option 'folder'",
            ) from error

    def _command(self, temp: Path, port: int) -> list[str]:
        """Only this Mac may ask, and no website: mlx-audio allows every one unless told."""
        return [
            str(self._folder / ".venv" / "bin" / "python"),
            *("-m", "mlx_audio.server"),
            *("--host", "127.0.0.1", "--port", str(port)),
            *("--log-dir", str(temp / "logs")),
            *("--allowed-origins", f"http://127.0.0.1:{port}"),
        ]

    # --- one line --------------------------------------------------------------------------

    def _request_body(self, text: str, voice: str) -> bytes:
        """No `temperature`, `instruct` or `speed`: the model's own ways stay as they are."""
        request: dict[str, object] = {
            "model": str(self._model_folder()),
            "input": text,
            "voice": voice,
            "response_format": "wav",  # the answer is MP3 unless asked; a WAV has true lengths
        }
        if self._language:
            request["lang_code"] = self._language
        if self._seed is not None:
            request["seed"] = self._seed
        return json.dumps(request).encode("utf-8")

    def _explain_broken_answer(self, broken: web.BrokenAnswerError, voice: str) -> str:
        """An answer cut off. A program still running refused this line: it never works.

        A program that ended is the same as a lost connection: the caller starts it again.
        """
        waited = 0.0
        while self._server.is_running() and waited < ENDING_WAIT_SECONDS:
            self._sleep(ENDING_POLL_SECONDS)
            waited += ENDING_POLL_SECONDS
        if not self._server.is_running():
            return str(broken)
        raise ToolNotReadyError(
            f"mlx-audio refused the line (voice '{voice}', model '{self._model}'): "
            f"{self._error_line_of_log()}",
            "pick a voice of the model (reel doctor lists them) and check the options "
            "'voice' and 'model'",
        )

    def _error_line_of_log(self) -> str:
        """The last log line that holds `Error:` (its start kept), else the end of the log."""
        lines = self._server.log_end(LOG_LINES_TO_SEARCH).splitlines()
        for line in reversed(lines):
            if "Error:" in line:
                return line.strip()[: web.LONGEST_SERVER_TEXT]
        last_lines = "\n".join(lines[-LOG_LINES_IN_AN_ERROR:])
        return last_lines[-web.LONGEST_SERVER_TEXT :] or "its log says nothing"

    def _refusal_for(
        self, error: web.ErrorAnswerError, voice: str
    ) -> ToolNotReadyError | TemporaryError:
        """HTTP errors: a 4xx, and a model that will not load, are refusals; other 5xx pass."""
        words = f"mlx-audio answered HTTP {error.status}: {error.words}"
        if "Failed to load model" in error.words:
            return ToolNotReadyError(
                words,
                f"check the option 'model' and the folder {self._folder / 'models'} "
                "(docs/setup.md section 2)",
            )
        if error.status == 400:
            return ToolNotReadyError(
                f"mlx-audio refused the line (voice '{voice}', model '{self._model}'): "
                f"{error.words}",
                "pick a voice of the model (reel doctor lists them) and check the options "
                "'voice' and 'model'",
            )
        if 400 <= error.status < 500:
            return ToolNotReadyError(words, "check the options of the voice in settings.toml")
        return TemporaryError(words)

    def _write_if_sound(self, wav: bytes, output_path: Path) -> bool:
        """Write the file only when the WAV holds sound; never a partial or empty file."""
        if not _wav_has_sound(wav):
            return False
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(wav)
        return True

    def check_ready(self) -> None:
        """Name the first missing part, then any voice the model lacks. Starts nothing (B118)."""
        for what, option, path in self._needed_parts():
            if not path.exists():
                raise ToolNotReadyError(
                    f"mlx-audio is not ready: {what} is missing: {path}",
                    f"{SETUP_HINT}, or check the option '{option}' in settings.toml",
                )
        known = self._voices_of_model()
        if known is None:
            return  # this model cannot tell its voices; docs/setup.md warns of it
        by_small_letters = {name.lower() for name in known}
        lacking = [v for v in self._voices_used() if v.lower() not in by_small_letters]
        if lacking and not known:
            raise ToolNotReadyError(
                f"the model '{self._model}' has no voice files in "
                f"{self._model_folder() / 'voices'}",
                f"{SETUP_HINT}, or check the option 'model' in settings.toml",
            )
        if lacking:
            raise ToolNotReadyError(
                f"the model '{self._model}' has no voice named "
                + ", ".join(f"'{voice}'" for voice in lacking)
                + "; its voices are: "
                + ", ".join(sorted(known)),
                "pick voices from that list for the options 'voice' and 'mood_voices'",
            )

    def _model_folder(self) -> Path:
        return self._folder / "models" / self._model

    def _needed_parts(self) -> list[tuple[str, str, Path]]:
        model_folder = self._model_folder()
        return [
            ("its Python", "folder", self._folder / ".venv" / "bin" / "python"),
            ("the model's config.json", "model", model_folder / "config.json"),
            ("the model's weights", "model", model_folder / f"model{WEIGHTS_SUFFIX}"),
        ]

    def _voices_of_model(self) -> list[str] | None:
        """The voices the model lists as they are written, or None when it does not say.

        A `voices/` folder wins; otherwise `talker_config.spk_id` in `config.json`.
        """
        voices_folder = self._model_folder() / "voices"
        if voices_folder.is_dir():
            return [
                path.name.removesuffix(WEIGHTS_SUFFIX)
                for path in voices_folder.iterdir()
                if path.name.endswith(WEIGHTS_SUFFIX)
            ]
        config_path = self._model_folder() / "config.json"
        try:
            config = json.loads(config_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            raise self._broken_config(config_path, str(error)) from error
        if not isinstance(config, dict):
            raise self._broken_config(config_path, "it is not a JSON object")
        talker = config.get("talker_config")
        spk_id = talker.get("spk_id") if isinstance(talker, dict) else None
        if isinstance(spk_id, dict):
            return [str(name) for name in spk_id]
        return None

    def _broken_config(self, path: Path, why: str) -> ToolNotReadyError:
        return ToolNotReadyError(
            f"mlx-audio is not ready: the model's config.json cannot be read: {path} ({why})",
            f"{SETUP_HINT}, or check the option 'model' in settings.toml",
        )

    def _voices_used(self) -> list[str]:
        """The default voice and every mood voice, each once (no matter the case)."""
        unique: dict[str, str] = {}
        for voice in [self._default_voice, *self._mood_voices.values()]:
            unique.setdefault(voice.lower(), voice)
        return list(unique.values())


def _wav_has_sound(wav: bytes) -> bool:
    """True when this is a WAV whose `data` chunk is not empty.

    The chunks are walked by hand, because Python's `wave` refuses WAV kinds (like 32-bit
    float) that are good sound.
    """
    if wav[:4] != b"RIFF" or wav[8:12] != b"WAVE":
        return False
    position = 12
    while position + 8 <= len(wav):
        kind = wav[position : position + 4]
        size = int.from_bytes(wav[position + 4 : position + 8], "little")
        if kind == b"data":
            return min(size, len(wav) - position - 8) > 0
        position += 8 + size + (size % 2)  # chunks are padded to an even size
    return False
