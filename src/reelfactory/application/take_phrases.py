"""Where a fast voice take changes line, found from the script's punctuation (README 127).

In a fast take the stop after a comma can be longer than the stop between two lines, so length alone
does not show where a line ends. But the script says where a voice may stop: after punctuation and
between lines. So every stop in the take is matched to the script, and the closest match wins.

The misfit of a match is counted in seconds: how far each phrase is from the time its text
suggests, plus the quiet at places where the script has no punctuation.
"""

import unicodedata

from reelfactory.domain.spoken import word_weight


def line_breaks_by_phrase(
    spoken_lines: list[str],
    stretches: list[float],
    quiet: list[float],
    line_tolerance: float,
    most_misfit: float,
) -> tuple[int, ...] | None:
    """The numbers of the stops where a line ends, or None when nothing fits closely.

    `stretches` are the seconds of talk, and `quiet` the seconds of each stop between two of them.
    `most_misfit` is the largest misfit allowed, as a share of all the talk.

    It goes line by line. `best[used]` is the best way found so far to give the first `used`
    stretches to the lines before this one: its misfit, and the stops where those lines end.
    """
    talking = sum(stretches)
    lines = _expected_phrases(spoken_lines, talking)
    best: dict[int, tuple[float, tuple[int, ...]]] = {0: (0.0, ())}
    for phrases in lines:
        expected = sum(phrases)
        found: dict[int, tuple[float, tuple[int, ...]]] = {}
        for used, (misfit, breaks) in best.items():
            for until in range(used + 1, len(stretches) + 1):
                if abs(sum(stretches[used:until]) - expected) > line_tolerance * expected:
                    continue
                total = misfit + _misfit(phrases, stretches[used:until], quiet[used : until - 1])
                if until not in found or total < found[until][0]:
                    at_the_end = until == len(stretches)  # the end of the take is no stop
                    found[until] = (total, breaks if at_the_end else (*breaks, until - 1))
        best = found
    whole = best.get(len(stretches))
    if whole is None or whole[0] > most_misfit * talking:
        return None
    return whole[1]


def _expected_phrases(spoken_lines: list[str], talking: float) -> list[list[float]]:
    """For each line, the seconds each of its phrases should take, by the length of its text."""
    lines = [_phrase_weights(line) for line in spoken_lines]
    whole = sum(sum(weights) for weights in lines)
    return [[talking * weight / whole for weight in weights] for weights in lines]


def _phrase_weights(line: str) -> list[int]:
    """The length of each phrase: the words up to and with one that ends in punctuation."""
    weights = [0]
    for word in line.split():
        weights[-1] += word_weight(word)
        if unicodedata.category(word[-1]).startswith("P"):
            weights.append(0)
    return [weight for weight in weights if weight > 0]


def _misfit(phrases: list[float], stretches: list[float], quiet: list[float]) -> float:
    """The smallest misfit of one line's phrases on its stretches of talk.

    A voice may run over a comma, or stop where there is none, so a group of phrases is matched to
    a group of stretches. `best[(p, s)]` is the misfit when `p` phrases and `s` stretches are used.
    """
    best: dict[tuple[int, int], float] = {(0, 0): 0.0}
    for phrase_end in range(1, len(phrases) + 1):
        for stretch_end in range(1, len(stretches) + 1):
            ways = [
                best[(phrase, stretch)]
                + abs(sum(stretches[stretch:stretch_end]) - sum(phrases[phrase:phrase_end]))
                + sum(quiet[stretch : stretch_end - 1])
                for phrase in range(phrase_end)
                for stretch in range(stretch_end)
                if (phrase, stretch) in best
            ]
            best[(phrase_end, stretch_end)] = min(ways)
    return best[(len(phrases), len(stretches))]
