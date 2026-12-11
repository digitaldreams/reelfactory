"""The sound chain: how loud the mix is made, and the one correction after measuring (README 68).

The chain is a steady gain up to the loudness target, then a peak limiter under the true-peak
target less a little headroom. The limiter holds sample peaks only, so the true peak can sit
above its ceiling on a sharp click (1.9 dB on the test's clicks), and AAC at 256k adds up to
0.4 dB on phonon's voice. The one correction after measuring catches both, because each
overshoot is steady from one encode to the next.

A peaky voice (phonon's has peaks 17 dB over its average) needs more gain than its peaks
allow, so the limiter shaves the peaks instead of the target being missed. A compressor before
the gain was tried and was not needed: it cost loudness for no gain.

The limiter and the gain are worked out from numbers, so every step here is a plain function.
"""

from dataclasses import dataclass

from reelfactory.adapters.ffmpeg.loudness import Loudness
from reelfactory.domain.media import FinishTargets

# The limiter aims this far under the true-peak target. Over 96 gain and ceiling pairs on real
# voice takes, the worst AAC overshoot was 0.4 dB at 192k or 256k (README 66, 70). This holds at
# the default bitrate of 256k; at 128k it reached 1.75 dB.
PEAK_HEADROOM_DB = 0.5

# A short attack catches a sharp peak before it passes; a long release lets the gain come
# back smoothly so the speech does not pump. These are the limiter's own defaults, which
# measured well on phonon's voice.
LIMITER_ATTACK_MS = 5
LIMITER_RELEASE_MS = 50

# ffmpeg's alimiter accepts a linear limit from 1/16 (-24 dB) up to 1 (0 dB).
_SMALLEST_LIMIT = 0.0625
_DB_PER_FACTOR_OF_TEN = 20


@dataclass(frozen=True)
class SoundSetting:
    """What the chain does: how many dB it turns the mix up, and the peak ceiling in dBTP."""

    gain_db: float
    ceiling_dbtp: float


def first_setting(mix: Loudness, targets: FinishTargets) -> SoundSetting:
    """The gain that lifts the mix to the target, and a ceiling with room for the encoder."""
    return SoundSetting(
        gain_db=targets.loudness_lufs - mix.integrated_lufs,
        ceiling_dbtp=targets.true_peak_dbtp - PEAK_HEADROOM_DB,
    )


def corrected_setting(
    setting: SoundSetting, encoded: Loudness, targets: FinishTargets
) -> SoundSetting:
    """The setting after one look at the encoded file (README 68).

    The gain grows by the loudness shortfall. The ceiling moves by the measured distance to the
    true-peak target: down on an overshoot (the encoder added peak), up into peak room that is
    still unused (so the limiter stops shaving the loudness away), never above the target.
    """
    shortfall = targets.loudness_lufs - encoded.integrated_lufs
    peak_room = targets.true_peak_dbtp - encoded.true_peak_dbtp
    return SoundSetting(
        gain_db=setting.gain_db + shortfall,
        ceiling_dbtp=min(targets.true_peak_dbtp, setting.ceiling_dbtp + peak_room),
    )


def sound_filter(setting: SoundSetting) -> str:
    """The ffmpeg filter text: gain, then limiter.

    `level=0` switches off the limiter's own auto-level, which would turn the sound back down.
    """
    limit = max(_SMALLEST_LIMIT, min(1.0, 10 ** (setting.ceiling_dbtp / _DB_PER_FACTOR_OF_TEN)))
    return (
        f"volume={setting.gain_db:.2f}dB,"
        f"alimiter=limit={limit:.4f}:attack={LIMITER_ATTACK_MS}:release={LIMITER_RELEASE_MS}:level=0"
    )
