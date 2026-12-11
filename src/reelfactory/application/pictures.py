"""The Pictures station: one picture for every scene.

A supplied image is used as it is: no generation and no check (B23). A description is painted
in rounds across all scenes (README 80, B24): round k paints option k for every scene that has
no passing option yet, then checks all of them, so the image model and the vision model are
never loaded together. The first option that passes is taken and no more are painted (B11).
A paint that makes nothing skips that one option (B19, B94). A scene with no passing option
takes its closest one and is flagged. Every option and its answers go in the job (B22).
"""

from dataclasses import dataclass, field
from pathlib import Path

from reelfactory.application.made_from import adapter_text, is_up_to_date, short_digest
from reelfactory.application.scene_questions import PictureQuestions, questions_for_scene
from reelfactory.domain.brief import Scene
from reelfactory.domain.errors import BriefWrongError, NothingUsableError
from reelfactory.domain.job import (
    Job,
    PictureAnswer,
    PictureDescription,
    PictureOption,
    Station,
    StationRecord,
    WeakResultFlag,
)
from reelfactory.domain.picture_questions import QuestionKind
from reelfactory.domain.profile import Profile, ToolPort
from reelfactory.domain.project_layout import PICTURES_FOLDER, asset_not_found_message
from reelfactory.ports.image_generator import ImageGenerator
from reelfactory.ports.project_files import ProjectFiles
from reelfactory.ports.tool import Tool
from reelfactory.ports.vision_model import VisionModel


@dataclass
class _SceneWork:
    """A scene being painted: its questions and its options so far, in the order tried."""

    scene: Scene
    description: str
    questions: PictureQuestions
    made_from: dict[str, str]
    options: list[PictureOption] = field(default_factory=list)

    @property
    def has_pass(self) -> bool:
        return any(option.passed for option in self.options)


class PicturesStation:
    """Makes or finds the picture of each scene and records its name in the job."""

    def __init__(
        self,
        image_generator: ImageGenerator,
        vision_model: VisionModel,
        profile: Profile,
        video_folder: Path,
        files: ProjectFiles,
    ) -> None:
        self._image_generator = image_generator
        self._vision_model = vision_model
        self._profile = profile
        self._video_folder = video_folder
        self._files = files

    @property
    def tools_used(self) -> tuple[Tool, ...]:
        return (self._image_generator, self._vision_model)

    def run(self, job: Job) -> Job:
        to_paint: list[_SceneWork] = []
        for scene in job.brief.scenes:
            if scene.image is not None:
                job = self._use_supplied_image(job, scene, scene.image)
                continue
            assert scene.picture is not None, "a Scene has exactly one of picture or image"
            work = self._work_for(scene, scene.picture)
            if not is_up_to_date(job, scene.number, Station.PICTURES, work.made_from):
                to_paint.append(work)
        self._paint_and_check_in_rounds(to_paint)
        for work in to_paint:
            if not _painted_options(work):
                raise NothingUsableError(
                    f"scene {work.scene.number}: the image generator made nothing "
                    f"in any of the {len(work.options)} options tried"
                )
        # Records are saved only now: a station that stops with an error keeps nothing (35).
        for work in to_paint:
            job = job.with_record(self._picture_record(work))
        return job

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
        record = StationRecord(
            scene_number=scene.number,
            station=Station.PICTURES,
            result=image_name,
            made_from=made_from,
        )
        return job.with_record(record)

    def _work_for(self, scene: Scene, description: str) -> _SceneWork:
        """The scene's questions are worked out once; they also decide if the picture is stale."""
        questions = questions_for_scene(scene, self._profile)
        made_from = {
            "scene.picture": description,
            "prompt.picture-style": short_digest(self._profile.picture_style),
            "prompt.picture-check": short_digest(self._profile.picture_check),
            "questions.checks": short_digest("\n".join(questions.checks)),
            "questions.facts": short_digest("\n".join(questions.facts)),
            "adapter.image_generator": adapter_text(self._profile, ToolPort.IMAGE_GENERATOR),
            "adapter.vision_model": adapter_text(self._profile, ToolPort.VISION_MODEL),
            "pictures.options": str(self._profile.settings.pictures.options),
        }
        return _SceneWork(scene, description, questions, made_from)

    def _paint_and_check_in_rounds(self, all_work: list[_SceneWork]) -> None:
        """README 80. Round k: paint option k for every scene without a pass, then check them.

        All painting comes before all checking, so the image model and the vision model are
        never loaded together (B24).
        """
        for option_number in range(1, self._profile.settings.pictures.options + 1):
            waiting = [work for work in all_work if not work.has_pass]
            for work in waiting:
                work.options.append(self._paint(work, option_number))
            for work in waiting:
                newest = work.options[-1]
                if newest.painted:
                    work.options[-1] = self._check(work, newest)

    def _paint(self, work: _SceneWork, option_number: int) -> PictureOption:
        """Paint one option. When nothing is made the option says so and is never checked."""
        file = f"{PICTURES_FOLDER}/scene-{work.scene.number}-{option_number}.png"
        painted = self._image_generator.generate(
            work.description, self._profile.picture_style, self._video_folder / file
        )
        return PictureOption(file=file, from_description=PictureDescription.MAIN, painted=painted)

    def _check(self, work: _SceneWork, option: PictureOption) -> PictureOption:
        """Ask the checks, then the facts, in two calls; it passes when every answer is yes."""
        answers = (
            *self._ask(option, work.questions.checks, work.description, QuestionKind.CHECK),
            *self._ask(option, work.questions.facts, work.description, QuestionKind.FACT),
        )
        passed = all(answer.answer is True for answer in answers)
        return option.model_copy(update={"answers": answers, "passed": passed})

    def _ask(
        self,
        option: PictureOption,
        questions: tuple[str, ...],
        description: str,
        kind: QuestionKind,
    ) -> tuple[PictureAnswer, ...]:
        """One call; no call when there are no questions. No reply is recorded as None (78)."""
        if not questions:
            return ()
        replies = self._vision_model.answer_yes_no(
            self._video_folder / option.file,
            questions,
            self._profile.picture_check,
            description,
            kind,
        )
        if replies is None:
            return tuple(PictureAnswer(question=q, kind=kind, answer=None) for q in questions)
        return tuple(
            PictureAnswer(question=q, kind=kind, answer=reply)
            for q, reply in zip(questions, replies, strict=True)
        )

    def _picture_record(self, work: _SceneWork) -> StationRecord:
        """The scene's record: the passing option, or else the closest one. Flags tell the rest."""
        painted = _painted_options(work)
        chosen = next((option for option in painted if option.passed), None)
        if chosen is None:
            # min keeps the first of equals, so a tie goes to the earlier option.
            chosen = min(painted, key=_not_yes_count)
        return StationRecord(
            scene_number=work.scene.number,
            station=Station.PICTURES,
            result=chosen.file,
            made_from=work.made_from,
            flags=_flags_of(work, chosen),
            picture_options=tuple(work.options),
        )


def _painted_options(work: _SceneWork) -> list[PictureOption]:
    return [option for option in work.options if option.painted]


def _flags_of(work: _SceneWork, chosen: PictureOption) -> tuple[WeakResultFlag, ...]:
    """One flag for the scene when anything went wrong, whichever option was chosen.

    Reasons: what the chosen option missed (only real "no" answers), then every option that
    could not be painted or that the checker could not answer.
    """
    problems = _problems_of(work)
    if chosen.passed:
        if not problems:
            return ()
        what = "the picture passed, but another option had a problem"
        reasons = problems
    else:
        what = "no option passed; the closest one was used"
        misses = [
            f"missed: {answer.question}" for answer in chosen.answers if answer.answer is False
        ]
        reasons = (*misses, *problems)
    flag = WeakResultFlag(
        scene_number=work.scene.number, station=Station.PICTURES, what=what, reasons=reasons
    )
    return (flag,)


def _problems_of(work: _SceneWork) -> tuple[str, ...]:
    """Options that could not be painted, and options the checker could not answer (README 78)."""
    problems: list[str] = []
    for number, option in enumerate(work.options, start=1):
        if not option.painted:
            problems.append(f"option {number} could not be painted")
            continue
        for kind in QuestionKind:
            if any(a.kind is kind and a.answer is None for a in option.answers):
                problems.append(
                    f"option {number}: the checker could not answer the {kind} questions; "
                    "its reply may be cut short: see the reply-length options under "
                    "[adapters.vision_model] in the profile"
                )
    return tuple(problems)


def _not_yes_count(option: PictureOption) -> int:
    """Answers that were not a yes: an unanswered question counts as missed here (README 81)."""
    return sum(1 for answer in option.answers if answer.answer is not True)
