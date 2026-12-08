"""The Validate station: find everything wrong in the brief before any work is spent on it.

Errors stop the run, so every problem found is raised together as one BriefWrongError and
the human can fix them all in one go. Warnings (the taste checks) never stop a run.
The station only asks the project files port; it opens no file itself.
"""

from pathlib import Path, PurePath

from reelfactory.application.checks import run_checks
from reelfactory.domain.brief import Brief, Fact, Scene
from reelfactory.domain.errors import BriefWrongError
from reelfactory.domain.profile import Profile
from reelfactory.domain.project_layout import asset_places_as_text
from reelfactory.domain.validation import ValidationWarning
from reelfactory.ports.project_files import ProjectFiles

LINK_STARTS = ("http://", "https://")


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
    where = f"scene {scene.number}"
    path = PurePath(name)
    if path.is_absolute() or ".." in path.parts:
        return [f"{where}: image '{name}' leaves the project folders"]
    if files.find_asset(name, video_folder, profile.name) is None:
        places = ", ".join(asset_places_as_text(video_folder.name, profile.name))
        return [f"{where}: image '{name}' was not found in any of: {places}"]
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
