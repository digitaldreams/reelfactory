"""The Validate station: find everything wrong in the brief before any work is spent on it.

Errors stop the run, so every problem found is raised together as one BriefWrongError and
the human can fix them all in one go. Warnings (the taste checks) never stop a run.
The station only asks the project files port; it opens no file itself.
"""

from pathlib import Path, PurePath

from reelfactory.application.checks import run_checks
from reelfactory.domain.brief import Brief, Fact, Scene
from reelfactory.domain.errors import BriefWrongError
from reelfactory.domain.job import Job
from reelfactory.domain.profile import Profile
from reelfactory.domain.project_layout import image_not_found_message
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
    problems = _id_problems(brief, video_folder)
    for scene in brief.scenes:
        problems += _image_problems(scene, video_folder, profile, files)
    if profile.settings.facts.required:
        problems += _fact_problems(brief.facts)
    if problems:
        raise BriefWrongError(problems)
    return run_checks(brief, profile.settings.checks)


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
        return [image_not_found_message(scene.number, name, video_folder.name, profile.name)]
    return []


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
