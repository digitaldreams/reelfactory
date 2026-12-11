"""Frames, sound and targets for the finisher tests, small and made on the spot.

Tests import this module by its plain name: pytest puts the `tests` folder on the path.
"""

import math
import random
import struct
import tomllib
import wave
from pathlib import Path

from PIL import Image

from reelfactory.domain.media import FinishTargets
from reelfactory.domain.project_layout import frame_file_name

SOUND_RATE = 24000  # like the voice: lower than the 48 kHz the finisher writes
SAMPLE_SETTINGS = Path(__file__).parents[1] / "profiles" / "sample" / "settings.toml"


def sample_targets() -> FinishTargets:
    """The targets the sample profile's `[finish]` table asks for, read from the file itself."""
    settings = tomllib.loads(SAMPLE_SETTINGS.read_text(encoding="utf-8"))
    return FinishTargets(**settings["finish"])


def targets_of(
    loudness_lufs: float | None = None,
    true_peak_dbtp: float | None = None,
    max_megabytes: float | None = None,
) -> FinishTargets:
    """The sample profile's targets, with only the values a test changes replaced."""
    changes = {
        "loudness_lufs": loudness_lufs,
        "true_peak_dbtp": true_peak_dbtp,
        "max_megabytes": max_megabytes,
    }
    wanted = {name: value for name, value in changes.items() if value is not None}
    return sample_targets().model_copy(update=wanted)


def write_frames(folder: Path, count: int, width: int, height: int, noisy: bool = False) -> None:
    """Write `frame-000001.png` and on: a bright bar that moves, so the picture is not still.

    `noisy` frames hold random grain, which no encoder can squeeze: a video that must be shrunk.
    """
    folder.mkdir(parents=True, exist_ok=True)
    for number in range(1, count + 1):
        if noisy:
            picture = Image.effect_noise((width, height), 80).convert("RGB")
        else:
            picture = Image.new("RGB", (width, height), (30, 60, 120))
        bar_left = (number * 7) % max(width - 20, 1)
        picture.paste((240, 200, 40), (bar_left, height // 4, bar_left + 20, height // 2))
        picture.save(folder / frame_file_name(number))


def write_tone(path: Path, seconds: float, amplitude: float) -> None:
    """Write a 440 Hz tone as a mono WAV; `amplitude` is from 0 to 1 of full scale."""
    samples = [
        round(amplitude * 32767 * math.sin(2 * math.pi * 440 * n / SOUND_RATE))
        for n in range(round(seconds * SOUND_RATE))
    ]
    with wave.open(str(path), "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(SOUND_RATE)
        audio.writeframes(struct.pack(f"<{len(samples)}h", *samples))


def write_loud_bursts(path: Path, seconds: float) -> None:
    """Write speech-like bursts of random noise, loud enough to peak above 0 dBTP once corrected.

    A burst of 0.1 s, then 0.2 s at a twentieth of its level, over and over. The noise is
    seeded, so every run makes the same sound.
    """
    generator = random.Random(1)
    burst_samples = round(0.1 * SOUND_RATE)
    samples: list[int] = []
    for n in range(round(seconds * SOUND_RATE)):
        level = 0.6 if (n // burst_samples) % 3 == 0 else 0.03
        samples.append(round(32767 * level * generator.uniform(-1, 1)))
    with wave.open(str(path), "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(SOUND_RATE)
        audio.writeframes(struct.pack(f"<{len(samples)}h", *samples))
