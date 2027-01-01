"""The Validate station: find everything wrong in the brief before any work is spent on it.

Errors stop the run, so every problem found is raised together as one BriefWrongError and
the human can fix them all in one go. A missing end card or font is a wrong profile: it is
reported alone, before the brief is checked. Warnings (the taste checks, the font and width
warnings) never stop a run. The station asks the project files port and the renderer, which
knows what its font can draw and how wide it draws; it opens no file itself.
"""

import unicodedata
from collections.abc import Sequence
from itertools import pairwise
from pathlib import Path, PurePath
from typing import Literal

from reelfactory.application.checks import descriptions_of, run_checks, starts_a_word
from reelfactory.application.outcome import RunOutcome
from reelfactory.application.post_reader import post_file_problems
from reelfactory.domain.brief import Brief, Fact, Scene, TimedItem
from reelfactory.domain.errors import BriefWrongError, ProfileWrongError
from reelfactory.domain.exit_codes import ExitCode
from reelfactory.domain.job import Job, Station
from reelfactory.domain.profile import CameraSettings, Profile, ToolPort
from reelfactory.domain.project_layout import (
    asset_not_found_message,
    sound_file_name,
    sound_leaves_project,
)
from reelfactory.domain.spoken import written_words
from reelfactory.domain.validation import ValidationWarning
from reelfactory.ports.project_files import ProjectFiles
from reelfactory.ports.renderer import Renderer
from reelfactory.ports.tool import Tool

LINK_STARTS = ("http://", "https://")
# Not a profile check: it is always on, so it is not in the list of check names (README 60).
FONT_CHECK = "font_cannot_draw"
# Also always on, for the same reason: `[text] widest_line` is its only setting (B60).
WIDTH_CHECK = "word_too_wide"


class ValidateStation:
    """Validate in the station shape, so the pipeline runs it like the others.

    It is fast, so it always runs and has no "made from" to compare. Its only tool is the
    renderer, asked which characters the font cannot draw (decision 54) and which words are
    wider than a line (decision 96), and released after the station.
    """

    def __init__(
        self, profile: Profile, video_folder: Path, files: ProjectFiles, renderer: Renderer
    ) -> None:
        self._profile = profile
        self._video_folder = video_folder
        self._files = files
        self._renderer = renderer

    @property
    def name(self) -> Station:
        return Station.VALIDATE

    @property
    def tools_used(self) -> tuple[Tool, ...]:
        return (self._renderer,)

    def run(self, job: Job) -> Job:
        """Raise BriefWrongError on errors; otherwise keep the warnings in the job."""
        warnings = run_validate(
            job.brief, self._profile, self._video_folder, self._files, self._renderer
        )
        return job.model_copy(update={"warnings": warnings})


def validate_for_check(
    brief: Brief, profile: Profile, video_folder: Path, files: ProjectFiles, renderer: Renderer
) -> tuple[ValidationWarning, ...]:
    """`reel check`: validate the brief and the video's `post.toml` (B128), all problems together.

    Only a plain wrong brief is joined with the post problems; a subclass (a wrong profile, a
    number that cannot be said) passes through unchanged and keeps its own kind.
    `reel make` does not use this: it keeps `run_validate`.
    """
    post_problems = post_file_problems(files, video_folder)
    try:
        warnings = run_validate(brief, profile, video_folder, files, renderer)
    except BriefWrongError as error:
        if type(error) is not BriefWrongError:
            raise  # a wrong profile or an unsayable number keeps its own kind
        raise BriefWrongError([*error.problems, *post_problems]) from error
    if post_problems:
        raise BriefWrongError(post_problems)
    return warnings


def run_validate(
    brief: Brief, profile: Profile, video_folder: Path, files: ProjectFiles, renderer: Renderer
) -> tuple[ValidationWarning, ...]:
    """Raise BriefWrongError with every error found; otherwise return the taste-check warnings."""
    font_path = _check_profile_files(profile, video_folder, files)
    problems = _id_problems(brief, video_folder)
    for scene in brief.scenes:
        problems += _image_problems(scene, video_folder, profile, files)
        problems += _sound_problems(scene, video_folder, profile, files)
        problem = camera_problem(scene, profile.settings.camera)
        if problem is not None:
            problems.append(problem)
        problems += _moving_scene_problems(scene, profile)
        problems += _journey_problems(scene, video_folder, profile, files)
        problems += _effect_problems(scene, video_folder, profile, files)
        problems += _change_problems(scene, profile)
    if profile.settings.facts.required:
        problems += _fact_problems(brief.facts)
    if problems:
        raise BriefWrongError(problems)
    library_scenes = _library_picture_scenes(brief, profile, video_folder, files)
    taste_warnings = run_checks(
        brief, profile.settings.checks, library_scenes, text=profile.settings.text
    )
    return (
        taste_warnings
        + _font_warnings(brief, profile, font_path, renderer)
        + _width_warnings(brief, profile, font_path, renderer)
    )


def check_outcome(warnings: Sequence[ValidationWarning]) -> RunOutcome:
    """The outcome of `reel check` on a brief with no errors.

    Nothing is built, so the codes mean: BUILT_CLEAN is "ready", BUILT_WITH_THINGS_TO_LOOK_AT is
    "ready with things to look at", and BRIEF_WRONG (from `run_setup`) is "wrong".
    """
    if not warnings:
        return RunOutcome(ExitCode.BUILT_CLEAN, "The brief is ready.")
    lines = [_warning_line(warning) for warning in warnings]
    message = "The brief is ready, with things to look at:\n" + "\n".join(lines)
    return RunOutcome(ExitCode.BUILT_WITH_THINGS_TO_LOOK_AT, message)


def _warning_line(warning: ValidationWarning) -> str:
    where = "whole video" if warning.scene_number is None else f"scene {warning.scene_number}"
    return f"- {warning.check}, {where}: {warning.message}"


def _font_warnings(
    brief: Brief, profile: Profile, font_path: Path, renderer: Renderer
) -> tuple[ValidationWarning, ...]:
    """B05: a warning for each character of the title or a label that the `[text]` font lacks.

    `font_path` is where the lookup found the profile's font.
    """
    font_name = profile.settings.text.font
    on_screen: list[tuple[int | None, str, str]] = [(None, "title", brief.title)]
    for scene in brief.scenes:
        on_screen += [(scene.number, "label", name) for name in scene.names_on_screen]
    warnings: list[ValidationWarning] = []
    for scene_number, kind, text in on_screen:
        for character in renderer.characters_it_cannot_draw(text, font_path):
            name = unicodedata.name(character, "no name")
            message = (
                f"the font '{font_name}' cannot draw '{character}' ({name}) in the {kind} '{text}'"
            )
            warnings.append(
                ValidationWarning(check=FONT_CHECK, scene_number=scene_number, message=message)
            )
    return tuple(warnings)


def _width_warnings(
    brief: Brief, profile: Profile, font_path: Path, renderer: Renderer
) -> tuple[ValidationWarning, ...]:
    """B60: a warning for each word of the title or a label wider than `[text] widest_line`.

    Text wraps only between words, so such a word runs off its line. The title and the labels
    are drawn at their own sizes, so each is measured at its own.
    """
    text = profile.settings.text
    on_screen: list[tuple[int | None, str, str, int]] = [
        (None, "title", brief.title, text.title_size)
    ]
    for scene in brief.scenes:
        on_screen += [
            (scene.number, "label", name, text.label_size) for name in scene.names_on_screen
        ]
    warnings: list[ValidationWarning] = []
    for scene_number, kind, shown, size in on_screen:
        for word in renderer.words_wider_than(shown, font_path, size, text.widest_line):
            message = (
                f"the word '{word}' in the {kind} '{shown}' is wider than "
                f"{text.widest_line} pixels at size {size}, so it runs off its line"
            )
            warnings.append(
                ValidationWarning(check=WIDTH_CHECK, scene_number=scene_number, message=message)
            )
    return tuple(warnings)


def _id_problems(brief: Brief, video_folder: Path) -> list[str]:
    """B02: the brief's id must be the name of the video's folder."""
    if brief.id == video_folder.name:
        return []
    return [f"the brief's id is '{brief.id}', but its folder is named '{video_folder.name}'"]


def _image_problems(
    scene: Scene, video_folder: Path, profile: Profile, files: ProjectFiles
) -> list[str]:
    """B03: a named image must be inside the project folders and be found by the lookup."""
    if scene.image is None:
        return []
    return _picture_file_problems("image", scene.image, scene, video_folder, profile, files)


def _picture_file_problems(
    kind: Literal["image", "traveller", "effect"],
    name: str,
    scene: Scene,
    video_folder: Path,
    profile: Profile,
    files: ProjectFiles,
) -> list[str]:
    path = PurePath(name)
    if path.is_absolute() or ".." in path.parts:
        return [f"scene {scene.number}: {kind} '{name}' leaves the project folders"]
    if files.find_asset(name, video_folder, profile.name) is None:
        return [asset_not_found_message(kind, scene.number, name, video_folder.name, profile.name)]
    return []


def _library_picture_scenes(
    brief: Brief, profile: Profile, video_folder: Path, files: ProjectFiles
) -> frozenset[int]:
    """The scenes whose `Image` is in the page theme or `shared/`, not in the video's folder."""
    scenes: set[int] = set()
    for scene in brief.scenes:
        if scene.image is None:
            continue
        found = files.find_asset(scene.image, video_folder, profile.name)
        if found is not None and not found.is_relative_to(video_folder):
            scenes.add(scene.number)
    return frozenset(scenes)


def _sound_problems(
    scene: Scene, video_folder: Path, profile: Profile, files: ProjectFiles
) -> list[str]:
    """B55: a named sound must stay inside the project folders and be found by the lookup."""
    problems: list[str] = []
    for sound in scene.sounds:
        name = sound.text
        file_name = sound_file_name(name)
        if sound_leaves_project(name):
            problems.append(f"scene {scene.number}: sound '{name}' leaves the project folders")
        elif files.find_asset(file_name, video_folder, profile.name) is None:
            problems.append(
                asset_not_found_message(
                    "sound",
                    scene.number,
                    file_name,
                    video_folder.name,
                    profile.name,
                )
            )
    return problems


def camera_problem(scene: Scene, camera: CameraSettings) -> str | None:
    """A plain message when the scene's `Camera` is not a move of the profile, else None."""
    if scene.camera is None or scene.camera in camera.moves:
        return None
    known = ", ".join(camera.moves)
    return (
        f"scene {scene.number}: camera '{scene.camera}' is not a move of the profile, "
        f"known moves: {known}"
    )


def _moving_scene_problems(scene: Scene, profile: Profile) -> list[str]:
    """B43: a scene with a `Motion` line has no camera move, no timing cue and no people.

    A video model draws people badly, and a cue cannot land on a clip that loops (README 90). It
    also has a picture description, because its shot is filmed from words (README 124).
    """
    if scene.motion is None:
        return []
    return (
        _moving_style_problems(scene, profile)
        + _moving_image_problems(scene)
        + _moving_camera_problems(scene, profile.settings.camera)
        + _moving_cue_problems(scene)
        + _moving_people_problems(scene, profile.settings.motion.people_words)
    )


def _moving_style_problems(scene: Scene, profile: Profile) -> list[str]:
    """A filmed scene in a look the motion tool cannot match stands out from the others."""
    if profile.can_be_filmed:
        return []
    return [
        f"scene {scene.number}: this picture style cannot be filmed (its file in styles/ does not "
        "say `filmed = true`), so take the Motion line out"
    ]


def _moving_image_problems(scene: Scene) -> list[str]:
    if scene.image is None:
        return []
    return [
        f"scene {scene.number}: a moving scene is filmed from words, so it needs a Picture "
        "description, not an Image"
    ]


def _moving_camera_problems(
    scene: Scene, camera: CameraSettings, kind: str = "a moving scene"
) -> list[str]:
    """Such a scene gets the profile's still move; it may only name a move that holds still."""
    if camera.still_move_name() is None:
        return [f"scene {scene.number}: {kind} needs a still camera move, the profile has none"]
    named = camera.moves.get(scene.camera) if scene.camera is not None else None
    if named is None or named.is_still:
        return []  # no camera named, or an unknown one that `camera_problem` reports
    return [
        f"scene {scene.number}: {kind} has no camera move, but it names camera '{scene.camera}'"
    ]


def _moving_cue_problems(scene: Scene) -> list[str]:
    cued = [
        item.text
        for item in (*scene.labels, *scene.sounds)
        if item.cue_word is not None or item.cue_seconds is not None
    ]
    return [
        f"scene {scene.number}: a moving scene has no timing cues, but '{text}' has one"
        for text in cued
    ]


def _moving_people_problems(scene: Scene, people_words: list[str]) -> list[str]:
    text = descriptions_of(scene)
    return [
        f"scene {scene.number}: a moving scene has no people, "
        f"but its picture description has the word '{word}'"
        for word in people_words
        if starts_a_word(text, word)
    ]


def _journey_problems(
    scene: Scene, video_folder: Path, profile: Profile, files: ProjectFiles
) -> list[str]:
    """README 131: a traveller needs a page with a `[journey]` look, a picture file, a camera
    that holds still, and stops inside the frame that the voice names one after another."""
    if scene.traveller is None:
        return []
    settings = profile.settings
    where = f"scene {scene.number}"
    problems = _picture_file_problems(
        "traveller", scene.traveller, scene, video_folder, profile, files
    )
    problems += _moving_camera_problems(scene, settings.camera, "a scene with a Traveller")
    if settings.journey is None:
        problems.append(f"{where}: this page has no [journey] table, so it cannot have a Traveller")
    if scene.motion is not None:
        problems.append(f"{where}: a scene has a Traveller or a Motion line, not both")
    problems += [
        f"{where}: the stop '{stop.text}' ({stop.x}, {stop.y}) is outside the "
        f"{settings.video.width}x{settings.video.height} frame"
        for stop in scene.stops
        if stop.x >= settings.video.width or stop.y >= settings.video.height
    ]
    return problems + _stop_order_problems(scene)


def _effect_problems(
    scene: Scene, video_folder: Path, profile: Profile, files: ProjectFiles
) -> list[str]:
    """README 132: effects need a page with an `[effects]` look, a painting that is not a clip,
    places inside the frame, and the files they name."""
    if not scene.effects:
        return []
    where = f"scene {scene.number}"
    video = profile.settings.video
    problems: list[str] = []
    if profile.settings.effects is None:
        problems.append(f"{where}: this page has no [effects] table, so it cannot have an Effect")
    if scene.motion is not None:
        problems.append(f"{where}: a scene has an Effect or a Motion line, not both")
    for effect in scene.effects:
        if any(place.x > video.width or place.y > video.height for place in effect.places):
            problems.append(
                f"{where}: the effect '{effect.text}' has a place outside the "
                f"{video.width}x{video.height} frame"
            )
        if effect.file is not None:
            problems += _picture_file_problems(
                "effect", effect.file, scene, video_folder, profile, files
            )
    return problems


def _stop_order_problems(scene: Scene) -> list[str]:
    """Each stop is reached after the one before; only the first may have no cue (scene start)."""
    where = f"scene {scene.number}"
    _, *later = scene.stops
    without_cue = [s.text for s in later if s.cue_word is None and s.cue_seconds is None]
    if without_cue:
        return [
            f"{where}: the stop '{name}' needs a cue, only the first may have none"
            for name in without_cue
        ]
    return _cue_order_problems(scene, scene.stops, "stop")


def _change_problems(scene: Scene, profile: Profile) -> list[str]:
    """README 134: a scene that changes needs a page that can change a picture, a camera that
    holds still, nothing else that moves, and a cue for each change, one after another."""
    if not scene.changes:
        return []
    where = f"scene {scene.number}"
    problems = _moving_camera_problems(scene, profile.settings.camera, "a scene with a Change")
    if ToolPort.PICTURE_CHANGER not in profile.settings.adapters:
        problems.append(
            f"{where}: this page has no [adapters.picture_changer], so it cannot have a Change"
        )
    others = {"Traveller": scene.traveller, "Motion": scene.motion, "Effect": scene.effects}
    problems += [
        f"{where}: a scene has a Change or a line with {name}, not both"
        for name, value in others.items()
        if value
    ]
    without_cue = [c.text for c in scene.changes if c.cue_word is None and c.cue_seconds is None]
    if without_cue:
        return problems + [f"{where}: the change '{text}' needs a cue" for text in without_cue]
    return problems + _cue_order_problems(scene, scene.changes, "change")


def _cue_order_problems(scene: Scene, items: Sequence[TimedItem], kind: str) -> list[str]:
    """Each stop or change must be cued later than the one before.

    Words and seconds cannot be compared before the voice exists, so one scene uses one kind.
    """
    where = f"scene {scene.number}"
    cued = [item for item in items if item.cue_word is not None or item.cue_seconds is not None]
    if len({item.cue_word is None for item in cued}) > 1:
        return [f"{where}: its {kind}s must all be cued by words or all by seconds"]
    when = [_cue_order(scene.line, item) for item in items]
    return [
        f"{where}: the {kind} '{item.text}' must be cued later than the {kind} '{before.text}'"
        for (before, at_before), (item, at) in pairwise(zip(items, when, strict=True))
        if at <= at_before
    ]


def _cue_order(line: str, item: TimedItem) -> float:
    """Something that grows with the time of the cue: its seconds, or its word's place in the line.

    No cue is the scene start, which comes before both.
    """
    if item.cue_seconds is not None:
        return item.cue_seconds
    if item.cue_word is None:
        return -1
    words, cue = written_words(line), written_words(item.cue_word)
    return next(i for i in range(len(words)) if words[i : i + len(cue)] == cue)


def _check_profile_files(profile: Profile, video_folder: Path, files: ProjectFiles) -> Path:
    """A profile whose end card or font file is nowhere is a wrong profile, not a wrong brief.

    Returns the font's path, found by the same lookup, for the font warnings.
    """
    problems: list[str] = []
    font_name = profile.settings.text.font
    font_path = files.find_asset(font_name, video_folder, profile.name)
    if font_path is None:
        problems.append(f"profile '{profile.name}': the font '{font_name}' was not found")
    end_card = profile.settings.end_card
    if end_card is not None and files.find_asset(end_card.file, video_folder, profile.name) is None:
        problems.append(f"profile '{profile.name}': the end card '{end_card.file}' was not found")
    # `font_path is None` is also in `problems`; this test is here so the type checker knows
    # that the path below is not None.
    if problems or font_path is None:
        raise ProfileWrongError(problems)
    return font_path


def _fact_problems(facts: tuple[Fact, ...]) -> list[str]:
    """B04: when the profile asks for facts, there must be some, each with a source link.

    A link is text starting with `http://` or `https://`; nothing more is checked.
    """
    if not facts:
        return ["the profile requires facts, but the brief has none"]
    return [
        f"fact '{fact.claim}' has no source link"
        for fact in facts
        if not fact.source.startswith(LINK_STARTS)
    ]
