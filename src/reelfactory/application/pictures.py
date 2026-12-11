"""The Pictures station: one picture for every scene.

A supplied image is used as it is: no generation and no check (B23). A description makes one
picture with the image generator. A tool that makes nothing leaves the scene with nothing
usable (README 32); this step has one option per scene, so that is the "nothing usable" error.
Skipping and flagging an option starts when a scene has more than one option.
"""

from pathlib import Path

from reelfactory.application.made_from import adapter_text, is_up_to_date, short_digest
from reelfactory.domain.brief import Scene
from reelfactory.domain.errors import BriefWrongError, NothingUsableError
from reelfactory.domain.job import Job, Station, StationRecord
from reelfactory.domain.profile import Profile, ToolPort
from reelfactory.domain.project_layout import PICTURES_FOLDER, asset_not_found_message
from reelfactory.ports.image_generator import ImageGenerator
from reelfactory.ports.project_files import ProjectFiles
from reelfactory.ports.tool import Tool


class PicturesStation:
    """Makes or finds the picture of each scene and records its name in the job."""

    def __init__(
        self,
        image_generator: ImageGenerator,
        profile: Profile,
        video_folder: Path,
        files: ProjectFiles,
    ) -> None:
        self._image_generator = image_generator
        self._profile = profile
        self._video_folder = video_folder
        self._files = files

    @property
    def tools_used(self) -> tuple[Tool, ...]:
        return (self._image_generator,)

    def run(self, job: Job) -> Job:
        for scene in job.brief.scenes:
            job = self._picture_for(job, scene)
        return job

    def _picture_for(self, job: Job, scene: Scene) -> Job:
        if scene.image is not None:
            return self._use_supplied_image(job, scene, scene.image)
        assert scene.picture is not None, "a Scene has exactly one of picture or image"
        return self._generate(job, scene, scene.picture)

    def _use_supplied_image(self, job: Job, scene: Scene, image_name: str) -> Job:
        """B23: keep the brief's name, make nothing; only the file's fingerprint is read."""
        found = self._files.find_asset(image_name, self._video_folder, self._profile.name)
        if found is None:
            raise BriefWrongError(
                [
                    asset_not_found_message(
                        "image",
                        scene.number,
                        image_name,
                        self._video_folder.name,
                        self._profile.name,
                    )
                ]
            )
        made_from = {
            "scene.image": image_name,
            f"file.{image_name}": self._files.fingerprint(found),
        }
        if is_up_to_date(job, scene.number, Station.PICTURES, made_from):
            return job
        return self._record(job, scene, image_name, made_from)

    def _generate(self, job: Job, scene: Scene, description: str) -> Job:
        made_from = {
            "scene.picture": description,
            "prompt.picture-style": short_digest(self._profile.picture_style),
            "adapter.image_generator": adapter_text(self._profile, ToolPort.IMAGE_GENERATOR),
        }
        if is_up_to_date(job, scene.number, Station.PICTURES, made_from):
            return job
        result = f"{PICTURES_FOLDER}/scene-{scene.number}.png"
        made = self._image_generator.generate(
            description, self._profile.picture_style, self._video_folder / result
        )
        if not made:
            raise NothingUsableError(f"scene {scene.number}: the image generator made no picture")
        return self._record(job, scene, result, made_from)

    def _record(self, job: Job, scene: Scene, result: str, made_from: dict[str, str]) -> Job:
        record = StationRecord(
            scene_number=scene.number,
            station=Station.PICTURES,
            result=result,
            made_from=made_from,
        )
        return job.with_record(record)
