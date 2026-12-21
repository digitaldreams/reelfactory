"""A fake voice: writes the text as a placeholder file, and refuses any digit."""

from pathlib import Path

from reelfactory.adapters.fakes.fake_tool import FakeMaker


class FakeSpeechSynthesizer(FakeMaker):
    def text_to_send(self, spoken_text: str, mood: str | None) -> str:
        return spoken_text

    def speak(self, spoken_text: str, mood: str | None, output_path: Path) -> bool:
        self._start_work("speak", spoken_text, mood, output_path)
        if any(character.isdigit() for character in spoken_text):
            raise ValueError(f"a voice never receives digits: {spoken_text!r}")
        if self._makes_nothing_now():
            return False
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(spoken_text.encode("utf-8"))
        return True
