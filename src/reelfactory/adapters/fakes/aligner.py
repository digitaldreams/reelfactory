"""A fake aligner: every word lasts the same short time, one after another."""

from pathlib import Path

from reelfactory.adapters.fakes.fake_tool import FakeTool
from reelfactory.domain.media import WordTiming

SECONDS_PER_WORD = 0.4


class FakeAligner(FakeTool):
    def align(self, audio_path: Path, spoken_text: str) -> tuple[WordTiming, ...]:
        self._start_work("align", audio_path, spoken_text)
        return tuple(
            WordTiming(
                word=word,
                start=position * SECONDS_PER_WORD,
                end=(position + 1) * SECONDS_PER_WORD,
            )
            for position, word in enumerate(spoken_text.split())
        )
