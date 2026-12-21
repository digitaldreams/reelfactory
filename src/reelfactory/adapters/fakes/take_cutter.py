"""A fake take cutter: its "take" is a text file that says how long it is and where it pauses."""

from pathlib import Path

from reelfactory.adapters.fakes.fake_tool import FakeTool
from reelfactory.domain.errors import ToolNotReadyError, UnknownError
from reelfactory.domain.media import TakeSound


class FakeTakeCutter(FakeTool):
    """Reads the take as the JSON of a `TakeSound`, and writes each piece as its two times."""

    def __init__(self, take: Path) -> None:
        super().__init__()
        self._take = take

    def check_ready(self) -> None:
        super().check_ready()
        if not self._take.is_file():
            raise ToolNotReadyError(f"there is no voice take at {self._take}", "put one there")

    def listen(self, quiet_level: float, shortest_pause_seconds: float) -> TakeSound:
        self._start_work("listen", quiet_level, shortest_pause_seconds)
        try:
            sound = TakeSound.model_validate_json(self._take.read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            raise UnknownError(f"{self._take.name} is not a take this fake can read") from error
        long_enough = tuple(
            pause for pause in sound.pauses if pause.seconds >= shortest_pause_seconds
        )
        return TakeSound(total_seconds=sound.total_seconds, pauses=long_enough)

    def cut(self, start: float, end: float, output_path: Path) -> None:
        self._start_work("cut", start, end, output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(f"{start:.2f} to {end:.2f}", encoding="utf-8")
