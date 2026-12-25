"""The taste checks the engine knows by name (B07, README 16).

The engine only names the checks. Whether one runs, and every number or word it uses, comes
from the profile's check settings, so no limit is written here. A check never raises: it
returns findings, and a check that finds nothing returns an empty list.

There are five kinds of check, and a check is exactly one of them:

- a brief check reads only the brief, so Validate runs it and `reel check` shows it;
- a text check reads the profile's text look (its colours), so Validate runs it and `reel check`
  shows it too;
- a library check reads the brief and also needs to know which scenes use a library picture (an
  `Image` found in the page theme or `shared/`). Only the project files can tell, so Validate works
  that out and hands it over; `reel check` shows it too;
- a timing check reads the timeline too (how long a scene really lasts, when a label starts), which
  exists only after the voice is made, so the Render station runs it (README 55, 61);
- a video check reads the finished video, so only the Check station can run it (README 91, 92).
  Its functions are in `video_checks.py`.

`KnownCheck` says which kind it is by which of its five functions is filled in.

To add a check: write its function, then add one line to `CHECKS` below. That table is the only
place a check's name, its kind, and what it needs from the profile, is written.
"""

import unicodedata
from collections import Counter
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from itertools import groupby, pairwise

from reelfactory.application.sound_checks import audio_click, audio_clipping, hook_voice
from reelfactory.application.video_checks import (
    Finding,
    VideoCheck,
    VideoFinding,
    VideoSeen,
    black_seconds,
    empty_frame,
    frozen_seconds,
    held_view,
    hook_full_frame,
    hook_motion,
    hook_pop_in,
    jump,
    odd_frame,
    video_seconds,
)
from reelfactory.domain.brief import Brief, Scene, Transition
from reelfactory.domain.profile import CheckSettings
from reelfactory.domain.timeline import Label, TextLook, Timeline, TimelineEntry
from reelfactory.domain.validation import ValidationWarning

type BriefCheck = Callable[[Brief, CheckSettings], list[Finding]]
type LibraryCheck = Callable[[frozenset[int], Brief, CheckSettings], list[Finding]]
type TextCheck = Callable[[TextLook, CheckSettings], list[Finding]]
type TimingCheck = Callable[[Timeline, Brief, CheckSettings], list[Finding]]


@dataclass(frozen=True)
class KnownCheck:
    """A check and what the profile must give it for it to do anything.

    Fill in one of `on_brief`, `on_library`, `on_text`, `on_timeline` or `on_video`, never two:
    that is the check's kind.
    """

    on_brief: BriefCheck | None = None
    on_library: LibraryCheck | None = None
    on_text: TextCheck | None = None
    on_timeline: TimingCheck | None = None
    on_video: VideoCheck | None = None
    takes_limits: bool = False
    takes_only_a_min: bool = False
    takes_only_a_max: bool = False
    takes_words: bool = False
    words_are_moves: bool = False
    words_are_move_pairs: bool = False
    needs_sound: bool = False


def _limit_finding(
    scene_number: int | None, count: int, unit: str, settings: CheckSettings
) -> list[Finding]:
    """A finding when `count` is outside the profile's min or max; the shared wording lives here."""
    if settings.max is not None and count > settings.max:
        return [(scene_number, f"{count} {unit}, the most is {settings.max:g}")]
    if settings.min is not None and count < settings.min:
        return [(scene_number, f"{count} {unit}, the least is {settings.min:g}")]
    return []


def _measure_finding(
    scene_number: int | None,
    what: str,
    value: float,
    settings: CheckSettings,
    unit: str = "",
    decimals: int = 1,
) -> list[Finding]:
    """Like `_limit_finding` for a measured number, such as seconds, shown with decimals."""
    # Compare the rounded value the report shows, so it never says "7.0 s, the most is 7.0 s".
    rounded = round(value, decimals)
    shown = f"{what} {rounded:.{decimals}f}{unit}"
    if settings.max is not None and rounded > settings.max:
        return [(scene_number, f"{shown}, the most is {settings.max:.{decimals}f}{unit}")]
    if settings.min is not None and rounded < settings.min:
        return [(scene_number, f"{shown}, the least is {settings.min:.{decimals}f}{unit}")]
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
        findings += _limit_finding(scene.number, len(scene.names_on_screen), "labels", settings)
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


def moving_scenes_per_video(brief: Brief, settings: CheckSettings) -> list[Finding]:
    """A moving clip costs time and money, so the profile caps them (L15)."""
    count = sum(1 for scene in brief.scenes if scene.motion is not None)
    return _limit_finding(None, count, "moving scenes", settings)


def _effect_kinds(scene: Scene) -> set[str]:
    """The kinds of effect in the scene; a travelling picture is one too."""
    kinds = {effect.kind.value for effect in scene.effects}
    return kinds | {"traveller"} if scene.traveller else kinds


def scenes_with_effects(brief: Brief, settings: CheckSettings) -> list[Finding]:
    """Effects in every scene stop being special (README 132)."""
    count = sum(1 for scene in brief.scenes if _effect_kinds(scene))
    return _limit_finding(None, count, "scenes with an effect", settings)


def effect_kinds_per_scene(brief: Brief, settings: CheckSettings) -> list[Finding]:
    """One thing happens in a scene, so the eye knows where to look (README 132)."""
    findings: list[Finding] = []
    for scene in brief.scenes:
        count = len(_effect_kinds(scene))
        findings += _limit_finding(scene.number, count, "kinds of effect", settings)
    return findings


def effects_without_places(brief: Brief, settings: CheckSettings) -> list[Finding]:
    """A planned effect is not drawn until the brief says where it goes (README 133)."""
    return [
        (
            scene.number,
            f"the effect '{effect.text}' has no places yet, so it is not drawn: "
            "look at the painting and add them",
        )
        for scene in brief.scenes
        for effect in scene.effects
        if not effect.places
    ]


def scenes_with_changes(brief: Brief, settings: CheckSettings) -> list[Finding]:
    """A picture that changes is only special when most scenes hold one picture (README 134)."""
    count = sum(1 for scene in brief.scenes if scene.changes)
    return _limit_finding(None, count, "scenes with a change", settings)


def changing_scenes_in_a_row(brief: Brief, settings: CheckSettings) -> list[Finding]:
    """Changing scenes one after another make a reel restless (README 134)."""
    runs = [
        len(list(run))
        for changes, run in groupby(brief.scenes, lambda s: bool(s.changes))
        if changes
    ]
    return _limit_finding(None, max(runs, default=0), "changing scenes in a row", settings)


def changes_per_scene(brief: Brief, settings: CheckSettings) -> list[Finding]:
    """Each change is one more picture to take in while the voice goes on (README 134)."""
    findings: list[Finding] = []
    for scene in brief.scenes:
        findings += _limit_finding(scene.number, len(scene.changes), "changes", settings)
    return findings


def _something_happens(scene: Scene) -> bool:
    """Something moves or changes inside the scene's picture, or a sound effect is heard.

    A camera move does not count: nearly every scene has one.
    """
    in_the_picture = _effect_kinds(scene) or scene.changes or scene.motion
    return bool(in_the_picture or scene.sounds)


def no_effect_change_or_sound(brief: Brief, settings: CheckSettings) -> list[Finding]:
    """A reminder, not a quota: the lines decide, and a calm reel is fine (README 135)."""
    if any(_something_happens(scene) for scene in brief.scenes):
        return []
    message = (
        "nothing happens inside a picture and no sound effect is heard: "
        "does any line ask for one? If none does, leave it so"
    )
    return [(None, message)]


def _special_move_scenes(brief: Brief, move_names: list[str]) -> list[int]:
    """The numbers of the scenes whose `Camera` names one of the moves."""
    return [scene.number for scene in brief.scenes if scene.camera in move_names]


def _scenes_of_a_move_finding(brief: Brief, unit: str, settings: CheckSettings) -> list[Finding]:
    """A finding when too many scenes name one of the profile's moves; the scenes are listed."""
    numbers = _special_move_scenes(brief, settings.words)
    findings = _limit_finding(None, len(numbers), unit, settings)
    if not findings:
        return []
    scene_number, message = findings[0]
    scenes = ", ".join(str(number) for number in numbers)
    return [(scene_number, f"{message} (scenes {scenes})")]


def special_moves_per_video(brief: Brief, settings: CheckSettings) -> list[Finding]:
    """A calm reel has few special moves; the profile names which moves are special (L14)."""
    return _scenes_of_a_move_finding(brief, "special camera moves", settings)


def cranes_per_video(brief: Brief, settings: CheckSettings) -> list[Finding]:
    """The crane is the grandest move, so the profile caps it apart from the others (L14)."""
    return _scenes_of_a_move_finding(brief, "crane moves", settings)


def _move_names(word: str) -> list[str]:
    """The move names a pair word holds: "pan left, pan right" gives two."""
    return [name.strip() for name in word.split(",")]


def _opposite_pairs(settings: CheckSettings) -> list[tuple[str, str]]:
    """Each word of the profile as the two move names it holds."""
    pairs: list[tuple[str, str]] = []
    for word in settings.words:
        names = _move_names(word)
        # A word that is not a pair is skipped here because the profile loader refuses it.
        if len(names) == 2:
            pairs.append((names[0], names[1]))
    return pairs


def opposite_moves_in_a_row(brief: Brief, settings: CheckSettings) -> list[Finding]:
    """Two scenes one after another that undo each other's move make the picture sway (L14)."""
    pairs = _opposite_pairs(settings)
    findings: list[Finding] = []
    for before, after in pairwise(brief.scenes):
        if (before.camera, after.camera) in pairs or (after.camera, before.camera) in pairs:
            message = (
                f"'{before.camera}' in scene {before.number} is followed by "
                f"'{after.camera}', its opposite"
            )
            findings.append((after.number, message))
    return findings


def _comparable(text: str) -> str:
    """Same letters written two ways, or in two cases, compare equal; works in any language."""
    return unicodedata.normalize("NFC", text).casefold()


def descriptions_of(scene: Scene) -> str:
    """The scene's picture, backup and change descriptions as one comparable text.

    Public because Validate's people-word check reads the same text as the warnings here.
    """
    descriptions = [text for text in (scene.picture, scene.backup) if text is not None]
    descriptions += [change.text for change in scene.changes]
    return _comparable(" ".join(descriptions))


def contains_inside_a_word(text: str, word: str) -> bool:
    """True when `word` is anywhere in `text`, also inside a longer word (for the warnings).

    So word endings are caught in any language (in Bangla «কফি গাছ» also finds «কফি গাছের»).
    In English this can over-match, for example "art" in "start"; it is only a warning.
    `text` must come from `descriptions_of`.
    """
    return _comparable(word) in text


def starts_a_word(text: str, word: str) -> bool:
    """True when some word of `text` begins with `word` (for checks that refuse a brief).

    "hands" matches the people word "hand"; "surface" does not match "face". A listed word of
    two words must start at a word and then follow in the text. Words are split on spaces and
    punctuation (every Unicode "P" character, such as dashes, quotes, slashes and the Bangla
    danda). Bangla vowel signs are marks, not punctuation, so they stay inside the word.
    `text` must come from `descriptions_of`.
    """
    wanted = _comparable(word).split()
    found = _without_punctuation(text).split()
    for index in range(len(found)):
        starts_here = found[index : index + len(wanted)]
        if len(starts_here) == len(wanted) and all(
            piece.startswith(part) for piece, part in zip(starts_here, wanted, strict=True)
        ):
            return True
    return False


def _without_punctuation(text: str) -> str:
    """The text with every punctuation character (Unicode category "P...") turned into a space."""
    return "".join(
        " " if unicodedata.category(character).startswith("P") else character for character in text
    )


def _flagged_in(scene: Scene, words: list[str]) -> list[str]:
    """The flagged words found in the scene's picture descriptions."""
    text = descriptions_of(scene)
    return [word for word in words if contains_inside_a_word(text, word)]


def flagged_words(brief: Brief, settings: CheckSettings) -> list[Finding]:
    """Words the profile does not want in a picture description (README 34)."""
    return [
        (scene.number, f"the picture description has the flagged word '{word}'")
        for scene in brief.scenes
        for word in _flagged_in(scene, settings.words)
    ]


def _question_words_in(scene: Scene, words: list[str]) -> Iterator[tuple[str, str]]:
    """Each (question, word) pair where a `Must show` question holds a listed word."""
    for question in scene.must_show:
        haystack = _comparable(question)
        for word in words:
            if _comparable(word) in haystack:
                yield question, word


def question_words(brief: Brief, settings: CheckSettings) -> list[Finding]:
    """A `Must show` question the picture checker cannot judge well: a count, a blur, a fine shape.

    The profile lists the words that give such a question away, so it works in any language.
    A listed word also matches inside longer words (as in `flagged_words`), a known cost.
    """
    return [
        (
            scene.number,
            f"the must-show question '{question}' has the word '{word}', "
            "which a picture checker cannot judge well",
        )
        for scene in brief.scenes
        for question, word in _question_words_in(scene, settings.words)
    ]


def printed_words(brief: Brief, settings: CheckSettings) -> list[Finding]:
    """A picture that must show text or printed things: a painter draws these badly.

    A listed word also matches inside longer words (as in `flagged_words`), a known cost.
    """
    return [
        (
            scene.number,
            f"the picture description has the word '{word}', "
            "which a painter draws badly (text and printed things)",
        )
        for scene in brief.scenes
        for word in _flagged_in(scene, settings.words)
    ]


def library_pictures(
    library_scenes: frozenset[int], brief: Brief, settings: CheckSettings
) -> list[Finding]:
    """Library pictures are reused across videos, so too many make a video look the same as others.

    The hook (scene 1) is what a viewer sees first, so it may never be a library picture.
    """
    findings = _limit_finding(None, len(library_scenes), "scenes with a library picture", settings)
    if 1 in library_scenes:
        findings.append(
            (1, "the hook (scene 1) uses a library picture, it needs a picture of its own")
        )
    return findings


def _linear_light(channel: int) -> float:
    """One 0 to 255 colour channel as light, undoing the sRGB curve (WCAG 2)."""
    level = channel / 255
    if level <= 0.04045:
        return level / 12.92
    return ((level + 0.055) / 1.055) ** 2.4


def _luminance(colour: str) -> float:
    """How bright a `#RRGGBB` colour looks, from 0 (black) to 1 (white)."""
    red, green, blue = (_linear_light(int(colour[index : index + 2], 16)) for index in (1, 3, 5))
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast_ratio(first: str, second: str) -> float:
    """The WCAG contrast of two `#RRGGBB` colours: 1 (the same) up to 21 (black on white)."""
    lighter, darker = sorted((_luminance(first), _luminance(second)), reverse=True)
    return (lighter + 0.05) / (darker + 0.05)


def label_contrast(text: TextLook, settings: CheckSettings) -> list[Finding]:
    """A label's text must stand out from its pill; the title has an outline, so it is not checked.

    The profile check guarantees a min; the guard is for a caller that gives none.
    """
    if settings.min is None:
        return []
    ratio = contrast_ratio(text.label_colour, text.label_background_colour)
    if ratio >= settings.min:
        return []
    message = (
        f"the label colour {text.label_colour} on its pill {text.label_background_colour} "
        f"has a contrast of {ratio:.2f}, the least is {settings.min:.2f}"
    )
    return [(None, message)]


def _scene_is_moving(entry: TimelineEntry) -> bool:
    """The camera zooms or slides during the scene."""
    return not entry.camera.is_still


def _last_word_end(entry: TimelineEntry) -> float:
    """Seconds from the scene's start to its last spoken word's end; the scene's end if none."""
    if not entry.word_timings:
        return entry.length
    return entry.word_timings[-1].end


def label_seconds(timeline: Timeline, brief: Brief, settings: CheckSettings) -> list[Finding]:
    """A label shows from its start until its scene ends (L32)."""
    findings: list[Finding] = []
    for entry in timeline.entries:
        for label in entry.labels:
            what = f"the label '{label.text}' shows for"
            findings += _measure_finding(
                entry.scene_number, what, entry.length - label.start, settings, " s"
            )
    return findings


def label_before_line_end(
    timeline: Timeline, brief: Brief, settings: CheckSettings
) -> list[Finding]:
    """A label cued in the last moment of the spoken line is gone before it can be read (L32)."""
    findings: list[Finding] = []
    for entry in timeline.entries:
        for label in entry.labels:
            seconds = _last_word_end(entry) - label.start
            if seconds < 0:
                findings += _label_after_line_end(entry.scene_number, label, -seconds, settings)
                continue
            what = f"the label '{label.text}' starts before the line ends by"
            findings += _measure_finding(entry.scene_number, what, seconds, settings, " s")
    return findings


def _label_after_line_end(
    scene_number: int, label: Label, seconds_after: float, settings: CheckSettings
) -> list[Finding]:
    """A label cued after the last word is as late as can be.

    It fails any min of zero or more, so it is said plainly.

    The profile check guarantees a min; the guard is for a caller that gives none.
    """
    if settings.min is None:
        return []
    message = (
        f"the label '{label.text}' starts {seconds_after:.1f} s after the line ends, "
        f"the least before is {settings.min:.1f} s"
    )
    return [(scene_number, message)]


def _runs_of_one_picture(timeline: Timeline) -> Iterator[list[TimelineEntry]]:
    """The scenes in a row that use the same picture file.

    A scene that changes in steps is a run of its own: its pictures are not the first one only.
    """
    runs = groupby(
        timeline.entries,
        key=lambda entry: (entry.picture_path, entry.scene_number if entry.changes else None),
    )
    for _, run in runs:
        yield list(run)


def picture_seconds(timeline: Timeline, brief: Brief, settings: CheckSettings) -> list[Finding]:
    """One picture held for long is dull; a label change is not a picture change (L82).

    In a scene that changes in steps each picture counts by itself (README 134).
    """
    findings: list[Finding] = []
    for run in _runs_of_one_picture(timeline):
        what = "the same picture is held for"
        held = sum(entry.length for entry in run)
        if run[0].changes:
            held = max(run[0].held_seconds)
        findings += _measure_finding(run[0].scene_number, what, held, settings, " s")
    return findings


def still_seconds(timeline: Timeline, brief: Brief, settings: CheckSettings) -> list[Finding]:
    """Something must change every few seconds: a camera, a clip, a traveller or the picture itself
    (README 134), not labels."""
    findings: list[Finding] = []
    for entry in timeline.entries:
        if _scene_is_moving(entry) or entry.clip_folder or entry.journey or entry.effects:
            continue
        what = "nothing changes for"
        longest = max(entry.held_seconds)
        findings += _measure_finding(entry.scene_number, what, longest, settings, " s")
    return findings


def change_picture_seconds(
    timeline: Timeline, brief: Brief, settings: CheckSettings
) -> list[Finding]:
    """A picture that is gone at once is a flicker, not a step of the change (README 134)."""
    findings: list[Finding] = []
    for entry in timeline.entries:
        if not entry.changes:
            continue
        for number, seconds in enumerate(entry.held_seconds, start=1):
            what = f"picture {number} of the change shows for"
            findings += _measure_finding(entry.scene_number, what, seconds, settings, " s")
    return findings


def same_picture_per_video(
    timeline: Timeline, brief: Brief, settings: CheckSettings
) -> list[Finding]:
    """The same picture file again and again makes the video look thin (L01)."""
    uses = Counter(entry.picture_path for entry in timeline.entries)
    most = max(uses.values())
    return _limit_finding(None, most, "uses of the same picture", settings)


def same_picture_in_a_row(
    timeline: Timeline, brief: Brief, settings: CheckSettings
) -> list[Finding]:
    """The same picture in scenes one after another (L01)."""
    longest = max(len(run) for run in _runs_of_one_picture(timeline))
    return _limit_finding(None, longest, "scenes in a row with the same picture", settings)


def camera_moves_per_video(
    timeline: Timeline, brief: Brief, settings: CheckSettings
) -> list[Finding]:
    """Too many scenes whose camera moves, a zoom or a slide, tire the eye (L14)."""
    count = sum(1 for entry in timeline.entries if _scene_is_moving(entry))
    return _limit_finding(None, count, "camera moves", settings)


def sound_effects_per_scene(
    timeline: Timeline, brief: Brief, settings: CheckSettings
) -> list[Finding]:
    """Too many effects in one scene crowd the voice (L31)."""
    findings: list[Finding] = []
    for entry in timeline.entries:
        findings += _limit_finding(entry.scene_number, len(entry.sounds), "sound effects", settings)
    return findings


def loudest_sound_effect(
    timeline: Timeline, brief: Brief, settings: CheckSettings
) -> list[Finding]:
    """An effect louder than the voice hides it (L31)."""
    levels = [sound.level for entry in timeline.entries for sound in entry.sounds]
    if not levels:
        return []
    return _measure_finding(None, "the loudest sound effect is", max(levels), settings, decimals=2)


def short_scene_dissolve(
    timeline: Timeline, brief: Brief, settings: CheckSettings
) -> list[Finding]:
    """A scene this short should come in with a hard cut; a dissolve eats most of it (L33).

    The profile check guarantees a min; the guard is for a caller that gives none.
    """
    if settings.min is None:
        return []
    return [
        (
            entry.scene_number,
            f"the scene is {entry.length:.1f} s and comes in with a dissolve, "
            f"a scene under {settings.min:.1f} s should come in with a cut",
        )
        for entry in timeline.entries
        if entry.comes_in is Transition.DISSOLVE and entry.length < settings.min
    ]


# The one list of checks the engine knows, in the order they run.
CHECKS: dict[str, KnownCheck] = {
    "words_per_voice_line": KnownCheck(on_brief=words_per_voice_line, takes_limits=True),
    "words_in_title": KnownCheck(on_brief=words_in_title, takes_limits=True),
    "shots_per_video": KnownCheck(on_brief=shots_per_video, takes_limits=True),
    "labels_per_scene": KnownCheck(on_brief=labels_per_scene, takes_limits=True),
    "must_show_per_picture": KnownCheck(on_brief=must_show_per_picture, takes_limits=True),
    "moving_scenes_per_video": KnownCheck(on_brief=moving_scenes_per_video, takes_limits=True),
    "scenes_with_effects": KnownCheck(
        on_brief=scenes_with_effects, takes_limits=True, takes_only_a_max=True
    ),
    "effect_kinds_per_scene": KnownCheck(
        on_brief=effect_kinds_per_scene, takes_limits=True, takes_only_a_max=True
    ),
    "effects_without_places": KnownCheck(on_brief=effects_without_places),
    "scenes_with_changes": KnownCheck(
        on_brief=scenes_with_changes, takes_limits=True, takes_only_a_max=True
    ),
    "changing_scenes_in_a_row": KnownCheck(
        on_brief=changing_scenes_in_a_row, takes_limits=True, takes_only_a_max=True
    ),
    "changes_per_scene": KnownCheck(
        on_brief=changes_per_scene, takes_limits=True, takes_only_a_max=True
    ),
    "no_effect_change_or_sound": KnownCheck(on_brief=no_effect_change_or_sound),
    "special_moves_per_video": KnownCheck(
        on_brief=special_moves_per_video,
        takes_limits=True,
        takes_only_a_max=True,
        takes_words=True,
        words_are_moves=True,
    ),
    "cranes_per_video": KnownCheck(
        on_brief=cranes_per_video,
        takes_limits=True,
        takes_only_a_max=True,
        takes_words=True,
        words_are_moves=True,
    ),
    "opposite_moves_in_a_row": KnownCheck(
        on_brief=opposite_moves_in_a_row, takes_words=True, words_are_move_pairs=True
    ),
    "picture_without_backup": KnownCheck(on_brief=picture_without_backup),
    "flagged_words": KnownCheck(on_brief=flagged_words, takes_words=True),
    "question_words": KnownCheck(on_brief=question_words, takes_words=True),
    "printed_words": KnownCheck(on_brief=printed_words, takes_words=True),
    "library_pictures": KnownCheck(
        on_library=library_pictures, takes_limits=True, takes_only_a_max=True
    ),
    # A text check: it reads the profile's text colours, so Validate runs it.
    "label_contrast": KnownCheck(on_text=label_contrast, takes_limits=True, takes_only_a_min=True),
    # Timing checks: they need the timeline, so the Render station runs them.
    "label_seconds": KnownCheck(
        on_timeline=label_seconds, takes_limits=True, takes_only_a_min=True
    ),
    "label_before_line_end": KnownCheck(
        on_timeline=label_before_line_end, takes_limits=True, takes_only_a_min=True
    ),
    "picture_seconds": KnownCheck(on_timeline=picture_seconds, takes_limits=True),
    "still_seconds": KnownCheck(on_timeline=still_seconds, takes_limits=True),
    "change_picture_seconds": KnownCheck(
        on_timeline=change_picture_seconds, takes_limits=True, takes_only_a_min=True
    ),
    "same_picture_per_video": KnownCheck(on_timeline=same_picture_per_video, takes_limits=True),
    "same_picture_in_a_row": KnownCheck(on_timeline=same_picture_in_a_row, takes_limits=True),
    "camera_moves_per_video": KnownCheck(on_timeline=camera_moves_per_video, takes_limits=True),
    "sound_effects_per_scene": KnownCheck(on_timeline=sound_effects_per_scene, takes_limits=True),
    "loudest_sound_effect": KnownCheck(on_timeline=loudest_sound_effect, takes_limits=True),
    "short_scene_dissolve": KnownCheck(
        on_timeline=short_scene_dissolve, takes_limits=True, takes_only_a_min=True
    ),
    # Video checks: they read the finished video, so the Check station runs them.
    "video_seconds": KnownCheck(on_video=video_seconds, takes_limits=True, takes_only_a_max=True),
    "black_seconds": KnownCheck(on_video=black_seconds, takes_limits=True, takes_only_a_max=True),
    "frozen_seconds": KnownCheck(on_video=frozen_seconds, takes_limits=True, takes_only_a_max=True),
    "jump": KnownCheck(on_video=jump),
    "odd_frame": KnownCheck(on_video=odd_frame),
    "empty_frame": KnownCheck(on_video=empty_frame, takes_limits=True, takes_only_a_max=True),
    "held_view": KnownCheck(on_video=held_view, takes_limits=True, takes_only_a_max=True),
    "hook_full_frame": KnownCheck(
        on_video=hook_full_frame, takes_limits=True, takes_only_a_max=True
    ),
    "hook_pop_in": KnownCheck(on_video=hook_pop_in, takes_limits=True, takes_only_a_max=True),
    "hook_motion": KnownCheck(on_video=hook_motion, takes_limits=True, takes_only_a_min=True),
    # Sound checks: the Check station reads the video's sound only when one of these is on.
    "audio_clipping": KnownCheck(on_video=audio_clipping, needs_sound=True),
    "audio_click": KnownCheck(on_video=audio_click, needs_sound=True),
    "hook_voice": KnownCheck(
        on_video=hook_voice, takes_limits=True, takes_only_a_max=True, needs_sound=True
    ),
}

VIDEO_CHECK_NAMES = tuple(name for name, known in CHECKS.items() if known.on_video is not None)


def sound_is_checked(checks: dict[str, CheckSettings]) -> bool:
    """Is any switched-on video check one that reads the sound?"""
    return any(known.needs_sound for _, known, _ in _switched_on(checks))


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


def camera_move_problems(checks: dict[str, CheckSettings], move_names: list[str]) -> list[str]:
    """B07: a move named in a camera check must be one of the profile's moves.

    A typo would otherwise switch the warning off without a word. `CHECKS` says which checks
    hold move names.
    """
    problems: list[str] = []
    for name, known in CHECKS.items():
        settings = checks.get(name)
        if settings is None:
            continue
        for word in settings.words:
            for problem in _word_move_problems(known, word, move_names):
                problems.append(f"checks.{name}: {problem}")
    return problems


def _word_move_problems(known: KnownCheck, word: str, move_names: list[str]) -> list[str]:
    """What is wrong with one word of a camera check: its names must be moves of the profile."""
    if known.words_are_move_pairs:
        names = _move_names(word)
        if len(names) != 2:
            return [f"'{word}' must be two move names, such as 'pan left, pan right'"]
    elif known.words_are_moves:
        names = [word]
    else:
        return []
    known_moves = ", ".join(move_names)
    return [
        f"'{name}' is not one of the camera moves: {known_moves}"
        for name in names
        if name not in move_names
    ]


def _problems_with_settings(known: KnownCheck, settings: CheckSettings) -> list[str]:
    """What is wrong with the limits and words one check was given."""
    problems: list[str] = []
    has_limit = settings.min is not None or settings.max is not None
    if has_limit and not known.takes_limits:
        problems.append("this check takes no min or max")
    if known.takes_only_a_min and settings.max is not None:
        problems.append("this check takes only a min")
    if known.takes_only_a_max and settings.min is not None:
        problems.append("this check takes only a max")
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


def _switched_on(
    checks: dict[str, CheckSettings],
) -> Iterator[tuple[str, KnownCheck, CheckSettings]]:
    """Every known check the profile switches on, in the table's order."""
    for name, known in CHECKS.items():
        settings = checks.get(name)
        if settings is not None and settings.on:
            yield name, known, settings


def _as_warnings(name: str, findings: list[Finding]) -> list[ValidationWarning]:
    return [
        ValidationWarning(
            check=name,
            scene_number=scene_number,
            message=message,
        )
        for scene_number, message in findings
    ]


def _as_video_warnings(name: str, findings: list[VideoFinding]) -> list[ValidationWarning]:
    return [
        ValidationWarning(
            check=name,
            scene_number=finding.scene_number,
            message=finding.message,
            at_seconds=finding.at_seconds,
        )
        for finding in findings
    ]


def run_checks(
    brief: Brief,
    checks: dict[str, CheckSettings],
    library_scenes: frozenset[int] = frozenset(),
    text: TextLook | None = None,
) -> tuple[ValidationWarning, ...]:
    """Run the brief, library and text checks the profile switches on; the timing checks wait.

    `library_scenes` holds the numbers of the scenes whose `Image` is a library picture, and
    `text` is the profile's text look; without it the text checks have nothing to read.
    """
    warnings: list[ValidationWarning] = []
    for name, known, settings in _switched_on(checks):
        if known.on_brief is not None:
            warnings += _as_warnings(name, known.on_brief(brief, settings))
        if known.on_library is not None:
            warnings += _as_warnings(name, known.on_library(library_scenes, brief, settings))
        if known.on_text is not None and text is not None:
            warnings += _as_warnings(name, known.on_text(text, settings))
    return tuple(warnings)


def run_timing_checks(
    timeline: Timeline, brief: Brief, checks: dict[str, CheckSettings]
) -> tuple[ValidationWarning, ...]:
    """Run the timing checks the profile switches on (README 55); the other checks are not run."""
    warnings: list[ValidationWarning] = []
    for name, known, settings in _switched_on(checks):
        if known.on_timeline is not None:
            warnings += _as_warnings(name, known.on_timeline(timeline, brief, settings))
    return tuple(warnings)


def run_video_checks(
    seen: VideoSeen, checks: dict[str, CheckSettings]
) -> tuple[ValidationWarning, ...]:
    """Run the video checks the profile switches on; each finding names its time and scene."""
    warnings: list[ValidationWarning] = []
    for name, known, settings in _switched_on(checks):
        if known.on_video is not None:
            warnings += _as_video_warnings(name, known.on_video(seen, settings))
    return tuple(warnings)
