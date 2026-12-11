"""Frames, sound and targets for the finisher tests, small and made on the spot.

Tests import this module by its plain name: pytest puts the `tests` folder on the path.
"""

import json
import math
import random
import re
import struct
import subprocess
import tomllib
import wave
from dataclasses import dataclass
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
    true_peak_limit_dbtp: float | None = None,
    max_megabytes: float | None = None,
) -> FinishTargets:
    """The sample profile's targets, with only the values a test changes replaced."""
    changes = {
        "loudness_lufs": loudness_lufs,
        "true_peak_dbtp": true_peak_dbtp,
        "true_peak_limit_dbtp": true_peak_limit_dbtp,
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


def write_peaky_voice(path: Path, seconds: float) -> None:
    """Write quiet speech-like bursts with sharp peaks, a little like phonon's voice.

    Before finishing it measures about -20 to -21 LUFS with a peak near -3 dBTP, so one steady
    gain to -14 LUFS would push the peaks 3 dB over 0 dBFS.
    Each 0.15 s burst of noise at 0.17 starts with a sharp 0.55 click;
    the noise is seeded, so every run makes the same sound.
    """
    generator = random.Random(2)
    burst_samples = round(0.15 * SOUND_RATE)
    samples: list[int] = []
    for n in range(round(seconds * SOUND_RATE)):
        position = n % (2 * burst_samples)
        if position >= burst_samples:
            level = 0.0
        elif position < 4:
            level = 0.55
        else:
            level = 0.17 * generator.uniform(-1, 1)
        samples.append(round(32767 * level))
    with wave.open(str(path), "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(SOUND_RATE)
        audio.writeframes(struct.pack(f"<{len(samples)}h", *samples))


def write_smooth_bursts(path: Path, seconds: float) -> None:
    """Write a quiet sine with louder sine bursts: no clicks, so true peak equals sample peak.

    Its peaks sit 6 dB over a steady sine's average, so a limiter ceiling under the target
    does not shave it, so there is unused peak room for the ceiling to rise into.
    """
    burst_samples = round(0.15 * SOUND_RATE)
    samples: list[int] = []
    for n in range(round(seconds * SOUND_RATE)):
        level = 0.2 if (n // burst_samples) % 2 == 0 else 0.05
        samples.append(round(32767 * level * math.sin(2 * math.pi * 220 * n / SOUND_RATE)))
    with wave.open(str(path), "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(SOUND_RATE)
        audio.writeframes(struct.pack(f"<{len(samples)}h", *samples))


@dataclass(frozen=True)
class Measured:
    """What the test found in a finished video, with its own ffprobe and ffmpeg calls."""

    megabytes: float
    lufs: float
    true_peak: float
    width: int
    height: int
    frame_rate: str


def measure(video: Path) -> Measured:
    """Measure with ffprobe and ffmpeg's `ebur128` filter, a different path from the finisher's."""
    probe = subprocess.run(
        [
            *("ffprobe", "-v", "error", "-select_streams", "v:0", "-of", "json"),
            *("-show_entries", "stream=width,height,r_frame_rate", str(video)),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    stream = json.loads(probe.stdout)["streams"][0]
    listened = subprocess.run(
        [
            *("ffmpeg", "-hide_banner", "-nostdin", "-i", str(video)),
            *("-af", "ebur128=peak=true", "-f", "null", "-"),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    summary = listened.stderr.rsplit("Summary:", 1)[1]
    lufs = re.search(r"I:\s+(-?[\d.]+) LUFS", summary)
    peak = re.search(r"Peak:\s+(-?[\d.]+) dBFS", summary)
    assert lufs is not None
    assert peak is not None
    return Measured(
        megabytes=video.stat().st_size / 1_000_000,
        lufs=float(lufs.group(1)),
        true_peak=float(peak.group(1)),
        width=stream["width"],
        height=stream["height"],
        frame_rate=stream["r_frame_rate"],
    )
