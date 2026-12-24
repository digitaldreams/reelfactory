"""The sound mix: the voices and the sound effects put together in one WAV file (README 50, 57).

It is plain Python with the built-in `wave` module, as the aligner is: no number library.
Inside, every sound is a list of mono samples between -1 and 1, so the sample width, the rate
and the number of channels of a file stop mattering once it is read.

The mix has the voice's format (the first scene's voice: its rate and sample width) and one
channel. There is no music: only each scene's voice and its sound effects.
"""

import wave
from array import array
from dataclasses import dataclass
from pathlib import Path

from reelfactory.domain.errors import UnknownError
from reelfactory.domain.timeline import Timeline

SUPPORTED_WIDTHS = (1, 2, 3, 4)  # bytes per sample: 8, 16, 24 and 32 bit PCM


@dataclass(frozen=True)
class MixFormat:
    """The sample rate and the bytes per sample the mix is written in."""

    rate: int
    width: int


@dataclass(frozen=True)
class _Recording:
    """A file as it is stored, before it is converted."""

    rate: int
    width: int
    channels: int
    frames: bytes


def _full_scale(width: int) -> int:
    """The size of one side of the sample range: 32768 for 16 bit (2 bytes)."""
    return 2 ** (8 * width - 1)


def write_mix(timeline: Timeline, seconds: float, audio_path: Path) -> None:
    """Write the voices and effects of the timeline as one mono WAV of `seconds` of sound."""
    mix_format = _voice_format(timeline.entries[0].voice_path)
    mix = array("d", [0.0]) * round(seconds * mix_format.rate)
    for entry in timeline.entries:
        _add(mix, mix_format, _read_mono(entry.voice_path, mix_format), entry.start, 1.0)
        for sound in entry.sounds:
            effect = _read_mono(sound.file_path, mix_format)
            until_the_scene_ends = max(entry.length - sound.start, 0)
            effect = _cut_with_a_fade(
                effect, mix_format.rate, until_the_scene_ends, sound.fade_out_seconds
            )
            _add(mix, mix_format, effect, entry.start + sound.start, sound.level)
    audio_path.parent.mkdir(parents=True, exist_ok=True)
    _save(audio_path, mix_format, mix)


def _voice_format(voice_path: Path) -> MixFormat:
    """The rate and sample width of a voice file, which the whole mix then follows."""
    recording = _open(voice_path)
    return MixFormat(rate=recording.rate, width=recording.width)


def _read_mono(path: Path, mix_format: MixFormat) -> array[float]:
    """The file's samples as one channel at the mix's rate, each between -1 and 1.

    The sample width needs no conversion here: samples are already fractions of full scale.
    """
    recording = _open(path)
    samples = _decode(recording)
    mono = _average_channels(samples, recording.channels)
    return _resample(mono, recording.rate, mix_format.rate)


def _open(path: Path) -> _Recording:
    try:
        with wave.open(str(path)) as audio:
            recording = _Recording(
                rate=audio.getframerate(),
                width=audio.getsampwidth(),
                channels=audio.getnchannels(),
                frames=audio.readframes(audio.getnframes()),
            )
    except (OSError, EOFError, wave.Error) as error:
        raise UnknownError(f"cannot read '{path}' as a PCM WAV file: {error}") from error
    if recording.width not in SUPPORTED_WIDTHS or recording.rate <= 0:
        raise UnknownError(f"cannot mix '{path}': it is not 8, 16, 24 or 32 bit sound")
    return recording


def _decode(recording: _Recording) -> array[float]:
    """Every sample (all channels, in file order) as a fraction of full scale."""
    width = recording.width
    full_scale = _full_scale(width)
    frames = recording.frames
    samples = array("d")
    if width == 1:  # 8-bit WAV is the one unsigned format: silence is 128
        samples.extend((byte - 128) / full_scale for byte in frames)
        return samples
    for place in range(0, len(frames) - width + 1, width):
        value = int.from_bytes(frames[place : place + width], "little", signed=True)
        samples.append(value / full_scale)
    return samples


def _average_channels(samples: array[float], channels: int) -> array[float]:
    """Two or more channels become one: the average of the channels at each moment."""
    if channels == 1:
        return samples
    mono = array("d")
    for place in range(0, len(samples) - channels + 1, channels):
        mono.append(sum(samples[place : place + channels]) / channels)
    return mono


def _resample(samples: array[float], from_rate: int, to_rate: int) -> array[float]:
    """Change the rate by linear interpolation: each new sample sits between two old ones."""
    if from_rate == to_rate or not samples:
        return samples
    step = from_rate / to_rate
    last = len(samples) - 1
    resampled = array("d")
    for number in range(round(len(samples) * to_rate / from_rate)):
        position = number * step
        before = min(int(position), last)
        after = min(before + 1, last)
        share = position - before
        resampled.append(samples[before] * (1 - share) + samples[after] * share)
    return resampled


def _cut_with_a_fade(
    samples: array[float], rate: int, longest_seconds: float, fade_out_seconds: float
) -> array[float]:
    """A sound that would play past its scene's end, cut there and faded out before the cut.

    So the rain of one scene never falls in the next. A shorter sound is left as it is.
    """
    kept = round(longest_seconds * rate)
    if len(samples) <= kept:
        return samples
    cut = samples[:kept]
    fade = min(round(fade_out_seconds * rate), kept)
    for place in range(fade):
        cut[kept - 1 - place] *= place / fade
    return cut


def _add(
    mix: array[float], mix_format: MixFormat, sound: array[float], start: float, level: float
) -> None:
    """Add a sound into the mix from `start` seconds, until it ends or the video ends."""
    first = round(start * mix_format.rate)
    count = max(0, min(len(sound), len(mix) - first))
    for place in range(count):
        mix[first + place] += sound[place] * level


def _save(audio_path: Path, mix_format: MixFormat, mix: array[float]) -> None:
    """Write the mix, with anything louder than the format allows cut off, never wrapped round."""
    full_scale = _full_scale(mix_format.width)
    loudest, quietest = full_scale - 1, -full_scale
    frames = bytearray()
    for sample in mix:
        value = max(quietest, min(round(sample * full_scale), loudest))
        if mix_format.width == 1:
            frames.append(value + 128)
        else:
            frames += value.to_bytes(mix_format.width, "little", signed=True)
    with wave.open(str(audio_path), "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(mix_format.width)
        audio.setframerate(mix_format.rate)
        audio.writeframes(bytes(frames))
