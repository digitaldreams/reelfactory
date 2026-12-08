"""Builds a test WAV from known parts, so the right word timings are known exactly (decision 49).

A stretch of tone stands for speech and a stretch of silence for a pause. Nothing is guessed:
the test says when each phrase starts and ends because it laid them out.
"""

import math
import struct
import wave
from dataclasses import dataclass
from pathlib import Path

FRAME_RATE = 24000
LEAD_SECONDS = 0.1  # quiet before the first phrase and after the last


@dataclass(frozen=True)
class Spoken:
    """One stretch of tone, as the aligner should find it."""

    start: float
    end: float


def write_wav(
    path: Path, parts: list[tuple[str, float]], channels: int = 1, width: int = 2
) -> None:
    """Write `("tone", seconds)` and `("silence", seconds)` parts one after another."""
    frames: list[int] = []
    for kind, seconds in parts:
        count = round(seconds * FRAME_RATE)
        if kind == "tone":
            frames += [
                round(0.3 * 32767 * math.sin(2 * math.pi * 220 * n / FRAME_RATE))
                for n in range(count)
            ]
        else:
            frames += [0] * count
    with wave.open(str(path), "wb") as audio:
        audio.setnchannels(channels)
        audio.setsampwidth(width)
        audio.setframerate(FRAME_RATE)
        if width == 2:
            audio.writeframes(struct.pack(f"<{len(frames)}h", *frames) * channels)
        else:
            audio.writeframes(bytes((frame >> 8) + 128 for frame in frames) * channels)


def write_phrases(
    path: Path, phrase_seconds: list[float], pause_seconds: list[float]
) -> list[Spoken]:
    """Write phrases of tone with silent pauses between, and say where each phrase is."""
    assert len(pause_seconds) == len(phrase_seconds) - 1
    parts: list[tuple[str, float]] = [("silence", LEAD_SECONDS)]
    spoken: list[Spoken] = []
    clock = LEAD_SECONDS
    for position, seconds in enumerate(phrase_seconds):
        parts.append(("tone", seconds))
        spoken.append(Spoken(clock, clock + seconds))
        clock += seconds
        if position < len(pause_seconds):
            parts.append(("silence", pause_seconds[position]))
            clock += pause_seconds[position]
    parts.append(("silence", LEAD_SECONDS))
    write_wav(path, parts)
    return spoken
