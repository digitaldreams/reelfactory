"""Tests for the voice script (README 122): the whole reel's spoken text in one piece."""

from sample_project import FRONT

from reelfactory.adapters.elevenlabs import ElevenLabsSpeechSynthesizer
from reelfactory.adapters.english import EnglishTextNormalizer
from reelfactory.adapters.fakes import FakeSpeechSynthesizer
from reelfactory.application.brief_reader import read_brief
from reelfactory.application.voice_script import write_voice_script
from reelfactory.domain.brief import Brief


def brief_with(*lines_and_moods: tuple[str, str | None]) -> Brief:
    scenes = ""
    for number, (line, mood) in enumerate(lines_and_moods, start=1):
        mood_line = "" if mood is None else f"- Mood: {mood}\n"
        scenes += f"## Scene {number}\n- Line: {line}\n{mood_line}- Picture: A ship\n\n"
    return read_brief(FRONT + "\n" + scenes)


def test_every_line_is_there_once_in_order_with_its_number_words_and_tag() -> None:
    brief = brief_with(
        ("It costs 350 dollars.", "excited"), ("Wait one minute.", None), ("Try it.", "warm")
    )
    voice = ElevenLabsSpeechSynthesizer(
        voice="a-voice", mood_tags=["excited = [excited]", "warm = [warmly]"]
    )

    script = write_voice_script(brief, EnglishTextNormalizer(), voice, " | ")

    assert script == (
        "[excited] It costs three hundred and fifty dollars. | Wait one minute. | [warmly] Try it."
    )


def test_nothing_is_spoken() -> None:
    voice = FakeSpeechSynthesizer()

    write_voice_script(brief_with(("One line.", None)), EnglishTextNormalizer(), voice, "\n")

    assert voice.calls == []
