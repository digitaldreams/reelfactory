"""The Voice station of a page whose voice is one supplied take (README 123).

It does the job of the Voice station, one audio file and the word timings of each scene's line,
but nothing is spoken: the lines are cut out of one sound file the human made on a voice website.
The take holds every line, so all lines are cut again when the take changes. A line edited after
the take was made cannot be in it, so that stops the run instead of keeping the old words.
A line whose sound file is gone or was swapped counts as not done, so all lines are cut again:
cutting is repeatable, the same take gives the same files (README 138).
"""

from pathlib import Path

from reelfactory.application.made_from import (
    adapter_text,
    file_key,
    short_digest,
    sound_is_still_good,
)
from reelfactory.application.take_cuts import NEW_TAKE, LineCut, choose_cuts
from reelfactory.domain.brief import Scene
from reelfactory.domain.errors import NothingUsableError
from reelfactory.domain.job import Job, Station, StationRecord, WeakResultFlag
from reelfactory.domain.profile import Profile, ToolPort, VoiceTakeSettings
from reelfactory.domain.project_layout import VOICE_FOLDER
from reelfactory.domain.spoken import SpokenLine
from reelfactory.ports.aligner import Aligner
from reelfactory.ports.project_files import ProjectFiles
from reelfactory.ports.take_cutter import TakeCutter
from reelfactory.ports.text_normalizer import TextNormalizer
from reelfactory.ports.tool import Tool

TAKE_KEY = "file.voice_take"
LINES_KEY = "voice_take.lines"


def is_cut_from_take(voice: StationRecord) -> bool:
    """True when a scene's voice was cut from the page's take, False for the draft voice.

    One rule for `reel export` (which refuses a draft) and the reel's detail page (which names it).
    """
    return TAKE_KEY in voice.made_from


class VoiceTakeStation:
    """Cuts the take into each scene's line and times its words."""

    def __init__(
        self,
        text_normalizer: TextNormalizer,
        take_cutter: TakeCutter,
        aligner: Aligner,
        profile: Profile,
        settings: VoiceTakeSettings,
        video_folder: Path,
        files: ProjectFiles,
    ) -> None:
        self._text_normalizer = text_normalizer
        self._take_cutter = take_cutter
        self._aligner = aligner
        self._profile = profile
        self._settings = settings
        self._video_folder = video_folder
        self._files = files

    @property
    def name(self) -> Station:
        return Station.VOICE

    @property
    def tools_used(self) -> tuple[Tool, ...]:
        return (self._text_normalizer, self._take_cutter, self._aligner)

    def run(self, job: Job) -> Job:
        scenes = job.brief.scenes
        made_from = self._made_from(scenes)
        if all(
            sound_is_still_good(
                job, scene.number, made_from[scene.number], self._video_folder, self._files
            )
            for scene in scenes
        ):
            return job
        _refuse_lines_newer_than_the_take(job, made_from)
        spoken_lines = [self._text_normalizer.to_spoken(scene.line) for scene in scenes]
        sound = self._take_cutter.listen(
            self._settings.quiet_level, self._settings.shortest_stop_seconds
        )
        cuts = choose_cuts([line.text for line in spoken_lines], sound, self._settings)
        for scene, spoken_line, cut in zip(scenes, spoken_lines, cuts, strict=True):
            job = job.with_record(
                self._cut_line(scene.number, spoken_line, cut, made_from[scene.number])
            )
        return job

    def _made_from(self, scenes: tuple[Scene, ...]) -> dict[int, dict[str, str]]:
        """What each scene's line is made from. The take and the whole text count for every line."""
        shared = {
            TAKE_KEY: self._files.fingerprint(self._video_folder / self._settings.file),
            LINES_KEY: short_digest("\n".join(scene.line for scene in scenes)),
            # `when_missing` does not change how a take is cut, so it must not cut one again.
            "voice_take": self._settings.model_dump_json(exclude={"when_missing"}),
            "language": self._profile.settings.language,
            "adapter.text_normalizer": adapter_text(self._profile, ToolPort.TEXT_NORMALIZER),
            "adapter.aligner": adapter_text(self._profile, ToolPort.ALIGNER),
        }
        return {scene.number: {"scene.line": scene.line, **shared} for scene in scenes}

    def _cut_line(
        self, scene_number: int, spoken_line: SpokenLine, cut: LineCut, made_from: dict[str, str]
    ) -> StationRecord:
        result = f"{VOICE_FOLDER}/scene-{scene_number}.wav"
        audio_path = self._video_folder / result
        self._take_cutter.cut(cut.start, cut.end, audio_path)
        word_timings = self._aligner.align(audio_path, spoken_line.text)
        # The fingerprint is taken only now, when the sound file is complete.
        made_from = {**made_from, file_key(result): self._files.fingerprint(audio_path)}
        return StationRecord(
            scene_number=scene_number,
            station=Station.VOICE,
            result=result,
            made_from=made_from,
            word_timings=word_timings,
            spoken_line=spoken_line,
            flags=_flags_for(scene_number, cut),
        )


def _refuse_lines_newer_than_the_take(job: Job, made_from: dict[int, dict[str, str]]) -> None:
    """Stop when this same take was already cut for other lines: the new words are not in it."""
    changed: list[int] = []
    text_changed = False
    for number, now in made_from.items():
        record = job.record_for(number, Station.VOICE)
        if record is None or record.made_from.get(TAKE_KEY) != now[TAKE_KEY]:
            continue
        text_changed = text_changed or record.made_from.get(LINES_KEY) != now[LINES_KEY]
        if record.made_from.get("scene.line") != now["scene.line"]:
            changed.append(number)
    if text_changed:
        where = f" (scene {', '.join(map(str, changed))})" if changed else ""
        raise NothingUsableError(
            f"the brief's lines changed after the voice take was made{where}: {NEW_TAKE}"
        )


def _flags_for(scene_number: int, cut: LineCut) -> tuple[WeakResultFlag, ...]:
    """A long pause left inside a line is usually only drama, but it is worth one listen."""
    return tuple(
        WeakResultFlag(
            scene_number=scene_number,
            station=Station.VOICE,
            what="a long pause inside the line",
            reasons=(f"{pause.seconds:.1f} s of quiet, {pause.start - cut.start:.1f} s in",),
        )
        for pause in cut.pauses_inside
    )
