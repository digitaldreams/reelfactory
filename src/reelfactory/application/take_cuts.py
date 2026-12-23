"""Where to cut one voice take into the reel's lines (README 123). Plain rules, no sound tool.

The take says how long it is and where its long pauses are. The brief says how many lines there
are and how long each one's text is. A line may only get a stretch whose talking time fits its
text; of all the ways to cut that fit, the one with the longest pauses wins. So a long pause
inside a line is not mistaken for the end of it. When no way fits, the take may only be fast: then
every short stop is matched to the script's punctuation (`take_phrases.py`, README 127). When that
does not fit closely either, the take is wrong (a line is missing, said twice, or run into the next
one) and this says so: it never guesses.
"""

from dataclasses import dataclass

from reelfactory.application.take_phrases import line_breaks_by_phrase
from reelfactory.domain.errors import NothingUsableError
from reelfactory.domain.media import Pause, TakeSound
from reelfactory.domain.profile import VoiceTakeSettings
from reelfactory.domain.spoken import word_weight

EDGE_SECONDS = 0.05  # a pause this near the start or the end of the take is not between lines
NEW_TAKE = "make a new take from the text of `reel script`"


@dataclass(frozen=True)
class LineCut:
    """The stretch of the take that holds one line, and the long pauses left inside it."""

    start: float
    end: float
    pauses_inside: tuple[Pause, ...]


@dataclass(frozen=True)
class _Talk:
    """The take without its quiet edges: `stretches` of sound with a long pause between two."""

    start: float
    end: float
    pauses: tuple[Pause, ...]

    @property
    def stretches(self) -> list[float]:
        """How long each stretch of sound is: one more than there are pauses."""
        starts = [self.start, *(pause.end for pause in self.pauses)]
        ends = [*(pause.start for pause in self.pauses), self.end]
        return [end - start for start, end in zip(starts, ends, strict=True)]


def choose_cuts(
    spoken_lines: list[str], sound: TakeSound, settings: VoiceTakeSettings
) -> tuple[LineCut, ...]:
    """One cut per line, in order. Raises NothingUsableError when the take does not fit."""
    try:
        return _cuts_at_long_pauses(spoken_lines, sound, settings)
    except NothingUsableError:
        cuts = _cuts_by_phrase(spoken_lines, sound, settings)
        if cuts is None:
            raise
        return cuts


def _cuts_by_phrase(
    spoken_lines: list[str], sound: TakeSound, settings: VoiceTakeSettings
) -> tuple[LineCut, ...] | None:
    """Cut a fast take by the script's punctuation, or None when that does not fit closely."""
    talk = _without_edges(sound)
    chosen = line_breaks_by_phrase(
        spoken_lines,
        talk.stretches,
        [pause.seconds for pause in talk.pauses],
        settings.length_tolerance,
        settings.most_misfit,
    )
    if chosen is None:
        return None
    return _cuts_at(chosen, talk, sound.total_seconds, settings)


def _cuts_at_long_pauses(
    spoken_lines: list[str], sound: TakeSound, settings: VoiceTakeSettings
) -> tuple[LineCut, ...]:
    """Cut at the long pauses only. Raises NothingUsableError when the take does not fit."""
    long_pauses = tuple(
        pause for pause in sound.pauses if pause.seconds >= settings.shortest_break_seconds
    )
    talk = _without_edges(sound.model_copy(update={"pauses": long_pauses}))
    needed = len(spoken_lines) - 1
    if len(talk.pauses) < needed:
        raise NothingUsableError(
            f"the voice take has {len(talk.pauses)} long pauses, but {len(spoken_lines)} lines "
            f"need {needed}: a line is missing or two lines run together; {NEW_TAKE}"
        )
    expected = _expected_seconds(spoken_lines, sum(talk.stretches))
    chosen = _best_fitting_pauses(expected, talk, settings.length_tolerance)
    if chosen is None:
        raise NothingUsableError(_misfit_message(spoken_lines, expected, talk, settings))
    return _cuts_at(chosen, talk, sound.total_seconds, settings)


def _without_edges(sound: TakeSound) -> _Talk:
    """Set apart the quiet before the first word and after the last."""
    start, end = 0.0, sound.total_seconds
    inside: list[Pause] = []
    for pause in sound.pauses:
        if pause.start <= EDGE_SECONDS:
            start = pause.end
        elif pause.end >= sound.total_seconds - EDGE_SECONDS:
            end = pause.start
        else:
            inside.append(pause)
    return _Talk(start, end, tuple(inside))


def _expected_seconds(spoken_lines: list[str], talking_seconds: float) -> list[float]:
    """Each line's share of the talking time, by the length of its text."""
    weights = [sum(word_weight(word) for word in line.split()) for line in spoken_lines]
    return [talking_seconds * weight / sum(weights) for weight in weights]


def _best_fitting_pauses(
    expected: list[float], talk: _Talk, tolerance: float
) -> tuple[int, ...] | None:
    """The numbers of the pauses to cut at, or None when no way to cut fits every line.

    It goes line by line. `best[used]` is the best way found so far to give the first `used`
    stretches to the lines before this one: the total length of its pauses, and the pauses.
    """
    stretches = talk.stretches
    best: dict[int, tuple[float, tuple[int, ...]]] = {0: (0.0, ())}
    for seconds in expected:
        found: dict[int, tuple[float, tuple[int, ...]]] = {}
        for used, (length, pauses) in best.items():
            for until in range(used + 1, len(stretches) + 1):
                talking = sum(stretches[used:until])
                if not _fits(talking, seconds, tolerance):
                    continue
                if until == len(stretches):  # the end of the take: no pause to cut at
                    way = (length, pauses)
                else:
                    way = (length + talk.pauses[until - 1].seconds, (*pauses, until - 1))
                if until not in found or way[0] > found[until][0]:
                    found[until] = way
        best = found
    whole = best.get(len(stretches))
    return None if whole is None else whole[1]


def _fits(talking: float, expected: float, tolerance: float) -> bool:
    return abs(talking - expected) <= tolerance * expected


def _cuts_at(
    chosen: tuple[int, ...], talk: _Talk, total_seconds: float, settings: VoiceTakeSettings
) -> tuple[LineCut, ...]:
    """Cut inside each chosen pause, leaving a little quiet so no soft sound is lost."""
    kept_quiet = settings.kept_quiet_seconds
    breaks = [talk.pauses[number] for number in chosen]
    starts = [max(0.0, talk.start - kept_quiet)]
    ends: list[float] = []
    for pause in breaks:
        kept = min(kept_quiet, pause.seconds / 2)
        ends.append(pause.start + kept)
        starts.append(pause.end - kept)
    ends.append(min(total_seconds, talk.end + kept_quiet))
    return tuple(
        LineCut(
            start,
            end,
            tuple(
                pause
                for pause in talk.pauses
                if pause not in breaks
                and pause.seconds >= settings.shortest_break_seconds
                and start < pause.start
                and pause.end < end
            ),
        )
        for start, end in zip(starts, ends, strict=True)
    )


def _misfit_message(
    spoken_lines: list[str], expected: list[float], talk: _Talk, settings: VoiceTakeSettings
) -> str:
    """Say which lines are too long or too short when the take is cut at its longest pauses."""
    by_length = sorted(range(len(talk.pauses)), key=lambda number: -talk.pauses[number].seconds)
    longest = tuple(sorted(by_length[: len(spoken_lines) - 1]))
    problems: list[str] = []
    no_quiet = settings.model_copy(update={"kept_quiet_seconds": 0.0})
    for number, (line, seconds, cut) in enumerate(
        zip(spoken_lines, expected, _cuts_at(longest, talk, talk.end, no_quiet), strict=True),
        start=1,
    ):
        talking = cut.end - cut.start - sum(pause.seconds for pause in cut.pauses_inside)
        if not _fits(talking, seconds, settings.length_tolerance):
            problems.append(
                f"line {number} is {talking:.1f} s, about {seconds:.1f} s expected ({line})"
            )
    return (
        "the voice take does not fit the brief's lines: a line may be missing, said twice or run "
        f"into the next one; {NEW_TAKE}. Cut at the longest pauses:\n- " + "\n- ".join(problems)
    )
