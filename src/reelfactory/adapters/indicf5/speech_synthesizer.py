"""The IndicF5 voice: speaks a line by running `say.py` in its own folder.

It is a separate program with its own Python environment, so its libraries are no engine
dependency. Each line is one run, so nothing stays loaded.

The profile's options:
- `folder` (required): the folder that holds `say.py`, its `.venv` and its models.
- `mood_tags`: `["warm = warmly"]`, which of the voice's moods speaks a mood of the brief.
  A mood that is not listed is spoken in the voice's own default mood.
- `timeout_seconds`: how long one line may take.
"""

import subprocess
from pathlib import Path

from reelfactory.domain.errors import TemporaryError, ToolNotReadyError, UnknownError

LINES_OF_OUTPUT_IN_AN_ERROR = 12


def _read_mood_tags(entries: list[str]) -> dict[str, str]:
    """Turn `["warm = warmly"]` into `{"warm": "warmly"}`; raise ValueError for a bad entry."""
    if not isinstance(entries, list):
        raise ValueError("option 'mood_tags' must be a list of text like \"mood = tag\"")
    tags: dict[str, str] = {}
    for entry in entries:
        if not isinstance(entry, str):
            raise ValueError(f"option 'mood_tags': '{entry}' must look like \"mood = tag\"")
        mood, _, tag = (part.strip().lower() for part in entry.partition("="))
        if not mood or not tag:
            raise ValueError(f"option 'mood_tags': '{entry}' must look like \"mood = tag\"")
        if mood in tags:
            raise ValueError(f"option 'mood_tags': the mood '{mood}' is listed more than once")
        tags[mood] = tag
    return tags


class IndicF5SpeechSynthesizer:
    """Speaks with the local IndicF5 voice."""

    def __init__(
        self, folder: str, mood_tags: list[str] | None = None, timeout_seconds: float = 600
    ) -> None:
        if not isinstance(folder, str) or not folder.strip():
            raise ValueError("option 'folder' must be the folder that holds say.py")
        if isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, int | float):
            raise ValueError("option 'timeout_seconds' must be a number")
        if timeout_seconds <= 0:
            raise ValueError("option 'timeout_seconds' must be more than 0")
        self._folder = Path(folder).expanduser()
        self._mood_tags = _read_mood_tags([] if mood_tags is None else mood_tags)
        self._timeout_seconds = timeout_seconds
        self._python = self._folder / ".venv" / "bin" / "python"

    def tag_for_mood(self, mood: str | None) -> str | None:
        """The voice's own mood for a mood of the brief, or None when it is not listed."""
        return None if mood is None else self._mood_tags.get(mood.strip().lower())

    def text_to_send(self, spoken_text: str, mood: str | None) -> str:
        """The line with its mood's tag in front, when the mood has one."""
        tag = self.tag_for_mood(mood)
        return spoken_text if tag is None else f"[{tag}] {spoken_text}"

    def speak(self, spoken_text: str, mood: str | None, output_path: Path) -> bool:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.unlink(missing_ok=True)  # an old file must not look like a new one
        text = self.text_to_send(spoken_text, mood)
        try:
            done = subprocess.run(
                [str(self._python), "say.py", "-o", str(output_path.resolve()), "--", text],
                cwd=self._folder,
                capture_output=True,
                encoding="utf-8",
                errors="replace",
                timeout=self._timeout_seconds,
                check=False,
            )
        except FileNotFoundError as error:
            raise self._not_ready() from error
        except subprocess.TimeoutExpired as error:
            raise TemporaryError(
                f"the IndicF5 voice did not finish in {self._timeout_seconds:g} seconds"
            ) from error
        if done.returncode != 0:
            last_lines = (done.stderr or done.stdout).strip().splitlines()
            raise UnknownError(
                "the IndicF5 voice failed:\n" + "\n".join(last_lines[-LINES_OF_OUTPUT_IN_AN_ERROR:])
            )
        return output_path.is_file()

    def check_ready(self) -> None:
        """Only look for the program: a test line would load the whole model."""
        if not self._python.is_file() or not (self._folder / "say.py").is_file():
            raise self._not_ready()

    def release(self) -> None:
        """Nothing stays loaded: each line is a program that ends."""

    def _not_ready(self) -> ToolNotReadyError:
        return ToolNotReadyError(
            f"the IndicF5 voice is not in {self._folder}",
            "check the option 'folder' in settings.toml, and run `uv sync` in that folder",
        )
