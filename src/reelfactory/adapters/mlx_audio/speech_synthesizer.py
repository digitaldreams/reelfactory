"""The mlx-audio voice: speaks a line with a model that runs in its own Python.

mlx-audio lives in `~/mlx-audio` with its own Python, so no voice library is an engine
dependency (as with ComfyUI and IndicF5). In this part the voice only reads and checks its
options and checks that it is ready; it starts nothing and cannot speak yet.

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
from pathlib import Path

from reelfactory.domain.errors import ToolNotReadyError

SETUP_HINT = "follow docs/setup.md section 2"
WEIGHTS_SUFFIX = ".safetensors"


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
    """Speaks with a model served by mlx-audio (speaking comes in a later task)."""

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
    ) -> None:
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
        raise ToolNotReadyError(
            "the mlx-audio voice cannot speak yet", "speaking is built in task T19.2b"
        )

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

    def release(self) -> None:
        """Nothing is started yet, so there is nothing to stop. Raises nothing."""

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
