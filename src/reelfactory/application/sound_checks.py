"""The video checks that read the sound: clipping, clicks, and the voice starting at once.

They work on the inspector's samples (README 91): one channel of numbers from -1 to 1. Like
every check they only return findings; the profile's `[checks.*]` table turns each on. The
numbers that tell a fault from noise are named constants here. Coffee's rules and numbers.

One change from coffee: clipping reports one finding for stretches less than 0.25 s apart (as
clicks do), where coffee reported every run, so one loud word is one finding and not dozens.
"""

from array import array
from itertools import accumulate, pairwise

from reelfactory.application.video_checks import (
    VideoFinding,
    VideoSeen,
    is_longer,
    runs_of_true,
)
from reelfactory.domain.inspection import SoundSamples
from reelfactory.domain.profile import CheckSettings

# The sound is read at this many samples a second. It is the rate the finisher writes (48 kHz),
# and CLICK_X was tuned there: at half the rate a small step on quiet sound is smoothed out and
# missed. A minute of it takes about a second to check.
SOUND_RATE = 48000

# A sample this close to full scale (1.0) is clipped: the peak was cut flat.
CLIP_LEVEL = 0.999

# A click is a jump between two neighbouring samples that is this many times the average jump
# in the CLICK_AROUND_SECONDS on each side, and bigger than CLICK_MIN (so quiet hiss is not one).
CLICK_X = 40.0
CLICK_MIN = 0.05
CLICK_AROUND_SECONDS = 0.01
# One clipped stretch or click rings on for a while; a second within this is the same fault.
FAULT_SPACING_SECONDS = 0.25

# The voice has started in the first window whose loudness (RMS) is above this many decibels
# below full scale, looking at windows of VOICE_WINDOW_SECONDS. It looks in the first
# VOICE_SEARCH_SECONDS, or up to the profile's limit when that is longer.
VOICE_LEVEL_DB = -35.0
VOICE_WINDOW_SECONDS = 0.05
VOICE_SEARCH_SECONDS = 2.0


def audio_clipping(seen: VideoSeen, settings: CheckSettings) -> list[VideoFinding]:
    """Samples at full scale: the sound was too loud and its peaks were cut."""
    sound = _sound_of(seen)
    at_full_scale = [abs(sample) >= CLIP_LEVEL for sample in sound.samples]
    findings: list[VideoFinding] = []
    last_reported: float | None = None
    for first, after_last in runs_of_true(at_full_scale):
        seconds = first / sound.rate
        if _is_new_fault(seconds, last_reported):
            last_reported = seconds
            findings.append(
                VideoFinding(
                    seen.scene_at(seconds),
                    f"audio clipping at {seconds:.2f} s "
                    f"({after_last - first} samples at full scale)",
                    seconds,
                )
            )
    return findings


def audio_click(seen: VideoSeen, settings: CheckSettings) -> list[VideoFinding]:
    """A sudden jump in the sound with nothing like it around: a click or a pop.

    Each jump between neighbouring samples is compared with the average jump around it. The
    average comes from running totals, so each sample costs the same however wide the window.
    """
    sound = _sound_of(seen)
    # "d" arrays hold plain 8-byte numbers: a minute of sound as Python floats would take far more.
    jumps = array("d", (abs(after - before) for before, after in pairwise(sound.samples)))
    running_total = array("d", accumulate(jumps, initial=0.0))  # running_total[n] is sum(jumps[:n])
    reach = round(CLICK_AROUND_SECONDS * sound.rate)
    findings: list[VideoFinding] = []
    last_reported: float | None = None
    for index, size in enumerate(jumps):
        if size <= CLICK_MIN:
            continue
        first, end = max(0, index - reach), min(len(jumps), index + reach + 1)
        neighbours = end - first - 1
        around = (
            (running_total[end] - running_total[first] - size) / neighbours if neighbours else 0
        )
        if size <= CLICK_X * around:
            continue
        seconds = (index + 1) / sound.rate  # where the sound lands on its new value
        if _is_new_fault(seconds, last_reported):
            last_reported = seconds
            findings.append(
                VideoFinding(
                    seen.scene_at(seconds),
                    f"audio click at {seconds:.2f} s "
                    f"(a jump of {size:.2f}, the jumps around it average {around:.3f})",
                    seconds,
                )
            )
    return findings


def hook_voice(seen: VideoSeen, settings: CheckSettings) -> list[VideoFinding]:
    """The voice must start at once, within the profile's max seconds (B54)."""
    if settings.max is None:
        return []
    sound = _sound_of(seen)
    search_seconds = max(VOICE_SEARCH_SECONDS, settings.max)
    start = _voice_start(sound, search_seconds)
    if start is None:
        return [VideoFinding(seen.scene_at(0), f"no voice in the first {search_seconds:g} s")]
    if not is_longer(start, settings.max):
        return []
    return [
        VideoFinding(
            seen.scene_at(start),
            f"the voice starts late, at {start:.2f} s, the most is {settings.max:.2f} s",
            start,
        )
    ]


def _voice_start(sound: SoundSamples, search_seconds: float) -> float | None:
    """Seconds where the first window louder than `VOICE_LEVEL_DB` starts, or None if none is."""
    window = round(VOICE_WINDOW_SECONDS * sound.rate)
    quiet_rms = 10 ** (VOICE_LEVEL_DB / 20)
    for number in range(round(search_seconds / VOICE_WINDOW_SECONDS)):
        part = sound.samples[number * window : (number + 1) * window]
        if not part:
            return None
        if (sum(sample * sample for sample in part) / len(part)) ** 0.5 > quiet_rms:
            return number * VOICE_WINDOW_SECONDS
    return None


def _is_new_fault(seconds: float, last_reported: float | None) -> bool:
    return last_reported is None or seconds - last_reported > FAULT_SPACING_SECONDS


def _sound_of(seen: VideoSeen) -> SoundSamples:
    if seen.sound is None:
        raise ValueError("a sound check ran, but the sound was not read")
    return seen.sound
