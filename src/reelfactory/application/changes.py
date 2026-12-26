"""The Changes station: the next held pictures of a scene that changes in steps (README 134).

It runs after Pictures, only for scenes with a `Change` line. Every change is painted into the
scene's first picture, never into another change, so faults do not add up and the place stays the
same. As in Pictures, a round paints one option of every change that has no passing one yet and
then checks them all, so the painter and the vision model are never loaded together (B24).

An option passes when plain code sees a change that is neither too small to notice nor another
picture, and the vision model gives the good answer to the page's questions about it
(`prompts/picture-change.md`). With no pass the closest option is used and flagged. When the tool
made nothing at all, the scene goes on showing the picture before it, flagged, and the change is
tried again on the next run. Nothing waits for a human.
"""

from dataclasses import dataclass, field
from pathlib import Path

from reelfactory.application.asking import ask_about_picture
from reelfactory.application.counts import pictures_text
from reelfactory.application.kept_pictures import KeptPictures
from reelfactory.application.made_from import (
    adapter_text,
    digest_of_made_from,
    painter_key_to_ignore,
    same_apart_from,
    short_digest,
)
from reelfactory.application.seen_change import (
    HEIGHT,
    WIDTH,
    can_be_seen,
    changed_share,
    is_the_same_scene,
)
from reelfactory.domain.brief import Scene
from reelfactory.domain.errors import UnknownError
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
from reelfactory.domain.project_layout import PICTURES_FOLDER
from reelfactory.ports.picture_changer import PictureChanger
from reelfactory.ports.picture_inspector import PictureInspector
from reelfactory.ports.progress import Progress
from reelfactory.ports.project_files import ProjectFiles
from reelfactory.ports.tool import Tool
from reelfactory.ports.vision_model import VisionModel

# Answered by code, not by the vision model.
SEEN_QUESTION = "Can the change be seen?"
SAME_SCENE_QUESTION = "Is it still the same picture around the change?"


@dataclass
class _ChangeWork:
    """One change being painted, and its options so far."""

    number: int  # 1 is the scene's first change
    text: str
    first_picture: Path
    options: list[PictureOption] = field(default_factory=list)

    @property
    def painted(self) -> list[PictureOption]:
        return [option for option in self.options if option.painted]

    @property
    def has_pass(self) -> bool:
        return any(option.passed for option in self.options)

    @property
    def closest(self) -> PictureOption | None:
        """The first pass, else the one with the fewest bad answers, the earlier of equals."""
        return min(self.painted, key=_bad_answers, default=None)


@dataclass
class _SceneWork:
    scene: Scene
    first_name: str  # the scene's first picture, by the name the Pictures record gives
    made_from: dict[str, str]
    changes: list[_ChangeWork]


class ChangesStation:
    """Makes the changed pictures of each scene and records their names, in the scene's order."""

    def __init__(
        self,
        picture_changer: PictureChanger,
        vision_model: VisionModel,
        picture_inspector: PictureInspector,
        profile: Profile,
        video_folder: Path,
        files: ProjectFiles,
        progress: Progress,
    ) -> None:
        self._picture_changer = picture_changer
        self._vision_model = vision_model
        self._picture_inspector = picture_inspector
        self._profile = profile
        self._video_folder = video_folder
        self._files = files
        self._progress = progress
        self._kept = KeptPictures(video_folder, files)

    @property
    def name(self) -> Station:
        return Station.CHANGES

    @property
    def tools_used(self) -> tuple[Tool, ...]:
        return (self._picture_changer, self._vision_model)

    def run(self, job: Job) -> Job:
        to_paint: list[_SceneWork] = []
        for scene in job.brief.scenes:
            if not scene.changes:
                job = job.without_record(scene.number, Station.CHANGES)
                continue
            work = self._work_for(job, scene)
            if not self._is_up_to_date(job, work):
                to_paint.append(work)
        self._paint_and_check_in_rounds(to_paint)
        for work in to_paint:
            job = job.with_record(self._record(work))
        return job

    def _work_for(self, job: Job, scene: Scene) -> _SceneWork:
        picture = job.record_for(scene.number, Station.PICTURES)
        if picture is None:
            raise UnknownError(f"scene {scene.number}: changes ran before the picture was made")
        first = self._files.find_asset(picture.result, self._video_folder, self._profile.name)
        if first is None:
            raise UnknownError(f"scene {scene.number}: '{picture.result}' is gone")
        made_from = {
            "scene.changes": "\n".join(change.text for change in scene.changes),
            "depends.pictures": digest_of_made_from(picture.made_from),
            "prompt.picture-change": short_digest(self._profile.picture_change.model_dump_json()),
            "prompt.picture-check": short_digest(self._profile.picture_check),
            "adapter.picture_changer": adapter_text(self._profile, ToolPort.PICTURE_CHANGER),
            "adapter.vision_model": adapter_text(self._profile, ToolPort.VISION_MODEL),
            "pictures.options": str(self._profile.settings.pictures.options),
        }
        changes = [
            _ChangeWork(number, change.text, first)
            for number, change in enumerate(scene.changes, start=1)
        ]
        return _SceneWork(scene, picture.result, made_from, changes)

    def _is_up_to_date(self, job: Job, work: _SceneWork) -> bool:
        """True when nothing it was made from changed and every changed picture is still there.

        A change that was never made has no picture of its own, so it is tried again.
        """
        record = job.record_for(work.scene.number, Station.CHANGES)
        if record is None or len(set(record.changed_pictures)) != len(work.changes):
            return False
        if work.first_name in record.changed_pictures:
            return False
        expected = {**work.made_from, **self._fingerprints_of(record.changed_pictures)}
        return same_apart_from(
            record.made_from,
            expected,
            painter_key_to_ignore(self._profile, "adapter.picture_changer"),
        )

    def _fingerprints_of(self, names: tuple[str, ...]) -> dict[str, str]:
        paths = {name: self._video_folder / name for name in names}
        return {
            f"file.{name}": self._files.fingerprint(path)
            for name, path in paths.items()
            if self._files.file_exists(path)
        }

    def _paint_and_check_in_rounds(self, all_work: list[_SceneWork]) -> None:
        """Round k: paint option k of each waiting change; when there is something to check,
        release the changer, then check."""
        for option_number in range(1, self._profile.settings.pictures.options + 1):
            waiting = [
                (work.scene.number, change)
                for work in all_work
                for change in work.changes
                if not change.has_pass
            ]
            for position, (scene_number, change) in enumerate(waiting, start=1):
                place = f"picture {position} of {len(waiting)}"
                change.options.append(self._paint(scene_number, change, option_number, place))
            to_check = [change for _, change in waiting if change.options[-1].painted]
            if to_check:
                self._picture_changer.release()  # before the checker loads (B24, README 145)
                self._progress.say(f"checking {pictures_text(len(to_check))}")
            for change in to_check:
                change.options[-1] = self._check(change, change.options[-1])

    def _paint(
        self, scene_number: int, change: _ChangeWork, option_number: int, place: str
    ) -> PictureOption:
        """Paint one option, unless its kept picture still matches; say what happened (B110)."""
        label = f"scene {scene_number}, change {change.number}, option {option_number}"
        file = f"{PICTURES_FOLDER}/scene-{scene_number}-change-{change.number}-{option_number}.png"
        path = self._video_folder / file
        request = self._profile.picture_change.request_for(change.text)
        painted_from = {
            "request": request,
            "first_picture": self._files.fingerprint(change.first_picture),
            "picture_changer": adapter_text(self._profile, ToolPort.PICTURE_CHANGER),
        }
        painted = self._kept.has(
            path, painted_from, painter_key_to_ignore(self._profile, "picture_changer")
        )
        if painted:
            self._progress.say(f"{label}: kept from an earlier run ({place})")
        else:
            painted = self._picture_changer.change(change.first_picture, request, path)
            if painted:
                self._kept.keep(path, painted_from)
            self._progress.say(f"{label}: {'painted' if painted else 'not made'} ({place})")
        return PictureOption(file=file, from_description=PictureDescription.CHANGE, painted=painted)

    def _check(self, change: _ChangeWork, option: PictureOption) -> PictureOption:
        """Plain code first; the vision model is not asked about a change nobody can see."""
        path = self._video_folder / option.file
        share = changed_share(
            self._picture_inspector.small_colours(change.first_picture, WIDTH, HEIGHT),
            self._picture_inspector.small_colours(path, WIDTH, HEIGHT),
        )
        answers = [
            _answer(SEEN_QUESTION, can_be_seen(share)),
            _answer(SAME_SCENE_QUESTION, is_the_same_scene(share)),
        ]
        questions = self._profile.picture_change.questions_for(change.text)
        if can_be_seen(share):
            results = ask_about_picture(
                self._vision_model,
                path,
                questions,
                self._profile.picture_check,
                change.text,
                QuestionKind.CHECK,
            )
        else:
            results = (False,) * len(questions)
        answers += [
            _answer(question.shown, result)
            for question, result in zip(questions, results, strict=True)
        ]
        passed = all(answer.answer is True for answer in answers)
        return option.model_copy(update={"answers": tuple(answers), "passed": passed})

    def _record(self, work: _SceneWork) -> StationRecord:
        names: list[str] = []
        for change in work.changes:
            before = names[-1] if names else work.first_name
            names.append(before if change.closest is None else change.closest.file)
        pictures = tuple(names)
        return StationRecord(
            scene_number=work.scene.number,
            station=Station.CHANGES,
            result=pictures[-1],
            made_from={**work.made_from, **self._fingerprints_of(pictures)},
            flags=_flags_of(work),
            picture_options=tuple(option for change in work.changes for option in change.options),
            changed_pictures=pictures,
        )


def _answer(question: str, answer: bool | None) -> PictureAnswer:
    return PictureAnswer(question=question, kind=QuestionKind.CHECK, answer=answer)


def _bad_answers(option: PictureOption) -> int:
    return sum(answer.answer is not True for answer in option.answers)


def _flags_of(work: _SceneWork) -> tuple[WeakResultFlag, ...]:
    """One flag for each change that has no passing picture."""
    flags: list[WeakResultFlag] = []
    for change in work.changes:
        closest = change.closest
        if closest is None:
            what = "could not be painted; the picture before it stays"
            reasons: tuple[str, ...] = ()
        elif not closest.passed:
            what = "no option passed; the closest one was used"
            reasons = tuple(
                f"missed: {answer.question}"
                if answer.answer is False
                else f"could not answer: {answer.question}"
                for answer in closest.answers
                if answer.answer is not True
            )
        else:
            continue
        flags.append(
            WeakResultFlag(
                scene_number=work.scene.number,
                station=Station.CHANGES,
                what=f"the change '{change.text}': {what}",
                reasons=reasons,
            )
        )
    return tuple(flags)
