"""The taste checks the engine knows by name (B07, README 16).

The engine only names the checks. Whether one runs, and every number or word it uses, comes
from the profile's check settings, so no limit is written here. A check never raises: it
returns findings, and a check that finds nothing returns an empty list.

To add a check: write its function, then add one line to `CHECKS` at the bottom. That table is
the only place a check's name, and what it needs from the profile, is written.
"""

import unicodedata
from collections.abc import Callable
from dataclasses import dataclass

from reelfactory.domain.brief import Brief, Scene
from reelfactory.domain.profile import CheckSettings
from reelfactory.domain.validation import ValidationWarning

type Finding = tuple[int | None, str]
"""Where (a scene number, or None for the whole video) and what; the table adds the check's name."""

type Check = Callable[[Brief, CheckSettings], list[Finding]]


@dataclass(frozen=True)
class KnownCheck:
    """A check and what the profile must give it for it to do anything."""

    run: Check
    takes_limits: bool = False
    takes_words: bool = False


def _limit_finding(
    scene_number: int | None, count: int, unit: str, settings: CheckSettings
) -> list[Finding]:
    """A finding when `count` is outside the profile's min or max; the shared wording lives here."""
    if settings.max is not None and count > settings.max:
        return [(scene_number, f"{count} {unit}, the most is {settings.max:g}")]
    if settings.min is not None and count < settings.min:
        return [(scene_number, f"{count} {unit}, the least is {settings.min:g}")]
    return []


def _count_words(text: str) -> int:
    """Words are what spaces separate; Bangla and English both write that way."""
    return len(text.split())


def words_per_voice_line(brief: Brief, settings: CheckSettings) -> list[Finding]:
    findings: list[Finding] = []
    for scene in brief.scenes:
        count = _count_words(scene.line)
        findings += _limit_finding(scene.number, count, "words", settings)
    return findings


def words_in_title(brief: Brief, settings: CheckSettings) -> list[Finding]:
    return _limit_finding(None, _count_words(brief.title), "words", settings)


def shots_per_video(brief: Brief, settings: CheckSettings) -> list[Finding]:
    return _limit_finding(None, len(brief.scenes), "shots", settings)


def labels_per_scene(brief: Brief, settings: CheckSettings) -> list[Finding]:
    findings: list[Finding] = []
    for scene in brief.scenes:
        findings += _limit_finding(scene.number, len(scene.labels), "labels", settings)
    return findings


def must_show_per_picture(brief: Brief, settings: CheckSettings) -> list[Finding]:
    findings: list[Finding] = []
    for scene in brief.scenes:
        count = len(scene.must_show)
        findings += _limit_finding(scene.number, count, "must-show questions", settings)
    return findings


def picture_without_backup(brief: Brief, settings: CheckSettings) -> list[Finding]:
    """A generated picture may fail its check; the backup description is the second try."""
    return [
        (scene.number, "the picture is generated but has no backup description")
        for scene in brief.scenes
        if scene.picture is not None and scene.backup is None
    ]


def _comparable(text: str) -> str:
    """Same letters written two ways, or in two cases, compare equal; works in any language."""
    return unicodedata.normalize("NFC", text).casefold()


def _flagged_in(scene: Scene, words: list[str]) -> list[str]:
    """The flagged words found in the scene's picture descriptions.

    A word matches inside longer words on purpose, so word endings are caught in any language
    (in Bangla «কফি গাছ» also finds «কফি গাছের»). In English this can over-match, for example
    "art" in "start"; it is only a warning.
    """
    descriptions = [text for text in (scene.picture, scene.backup) if text is not None]
    haystack = _comparable(" ".join(descriptions))
    return [word for word in words if _comparable(word) in haystack]


def flagged_words(brief: Brief, settings: CheckSettings) -> list[Finding]:
    """Words the profile does not want in a picture description (README 34)."""
    return [
        (scene.number, f"the picture description has the flagged word '{word}'")
        for scene in brief.scenes
        for word in _flagged_in(scene, settings.words)
    ]


# The one list of checks the engine knows, in the order they run.
CHECKS: dict[str, KnownCheck] = {
    "words_per_voice_line": KnownCheck(words_per_voice_line, takes_limits=True),
    "words_in_title": KnownCheck(words_in_title, takes_limits=True),
    "shots_per_video": KnownCheck(shots_per_video, takes_limits=True),
    "labels_per_scene": KnownCheck(labels_per_scene, takes_limits=True),
    "must_show_per_picture": KnownCheck(must_show_per_picture, takes_limits=True),
    "picture_without_backup": KnownCheck(picture_without_backup),
    "flagged_words": KnownCheck(flagged_words, takes_words=True),
}


def check_settings_problems(checks: dict[str, CheckSettings]) -> list[str]:
    """B07: the profile may only list checks the engine knows, with what each one needs."""
    problems: list[str] = []
    for name, settings in checks.items():
        where = f"checks.{name}"
        known = CHECKS.get(name)
        if known is None:
            problems.append(f"{where}: unknown check, the known ones are: {', '.join(CHECKS)}")
            continue
        problems += [f"{where}: {problem}" for problem in _problems_with_settings(known, settings)]
    return problems


def _problems_with_settings(known: KnownCheck, settings: CheckSettings) -> list[str]:
    """What is wrong with the limits and words one check was given."""
    problems: list[str] = []
    has_limit = settings.min is not None or settings.max is not None
    if has_limit and not known.takes_limits:
        problems.append("this check takes no min or max")
    if known.takes_limits and settings.on and not has_limit:
        problems.append("needs a min or a max")
    if settings.min is not None and settings.max is not None and settings.min > settings.max:
        problems.append("min is more than max")
    if settings.words and not known.takes_words:
        problems.append("this check takes no list of words")
    if known.takes_words and settings.on and not settings.words:
        problems.append("needs a list of words")
    if any(not word.strip() for word in settings.words):
        problems.append("words must not hold a blank entry")
    return problems


def run_checks(brief: Brief, checks: dict[str, CheckSettings]) -> tuple[ValidationWarning, ...]:
    """Run every check the profile switches on, in the table's order."""
    warnings: list[ValidationWarning] = []
    for name, known in CHECKS.items():
        settings = checks.get(name)
        if settings is None or not settings.on:
            continue
        for scene_number, message in known.run(brief, settings):
            warning = ValidationWarning(check=name, scene_number=scene_number, message=message)
            warnings.append(warning)
    return tuple(warnings)
