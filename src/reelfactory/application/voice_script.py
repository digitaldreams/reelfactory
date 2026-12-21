"""The voice script: the whole reel's spoken text in one piece, to paste into a voice website.

Some voices can be used on a tool's website but not through its API (README 122). This writes
every line exactly as the profile's voice would get it: numbers as words, the mood's tag in place.
Between two lines comes the profile's `[voice_script] line_break`, so the voice pauses there.
Nothing is spoken and no file is written.
"""

from reelfactory.domain.brief import Brief
from reelfactory.ports.speech_synthesizer import SpeechSynthesizer
from reelfactory.ports.text_normalizer import TextNormalizer


def write_voice_script(
    brief: Brief,
    text_normalizer: TextNormalizer,
    speech_synthesizer: SpeechSynthesizer,
    line_break: str,
) -> str:
    """Every scene's line in brief order, with `line_break` between two lines."""
    lines = [
        speech_synthesizer.text_to_send(text_normalizer.to_spoken(scene.line).text, scene.mood)
        for scene in brief.scenes
    ]
    return line_break.join(lines)
