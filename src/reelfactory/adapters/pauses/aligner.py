"""The pause aligner: word timings from the quiet gaps in the voice, with no speech recognition.

A voice stops for a moment at a comma or a full stop. The aligner cuts the spoken line into
phrases at its punctuation, moves each cut to the nearest real pause in the audio, and shares each
phrase's time between its words by their length. It is pure Python (decision 49): the audio is read
with the built-in `wave` module, so it needs no number library and no tool to run.

The profile's options (all optional):
- `sentence_punctuation`: the characters that end a phrase, so the language is the profile's.
- `loudness_level`: how loud a 10 ms stretch must be, from 0 to 1, to count as speech.
- `shortest_pause_seconds`: a quiet stretch shorter than this is not a pause.
- `snap_within_seconds`: how far a cut may move to reach a pause.

Audio must be 16-bit mono PCM, as the voice makes it.
"""

import math
import struct
import unicodedata
import wave
from dataclasses import dataclass
from pathlib import Path

from reelfactory.domain.media import WordTiming

WINDOW_SECONDS = 0.01  # loudness is measured in stretches this long
LARGEST_SAMPLE = 32768  # 16-bit samples run from -32768 to 32767


@dataclass(frozen=True)
class Pause:
    """A quiet stretch inside the audio, in seconds from its start."""

    start: float
    end: float

    @property
    def middle(self) -> float:
        return (self.start + self.end) / 2


@dataclass(frozen=True)
class Break:
    """The stretch between two phrases, in seconds. It has no length when no pause was found."""

    start: float
    end: float


@dataclass(frozen=True)
class Phrase:
    """The words between two cuts."""

    words: tuple[str, ...]

    @property
    def weight(self) -> int:
        """A longer phrase takes longer to say: its length in characters."""
        return len(" ".join(self.words))


def word_weight(word: str) -> int:
    """A longer word takes longer to say. The 2 gives a short word its share of time.

    Length counts the characters that are not combining marks. A vowel sign or a virama is said
    together with its letter, so it adds no time: Bangla «সন্ন্যাসী» is 9 code points but 5 letters.
    English has no marks, so its length is the plain number of characters.
    """
    letters = sum(1 for character in word if not unicodedata.category(character).startswith("M"))
    return letters + 2


class PauseAligner:
    """Finds when each word is said by looking for pauses."""

    def __init__(
        self,
        sentence_punctuation: str = ".,!?…।",
        loudness_level: float = 0.012,
        shortest_pause_seconds: float = 0.12,
        snap_within_seconds: float = 0.8,
    ) -> None:
        if not isinstance(sentence_punctuation, str) or not sentence_punctuation:
            raise ValueError("option 'sentence_punctuation' must be text that is not empty")
        if not isinstance(loudness_level, int | float) or not 0 < loudness_level < 1:
            raise ValueError("option 'loudness_level' must be a number above 0 and below 1")
        for option, seconds in (
            ("shortest_pause_seconds", shortest_pause_seconds),
            ("snap_within_seconds", snap_within_seconds),
        ):
            if not isinstance(seconds, int | float) or seconds <= 0:
                raise ValueError(f"option '{option}' must be a number above zero")
        self._sentence_punctuation = sentence_punctuation
        self._loudness_level = loudness_level
        self._shortest_pause_seconds = shortest_pause_seconds
        self._snap_within_seconds = snap_within_seconds

    def check_ready(self) -> None:
        """Always ready: pure code, no tool behind it."""

    def release(self) -> None:
        """Nothing is loaded, so there is nothing to free."""

    def align(self, audio_path: Path, spoken_text: str) -> tuple[WordTiming, ...]:
        """One timing per word of `spoken_text` split at spaces, in order.

        Raises ValueError when the file is missing, is not a WAV, or is not 16-bit mono. That is
        not "the tool is not ready": the file is wrong, so it is an unexpected error for the
        manager to log.
        """
        phrases = _split_into_phrases(spoken_text, self._sentence_punctuation)
        if not phrases:
            return ()
        loudness, total_seconds = _read_loudness(audio_path)
        pauses = _find_pauses(loudness, self._loudness_level, self._shortest_pause_seconds)
        rough_cuts = _rough_cuts(phrases, total_seconds)
        breaks = _snap_cuts_to_pauses(rough_cuts, pauses, self._snap_within_seconds)
        timings: list[WordTiming] = []
        phrase_start = 0.0
        for phrase, phrase_break in zip(phrases[:-1], breaks, strict=True):
            timings.extend(_share_time(phrase.words, phrase_start, phrase_break.start))
            phrase_start = phrase_break.end
        # There is one break fewer than phrases: the last phrase runs to the end of the audio.
        timings.extend(_share_time(phrases[-1].words, phrase_start, total_seconds))
        return tuple(timings)


def _split_into_phrases(spoken_text: str, sentence_punctuation: str) -> list[Phrase]:
    """Cut the words after every word that ends with sentence punctuation."""
    phrases: list[Phrase] = []
    words: list[str] = []
    for word in spoken_text.split():
        words.append(word)
        if word[-1] in sentence_punctuation:
            phrases.append(Phrase(tuple(words)))
            words = []
    if words:
        phrases.append(Phrase(tuple(words)))
    return phrases


def _read_loudness(audio_path: Path) -> tuple[list[float], float]:
    """The loudness of every 10 ms window (0 to 1), and the length of the audio in seconds.

    Loudness is the root mean square of the samples: the usual measure of how strong a sound is.
    The file is read one window at a time, so memory stays small however long the audio is. The
    length counts the samples actually read, not what the header promises, so a cut-off file
    gives a shorter audio instead of a crash.
    """
    loudness: list[float] = []
    samples_read = 0
    try:
        with wave.open(str(audio_path)) as audio:
            channels, sample_bytes = audio.getnchannels(), audio.getsampwidth()
            frame_rate = audio.getframerate()
            if frame_rate <= 0:
                raise ValueError(f"'{audio_path}' has no sound rate in its header")
            if channels != 1 or sample_bytes != 2:
                raise ValueError(
                    f"'{audio_path}' must be 16-bit mono sound, "
                    f"but has {channels} channel(s) of {sample_bytes * 8} bits"
                )
            window = max(1, round(frame_rate * WINDOW_SECONDS))
            while True:
                chunk = audio.readframes(window)
                samples_in_chunk = len(chunk) // 2
                samples_read += samples_in_chunk
                if samples_in_chunk < window:  # the end; a part window is not measured
                    break
                loudness.append(_root_mean_square(struct.unpack(f"<{window}h", chunk)))
    except (OSError, EOFError, wave.Error) as error:
        raise ValueError(f"cannot read '{audio_path}' as a WAV file: {error}") from error
    return loudness, samples_read / frame_rate


def _root_mean_square(samples: tuple[int, ...]) -> float:
    mean_of_squares = sum(sample * sample for sample in samples) / len(samples)
    return math.sqrt(mean_of_squares) / LARGEST_SAMPLE


def _find_pauses(
    loudness: list[float], loudness_level: float, shortest_pause_seconds: float
) -> list[Pause]:
    """Runs of quiet windows long enough to be a pause, not touching the start or the end.

    The quiet at the very start and end is no pause between phrases, just the audio's edges.
    """
    shortest_run = max(1, round(shortest_pause_seconds / WINDOW_SECONDS))
    pauses: list[Pause] = []
    run_start: int | None = None
    for position, level in enumerate(loudness):
        if level < loudness_level:
            if run_start is None:
                run_start = position
            continue
        # A quiet run is closed only by a loud window after it, so a run that reaches the end of
        # the audio is never closed and is never a pause.
        if run_start is not None:
            is_inner_pause = run_start > 0 and position - run_start >= shortest_run
            if is_inner_pause:
                pauses.append(Pause(run_start * WINDOW_SECONDS, position * WINDOW_SECONDS))
        run_start = None
    return pauses


def _rough_cuts(phrases: list[Phrase], total_seconds: float) -> list[float]:
    """Where each phrase would end if the whole audio were shared by phrase length."""
    total_weight = sum(phrase.weight for phrase in phrases)
    cuts: list[float] = []
    weight_so_far = 0
    for phrase in phrases[:-1]:
        weight_so_far += phrase.weight
        cuts.append(total_seconds * weight_so_far / total_weight)
    return cuts


def _snap_cuts_to_pauses(
    rough_cuts: list[float], pauses: list[Pause], snap_within_seconds: float
) -> list[Break]:
    """Make a break for each cut: the nearest pause within reach, else the cut itself.

    Cuts go in order and a pause is used once: each cut looks only at pauses after the one before,
    so the phrases can never overlap.
    """
    breaks: list[Break] = []
    previous_end = 0.0
    for cut in rough_cuts:
        reachable = [
            pause
            for pause in pauses
            if pause.start >= previous_end and abs(pause.middle - cut) <= snap_within_seconds
        ]
        if reachable:
            nearest = min(reachable, key=lambda pause: abs(pause.middle - cut))
            phrase_break = Break(nearest.start, nearest.end)
        else:
            kept = max(cut, previous_end)
            phrase_break = Break(kept, kept)
        breaks.append(phrase_break)
        previous_end = phrase_break.end
    return breaks


def _share_time(words: tuple[str, ...], start: float, end: float) -> list[WordTiming]:
    """Give each word a share of the phrase's time by its weight."""
    total_weight = sum(word_weight(word) for word in words)
    timings: list[WordTiming] = []
    word_start = start
    weight_so_far = 0
    for word in words:
        weight_so_far += word_weight(word)
        word_end = start + (end - start) * weight_so_far / total_weight
        timings.append(WordTiming(word=word, start=word_start, end=word_end))
        word_start = word_end
    return timings
