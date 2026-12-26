"""The ending of `reel make <brief> --pictures-only` (B111, README 141).

Only Validate, Pictures and Changes ran, so there is no report and no video. The owner reads
these lines in the morning, so they say where the pictures are, how many things want a look,
and what is left to do before the real build: place the effects, make the voice take.
"""

from pathlib import Path

from reelfactory.application.outcome import Ending, RunOutcome
from reelfactory.domain.exit_codes import exit_code_of
from reelfactory.domain.job import Job, Station
from reelfactory.domain.project_layout import PICTURES_FOLDER
from reelfactory.ports.project_files import ProjectFiles

# The stations a pictures-only run runs. Only their flags count for its exit code.
PICTURES_ONLY_STATIONS = (Station.VALIDATE, Station.PICTURES, Station.CHANGES)


def pictures_only_ending(
    brief_path: Path, video_folder: Path, take: Path | None, files: ProjectFiles
) -> Ending:
    """The ending for this brief; `take` is where the voice take goes, None on a page without one.

    The take is looked for when the run ends, not when it starts, so a take made meanwhile
    is not asked for again.
    """

    def ending(job: Job) -> RunOutcome:
        lines = [
            f"The pictures are painted, in {video_folder / PICTURES_FOLDER}.",
            "No voice, report or video was made.",
            *_things_to_look_at(job, brief_path),
            *_next_steps(job, brief_path, take, files),
        ]
        return RunOutcome(exit_code_of(job, PICTURES_ONLY_STATIONS), "\n".join(lines))

    return ending


def _things_to_look_at(job: Job, brief_path: Path) -> list[str]:
    count = len(job.warnings) + len(job.flags_from(PICTURES_ONLY_STATIONS))
    if count == 0:
        return []
    things = "1 thing" if count == 1 else f"{count} things"
    return [
        f"{things} to look at: `uv run reel status` shows the flags (an older build's too), "
        f"`uv run reel check {brief_path}` the warnings."
    ]


def _next_steps(job: Job, brief_path: Path, take: Path | None, files: ProjectFiles) -> list[str]:
    steps = [_places_step(job, number) for number in _scenes_needing_places(job)]
    if take is not None and not files.file_exists(take):
        steps.append(
            f"Make the voice take from the text of `uv run reel script {brief_path}` "
            f"and save it as {take}."
        )
    todo = ["First:", *(f"- {step}" for step in steps)] if steps else []
    return [*todo, f"Then: uv run reel make {brief_path}"]


def _scenes_needing_places(job: Job) -> list[int]:
    return [
        scene.number
        for scene in job.brief.scenes
        if any(not effect.places for effect in scene.effects)
    ]


def _places_step(job: Job, scene_number: int) -> str:
    record = job.record_for(scene_number, Station.PICTURES)
    picture = "its picture" if record is None else record.result
    return f"Scene {scene_number}: look at {picture} and write the places of its effects."
