"""Tests for the Pillow renderer's sound mix: B55 (voice and effects only, no music)."""

import math
import wave
from array import array
from pathlib import Path

import pytest
from timeline_parts import entry_of, timeline_of

from reelfactory.adapters.pillow.mix import write_mix
from reelfactory.domain.errors import UnknownError
from reelfactory.domain.timeline import Sound, TimelineEntry

RATE = 8000
VOICE_LEVEL = 0.5  # the loudest point of each test tone, as a part of full scale
TOLERANCE = 0.01


def write_tone(
    path: Path,
    seconds: float,
    loudness: float = VOICE_LEVEL,
    rate: int = RATE,
    channels: int = 1,
    width: int = 2,
) -> None:
    """A steady tone (a square wave, so its level is exact) of `seconds` as a PCM WAV."""
    full_scale = 2 ** (8 * width - 1)
    frames = bytearray()
    for number in range(round(seconds * rate)):
        high = (number // 4) % 2 == 0
        value = round(loudness * full_scale) * (1 if high else -1)
        value = max(-full_scale, min(value, full_scale - 1))
        sample = value + 128 if width == 1 else value
        for _ in range(channels):
            frames += sample.to_bytes(width, "little", signed=width > 1)
    with wave.open(str(path), "wb") as audio:
        audio.setnchannels(channels)
        audio.setsampwidth(width)
        audio.setframerate(rate)
        audio.writeframes(bytes(frames))


def read_mix(path: Path) -> tuple[int, array[float]]:
    """The mix's rate, and its 16-bit samples as fractions of full scale."""
    with wave.open(str(path)) as audio:
        assert audio.getnchannels() == 1
        assert audio.getsampwidth() == 2
        raw = array("h", audio.readframes(audio.getnframes()))
        return audio.getframerate(), array("d", (value / 32768 for value in raw))


def loudness_between(samples: array[float], start: float, end: float) -> float:
    """The loudest sample between two seconds of the mix."""
    part = samples[round(start * RATE) : round(end * RATE)]
    return max(abs(sample) for sample in part)


def scene(
    folder: Path,
    number: int,
    start: float,
    length: float,
    voice_loudness: float = VOICE_LEVEL,
    **parts: object,
) -> TimelineEntry:
    write_tone(folder / f"{number}.wav", length, loudness=voice_loudness)
    entry = entry_of(number, start, length, folder)
    return entry.model_copy(update=parts)


def test_b55_the_mix_has_the_voice_where_the_timeline_puts_it_and_silence_elsewhere(
    tmp_path: Path,
) -> None:
    first = scene(tmp_path, 1, 0.0, 1.0)
    second = scene(tmp_path, 2, 2.0, 1.0)  # a pause of one second between the two scenes
    audio = tmp_path / "audio.wav"

    write_mix(timeline_of(first, second), 3.0, audio)

    rate, mix = read_mix(audio)
    assert rate == RATE
    assert len(mix) == 3 * RATE
    assert loudness_between(mix, 0.0, 1.0) == pytest.approx(VOICE_LEVEL, abs=TOLERANCE)
    assert loudness_between(mix, 1.0, 2.0) == 0
    assert loudness_between(mix, 2.0, 3.0) == pytest.approx(VOICE_LEVEL, abs=TOLERANCE)


def test_b55_a_sound_effect_comes_in_at_its_start_and_at_its_level_and_nothing_else_is_added(
    tmp_path: Path,
) -> None:
    effect_file = tmp_path / "pop.wav"
    write_tone(effect_file, 0.5, loudness=0.8)
    sound = Sound(file_path=effect_file, start=1.0, level=0.25)
    only_sound = scene(tmp_path, 1, 0.0, 3.0, voice_loudness=0.0, sounds=(sound,))
    audio = tmp_path / "audio.wav"

    write_mix(timeline_of(only_sound), 3.0, audio)

    _, mix = read_mix(audio)
    assert loudness_between(mix, 0.0, 1.0) == 0
    assert loudness_between(mix, 1.0, 1.5) == pytest.approx(0.8 * 0.25, abs=TOLERANCE)
    assert loudness_between(mix, 1.5, 3.0) == 0  # nothing after the effect: no music


def test_b55_an_effect_starts_from_its_scene_start_and_ends_with_the_video(
    tmp_path: Path,
) -> None:
    effect_file = tmp_path / "long.wav"
    write_tone(effect_file, 5.0, loudness=0.4)
    sound = Sound(file_path=effect_file, start=0.5, level=1.0)
    late_scene = scene(tmp_path, 1, 1.0, 1.0, voice_loudness=0.0, sounds=(sound,))
    audio = tmp_path / "audio.wav"

    write_mix(timeline_of(late_scene), 2.0, audio)

    _, mix = read_mix(audio)
    assert len(mix) == 2 * RATE
    assert loudness_between(mix, 1.0, 1.5) == 0
    assert loudness_between(mix, 1.5, 2.0) == pytest.approx(0.4, abs=TOLERANCE)


def test_132_a_long_sound_fades_out_and_ends_with_its_scene(tmp_path: Path) -> None:
    effect_file = tmp_path / "rain.wav"
    write_tone(effect_file, 5.0, loudness=0.4)
    sound = Sound(file_path=effect_file, start=0.0, level=1.0, fade_out_seconds=0.5)
    rainy = scene(tmp_path, 1, 0.0, 1.0, voice_loudness=0.0, sounds=(sound,))
    dry = scene(tmp_path, 2, 1.0, 1.0, voice_loudness=0.0)
    audio = tmp_path / "audio.wav"

    write_mix(timeline_of(rainy, dry), 2.0, audio)

    _, mix = read_mix(audio)
    assert loudness_between(mix, 0.0, 0.5) == pytest.approx(0.4, abs=TOLERANCE)
    assert 0 < loudness_between(mix, 0.9, 1.0) < 0.1
    assert loudness_between(mix, 1.0, 2.0) == 0


def test_b55_voice_and_effect_add_up_and_the_sum_is_cut_off_not_wrapped_round(
    tmp_path: Path,
) -> None:
    effect_file = tmp_path / "loud.wav"
    write_tone(effect_file, 1.0, loudness=0.9)
    sound = Sound(file_path=effect_file, start=0.0, level=1.0)
    loud = scene(tmp_path, 1, 0.0, 1.0, voice_loudness=0.9, sounds=(sound,))
    audio = tmp_path / "audio.wav"

    write_mix(timeline_of(loud), 1.0, audio)

    _, mix = read_mix(audio)
    assert max(mix) == pytest.approx(1.0, abs=0.001)
    assert min(mix) == -1.0


@pytest.mark.parametrize(
    ("rate", "channels", "width"),
    [(16000, 1, 2), (RATE, 2, 2), (RATE, 1, 1), (RATE, 1, 3), (RATE, 1, 4), (4000, 2, 3)],
    ids=["other-rate", "two-channels", "8-bit", "24-bit", "32-bit", "all-different"],
)
def test_b55_an_effect_in_another_format_is_converted_to_the_voice_format(
    tmp_path: Path, rate: int, channels: int, width: int
) -> None:
    effect_file = tmp_path / "other.wav"
    write_tone(effect_file, 1.0, loudness=0.6, rate=rate, channels=channels, width=width)
    sound = Sound(file_path=effect_file, start=0.0, level=1.0)
    entry = scene(tmp_path, 1, 0.0, 1.0, voice_loudness=0.0, sounds=(sound,))
    audio = tmp_path / "audio.wav"

    write_mix(timeline_of(entry), 1.0, audio)

    _, mix = read_mix(audio)
    assert len(mix) == RATE
    assert loudness_between(mix, 0.1, 0.9) == pytest.approx(0.6, abs=0.05)


def test_the_mix_follows_the_first_voice_format(tmp_path: Path) -> None:
    entry = scene(tmp_path, 1, 0.0, 1.0)
    write_tone(tmp_path / "1.wav", 1.0, rate=12000, width=3)
    audio = tmp_path / "audio.wav"

    write_mix(timeline_of(entry), 1.0, audio)

    with wave.open(str(audio)) as written:
        assert (written.getframerate(), written.getsampwidth(), written.getnchannels()) == (
            12000,
            3,
            1,
        )
        assert written.getnframes() == 12000


def test_a_file_that_is_not_a_wav_stops_with_its_name(tmp_path: Path) -> None:
    entry = scene(tmp_path, 1, 0.0, 1.0)
    (tmp_path / "1.wav").write_bytes(b"not sound")

    with pytest.raises(UnknownError, match=r"1\.wav"):
        write_mix(timeline_of(entry), 1.0, tmp_path / "audio.wav")


def test_a_sine_voice_survives_the_mix_unchanged(tmp_path: Path) -> None:
    """The voice is copied at full level: same rate and width means the same samples."""
    entry = scene(tmp_path, 1, 0.0, 0.1)
    voice = tmp_path / "1.wav"
    with wave.open(str(voice), "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(RATE)
        original = array("h", (round(9000 * math.sin(n / 7)) for n in range(RATE // 10)))
        audio.writeframes(original.tobytes())
    mixed = tmp_path / "audio.wav"

    write_mix(timeline_of(entry), 0.1, mixed)

    with wave.open(str(mixed)) as written:
        assert array("h", written.readframes(written.getnframes())) == original
