"""The Validate station: find everything wrong in the brief before any work is spent on it.

Errors stop the run, so every problem found is raised together as one BriefWrongError and
the human can fix them all in one go. A missing end card or font is a wrong profile: it is
reported alone, before the brief is checked. Warnings (the taste checks) never stop a run.
The station only asks the project files port; it opens no file itself.
"""

from collections.abc import Sequence
from pathlib import Path, PurePath

from reelfactory.application.checks import run_checks
from reelfactory.application.outcome import RunOutcome
from reelfactory.domain.brief import Brief, Fact, Scene
from reelfactory.domain.errors import BriefWrongError, ProfileWrongError
from reelfactory.domain.exit_codes import ExitCode
from reelfactory.domain.job import Job
from reelfactory.domain.profile import CameraSettings, Profile
from reelfactory.domain.project_layout import (
    asset_not_found_message,
    sound_file_name,
    sound_leaves_project,
)
from reelfactory.domain.validation import ValidationWarning
from reelfactory.ports.project_files import ProjectFiles
from reelfactory.ports.tool import Tool

LINK_STARTS = ("http://", "https://")


class ValidateStation:
    """Validate in the station shape, so the pipeline runs it like the others.

    It is fast and uses no tool, so it always runs and has no "made from" to compare.
    """

    def __init__(self, profile: Profile, video_folder: Path, files: ProjectFiles) -> None:
        self._profile = profile
        self._video_folder = video_folder
        self._files = files

    @property
    def tools_used(self) -> tuple[Tool, ...]:
        return ()

    def run(self, job: Job) -> Job:
        """Raise BriefWrongError on errors; otherwise keep the warnings in the job."""
        warnings = run_validate(job.brief, self._profile, self._video_folder, self._files)
        return job.model_copy(update={"warnings": warnings})


def run_validate(
    brief: Brief, profile: Profile, video_folder: Path, files: ProjectFiles
) -> tuple[ValidationWarning, ...]:
    """Raise BriefWrongError with every error found; otherwise return the taste-check warnings."""
    _check_profile_files(profile, video_folder, files)
    problems = _id_problems(brief, video_folder)
    for scene in brief.scenes:
        problems += _image_problems(scene, video_folder, profile, files)
        problems += _sound_problems(scene, video_folder, profile, files)
        problem = camera_problem(scene, profile.settings.camera)
        if problem is not None:
            problems.append(problem)
    if profile.settings.facts.required:
        problems += _fact_problems(brief.facts)
    if problems:
        raise BriefWrongError(problems)
    return run_checks(brief, profile.settings.checks)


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


def _id_problems(brief: Brief, video_folder: Path) -> list[str]:
    """B02: the brief's id must be the name of the video's folder."""
    if brief.id == video_folder.name:
        return []
    return [f"the brief's id is '{brief.id}', but its folder is named '{video_folder.name}'"]


def _image_problems(
    scene: Scene, video_folder: Path, profile: Profile, files: ProjectFiles
) -> list[str]:
    """B03: a named image must be inside the project folders and be found by the lookup."""
    name = scene.image
    if name is None:
        return []
    path = PurePath(name)
    if path.is_absolute() or ".." in path.parts:
        return [f"scene {scene.number}: image '{name}' leaves the project folders"]
    if files.find_asset(name, video_folder, profile.name) is None:
        return [
            asset_not_found_message("image", scene.number, name, video_folder.name, profile.name)
        ]
    return []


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


def _check_profile_files(profile: Profile, video_folder: Path, files: ProjectFiles) -> None:
    """A profile whose end card or font file is nowhere is a wrong profile, not a wrong brief."""
    wanted: list[tuple[str, str]] = [("font", profile.settings.text.font)]
    end_card = profile.settings.end_card
    if end_card is not None:
        wanted.append(("end card", end_card.file))
    problems = [
        f"profile '{profile.name}': the {kind} '{name}' was not found"
        for kind, name in wanted
        if files.find_asset(name, video_folder, profile.name) is None
    ]
    if problems:
        raise ProfileWrongError(problems)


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
