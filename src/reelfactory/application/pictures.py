"""The Pictures station: one picture for every scene.

A supplied image is used as it is: no generation and no check (B23). A description is painted
in rounds across all scenes (README 80, B24): round k paints option k for every scene that has
no passing option yet, then checks all of them, so the image model and the vision model are
never loaded together. The first option that passes is taken and no more are painted (B11),
except the hook (scene 1), which gets every option and has its passing options ranked (B12),
unless the profile turns that off with `rank_hook` (README 115).
A scene with no pass takes a near pass if it missed exactly one must-show question (B13); else
its backup description gets the same rounds; after that it takes the closest option of all.
A near pass is flagged with what it missed (B14). A paint that makes nothing skips that one
option (B19, B94). Every option and its answers go in the job (B22). Nothing waits for a human.

A painted picture is kept as soon as it is painted (README 114, which changes 35 for pictures):
a small note beside the file says what it was painted from and the file's fingerprint. A later
run keeps a picture whose note and file still match, so a stop never loses paintings and a paid
picture is never paid for twice. The job's records are still saved only when the station is done.

A scene's record also holds the fingerprint of its chosen picture (`file.<name>`). A finished scene
is skipped only while that file is still there and unchanged, so deleting a picture paints it again,
and Motion and Render, which depend on the record, follow. Other options' files do not matter.
"""

from dataclasses import dataclass, field
from pathlib import Path

from pydantic import BaseModel, ConfigDict, ValidationError

from reelfactory.application.asking import ask_about_picture
from reelfactory.application.bare_edges import HEIGHT, WIDTH, has_bare_edge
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
from reelfactory.domain.picture_questions import PictureQuestion, QuestionKind
from reelfactory.domain.profile import Profile, ToolPort
from reelfactory.domain.project_layout import PICTURES_FOLDER, asset_not_found_message
from reelfactory.ports.image_generator import ImageGenerator
from reelfactory.ports.picture_inspector import PictureInspector
from reelfactory.ports.project_files import ProjectFiles
from reelfactory.ports.tool import Tool
from reelfactory.ports.vision_model import VisionModel

HOOK_SCENE = 1  # the first scene gets every option and a ranking (B12)
EDGE_QUESTION = "Is the painting free of bare paper at its edges?"  # answered by code (README 116)
NOTE_ENDING = ".json"  # `scene-1-1.png` is noted in `scene-1-1.png.json`


class _PaintedFrom(BaseModel):
    """What one painting was made from: change any of it and the picture is painted again."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    description: str
    picture_style: str  # a digest, so the note does not hold the whole prompt
    image_generator: str  # the adapter and its options


class _PictureNote(BaseModel):
    """The note beside a painted picture (README 114): what it was painted from, and its file."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    painted_from: _PaintedFrom
    fingerprint: str


@dataclass
class _SceneWork:
    """A scene being painted: its questions and its options so far, in the order tried."""

    scene: Scene
    description: str
    questions: PictureQuestions
    made_from: dict[str, str]
    is_ranked: bool  # the hook, when the profile ranks it (B12, README 115)
    options: list[PictureOption] = field(default_factory=list)
    near_pass: PictureOption | None = None
    ranked_first: PictureOption | None = None

    @property
    def has_pass(self) -> bool:
        return any(option.passed for option in self.options)

    @property
    def wants_another_option(self) -> bool:
        """A ranked hook gets every option; any other scene stops at its first pass (B11, B12)."""
        return self.is_ranked or not self.has_pass

    def description_for(self, which: PictureDescription) -> str:
        if which is PictureDescription.BACKUP:
            assert self.scene.backup, "only a scene with a backup is painted from it"
            return self.scene.backup
        return self.description


class PicturesStation:
    """Makes or finds the picture of each scene and records its name in the job."""

    def __init__(
        self,
        image_generator: ImageGenerator,
        vision_model: VisionModel,
        picture_inspector: PictureInspector,
        profile: Profile,
        video_folder: Path,
        files: ProjectFiles,
    ) -> None:
        self._image_generator = image_generator
        self._vision_model = vision_model
        self._picture_inspector = picture_inspector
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
            if not self._is_scene_up_to_date(job, work):
                to_paint.append(work)
        self._paint_and_check_in_rounds(to_paint, PictureDescription.MAIN)
        _settle_near_passes(to_paint)
        needing_backup = [
            work
            for work in to_paint
            if not work.has_pass and work.near_pass is None and work.scene.backup
        ]
        self._paint_and_check_in_rounds(needing_backup, PictureDescription.BACKUP)
        self._rank_the_hook(to_paint)
        for work in to_paint:
            if not _painted_options(work):
                raise NothingUsableError(
                    f"scene {work.scene.number}: the image generator made nothing "
                    f"in any of the {len(work.options)} options tried"
                )
        # Records are saved only now (35); the paintings are kept earlier, by their notes (114).
        for work in to_paint:
            job = job.with_record(self._picture_record(work))
        return job

    def _is_scene_up_to_date(self, job: Job, work: _SceneWork) -> bool:
        """True when the scene's record matches and its chosen picture file is still the same.

        The record names the chosen file and holds its fingerprint (README 114), so a deleted
        or replaced picture is seen here; other options' files do not matter.
        """
        record = job.record_for(work.scene.number, Station.PICTURES)
        if record is None:
            return False
        chosen = self._video_folder / record.result
        if not self._files.file_exists(chosen):
            return False
        expected = {**work.made_from, f"file.{record.result}": self._files.fingerprint(chosen)}
        return record.made_from == expected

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
            "questions.checks": short_digest(
                "\n".join(question.line for question in questions.checks)
            ),
            "questions.facts": short_digest(
                "\n".join(question.line for question in questions.facts)
            ),
            "adapter.image_generator": adapter_text(self._profile, ToolPort.IMAGE_GENERATOR),
            "adapter.vision_model": adapter_text(self._profile, ToolPort.VISION_MODEL),
            "pictures.options": str(self._profile.settings.pictures.options),
            "scene.backup": scene.backup or "",
        }
        paper_colour = self._profile.settings.pictures.paper_colour
        if paper_colour is not None:
            made_from["pictures.paper_colour"] = paper_colour
        is_ranked = scene.number == HOOK_SCENE and self._profile.settings.pictures.rank_hook
        if is_ranked:
            made_from["prompt.picture-rank"] = short_digest(self._profile.picture_rank)
        return _SceneWork(scene, description, questions, made_from, is_ranked)

    def _paint_and_check_in_rounds(
        self, all_work: list[_SceneWork], which: PictureDescription
    ) -> None:
        """README 80. Round k: paint option k for every scene still wanting one, then check them.

        All painting comes before all checking, so the image model and the vision model are
        never loaded together (B24).
        """
        for option_number in range(1, self._profile.settings.pictures.options + 1):
            waiting = [work for work in all_work if work.wants_another_option]
            for work in waiting:
                work.options.append(self._paint(work, which, option_number))
            for work in waiting:
                newest = work.options[-1]
                if newest.painted:
                    work.options[-1] = self._check(work, newest, which)

    def _rank_the_hook(self, all_work: list[_SceneWork]) -> None:
        """B12: after all checking, the hook's passing options are ranked and the best is kept."""
        for work in all_work:
            if work.is_ranked:
                work.ranked_first = self._best_of_the_hook_passes(work)

    def _best_of_the_hook_passes(self, work: _SceneWork) -> PictureOption | None:
        """The vision model ranks the hook's passing options; one pass needs no ranking."""
        passing = [option for option in work.options if option.passed]
        if not passing:
            return None
        if len(passing) == 1:
            return passing[0]
        paths = [self._video_folder / option.file for option in passing]
        ranking = self._vision_model.rank(paths, self._profile.picture_rank)
        return passing[ranking[0]]

    def _paint(
        self, work: _SceneWork, which: PictureDescription, option_number: int
    ) -> PictureOption:
        """Paint one option, unless its kept picture still matches (README 114).

        When nothing is made the option says so, gets no note and is never checked.
        """
        file = _file_for(work.scene.number, which, option_number)
        path = self._video_folder / file
        description = work.description_for(which)
        painted_from = _PaintedFrom(
            description=description,
            picture_style=short_digest(self._profile.picture_style),
            image_generator=adapter_text(self._profile, ToolPort.IMAGE_GENERATOR),
        )
        if self._is_kept(path, painted_from):
            return PictureOption(file=file, from_description=which, painted=True)
        painted = self._image_generator.generate(description, self._profile.picture_style, path)
        if painted:
            # The note comes only after the file is complete: a stop before this line leaves
            # no note, or an old note whose fingerprint no longer matches the file.
            self._write_note(path, painted_from)
        return PictureOption(file=file, from_description=which, painted=painted)

    def _is_kept(self, path: Path, painted_from: _PaintedFrom) -> bool:
        """True when the picture's note is readable, says the same, and the file is unchanged.

        A missing, unreadable or differently shaped note, or a missing file, means paint.
        """
        text = self._files.read_text(self._video_folder, _note_path(path))
        if text is None or not self._files.file_exists(path):
            return False
        try:
            note = _PictureNote.model_validate_json(text)
        except ValidationError:
            return False
        return note.painted_from == painted_from and note.fingerprint == self._files.fingerprint(
            path
        )

    def _write_note(self, path: Path, painted_from: _PaintedFrom) -> None:
        note = _PictureNote(painted_from=painted_from, fingerprint=self._files.fingerprint(path))
        self._files.write_text(self._video_folder, _note_path(path), note.model_dump_json())

    def _check(
        self, work: _SceneWork, option: PictureOption, which: PictureDescription
    ) -> PictureOption:
        """Ask the checks, then the facts, apart; it passes when every answer is the good one."""
        description = work.description_for(which)
        answers = (
            *self._ask(option, work.questions.checks, description, QuestionKind.CHECK),
            *self._check_edges(option),
            *self._ask(option, work.questions.facts, description, QuestionKind.FACT),
        )
        passed = all(answer.answer is True for answer in answers)
        return option.model_copy(update={"answers": answers, "passed": passed})

    def _ask(
        self,
        option: PictureOption,
        questions: tuple[PictureQuestion, ...],
        description: str,
        kind: QuestionKind,
    ) -> tuple[PictureAnswer, ...]:
        """An answer of True is a good one; no reply is recorded as None (78)."""
        results = ask_about_picture(
            self._vision_model,
            self._video_folder / option.file,
            questions,
            self._profile.picture_check,
            description,
            kind,
        )
        return tuple(
            PictureAnswer(question=question.shown, kind=kind, answer=result)
            for question, result in zip(questions, results, strict=True)
        )

    def _check_edges(self, option: PictureOption) -> tuple[PictureAnswer, ...]:
        """README 116: plain code looks for bare paper; nothing when the page names no paper."""
        paper_colour = self._profile.settings.pictures.paper_colour
        if paper_colour is None:
            return ()
        picture = self._picture_inspector.small_colours(
            self._video_folder / option.file, WIDTH, HEIGHT
        )
        painted_to_the_edge = not has_bare_edge(picture, paper_colour)
        return (
            PictureAnswer(
                question=EDGE_QUESTION, kind=QuestionKind.CHECK, answer=painted_to_the_edge
            ),
        )

    def _picture_record(self, work: _SceneWork) -> StationRecord:
        """The scene's record: the best pass, a near pass, or else the closest of all."""
        chosen = _chosen_option(work)
        fingerprint = self._files.fingerprint(self._video_folder / chosen.file)
        return StationRecord(
            scene_number=work.scene.number,
            station=Station.PICTURES,
            result=chosen.file,
            made_from={**work.made_from, f"file.{chosen.file}": fingerprint},
            flags=_flags_of(work, chosen),
            picture_options=tuple(work.options),
        )


def _note_path(picture: Path) -> Path:
    return picture.with_name(picture.name + NOTE_ENDING)


def _file_for(scene_number: int, which: PictureDescription, option_number: int) -> str:
    backup_part = "backup-" if which is PictureDescription.BACKUP else ""
    return f"{PICTURES_FOLDER}/scene-{scene_number}-{backup_part}{option_number}.png"


def _settle_near_passes(all_work: list[_SceneWork]) -> None:
    """README 81, between the main rounds and the backup rounds.

    A scene with no pass takes the first main option that is a near pass, if there is one.
    """
    for work in all_work:
        if not work.has_pass:
            work.near_pass = next(
                (
                    option
                    for option in _painted_options(work)
                    if _is_near_pass(option, len(work.scene.must_show))
                ),
                None,
            )


def _is_near_pass(option: PictureOption, must_show_count: int) -> bool:
    """B13: exactly one `Must show` answered no, and every other answer yes.

    The answers come in a fixed order: the brief's `Must show` questions, then the profile's
    checks, then the facts. An unanswered question (78) is not a no, so it is never a near pass.
    """
    must_show = [answer.answer for answer in option.answers[:must_show_count]]
    the_rest = [answer.answer for answer in option.answers[must_show_count:]]
    return (
        sum(answer is False for answer in must_show) == 1
        and None not in must_show
        and all(answer is True for answer in the_rest)
    )


def _chosen_option(work: _SceneWork) -> PictureOption:
    if work.ranked_first is not None:
        return work.ranked_first
    first_pass = next((option for option in work.options if option.passed), None)
    if first_pass is not None:
        return first_pass
    if work.near_pass is not None:
        return work.near_pass
    # The fewest misses win. On a tie the fewest broken page rules win (README 118): a face on a
    # page without faces is worse than a missing detail. min keeps the first of equals, so after
    # that the earlier option wins, main before backup.
    must_show_count = len(work.scene.must_show)
    return min(
        _painted_options(work),
        key=lambda option: (
            _not_yes_count(option.answers),
            _not_yes_count(option.answers[must_show_count:]),
        ),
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
        if work.near_pass is not None:
            what = "near pass: the closest option missed one must-show question"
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
    seen_in_main = 0
    seen_in_backup = 0
    for option in work.options:
        if option.from_description is PictureDescription.BACKUP:
            seen_in_backup += 1
            label = f"backup option {seen_in_backup}"
        else:
            seen_in_main += 1
            label = f"option {seen_in_main}"
        if not option.painted:
            problems.append(f"{label} could not be painted")
            continue
        for kind in QuestionKind:
            if any(answer.kind is kind and answer.answer is None for answer in option.answers):
                problems.append(
                    f"{label}: the checker could not answer the {kind} questions; "
                    "its reply may be cut short: see the reply-length options under "
                    "[adapters.vision_model] in the profile"
                )
    return tuple(problems)


def _not_yes_count(answers: tuple[PictureAnswer, ...]) -> int:
    """Answers that were not a yes: an unanswered question counts as missed here (README 81)."""
    return sum(1 for answer in answers if answer.answer is not True)
