"""The Voice station: each scene's line is turned into spoken words, spoken, and timed.

The normalizer writes numbers as words first, so the synthesizer never receives a digit.
The spoken line (in pieces) and the word timings are kept in the scene's record,
so later stations need no audio analysis. The record also holds the fingerprint of the sound
file: a deleted or swapped file is made again, one line at a time (B31, B90).
Skipping and flagging an option starts when a scene has more than one option.
"""

from pathlib import Path

from reelfactory.application.made_from import adapter_text, file_key, sound_is_still_good
from reelfactory.domain.brief import Scene
from reelfactory.domain.errors import NothingUsableError
from reelfactory.domain.job import Job, Station, StationRecord
from reelfactory.domain.media import WordTiming
from reelfactory.domain.profile import Profile, ToolPort
from reelfactory.domain.project_layout import VOICE_FOLDER
from reelfactory.domain.spoken import SpokenLine
from reelfactory.ports.aligner import Aligner
from reelfactory.ports.project_files import ProjectFiles
from reelfactory.ports.speech_synthesizer import SpeechSynthesizer
from reelfactory.ports.text_normalizer import TextNormalizer
from reelfactory.ports.tool import Tool


class VoiceStation:
    """Makes the voice audio and word timings of each scene's line."""

    def __init__(
        self,
        text_normalizer: TextNormalizer,
        speech_synthesizer: SpeechSynthesizer,
        aligner: Aligner,
        profile: Profile,
        video_folder: Path,
        files: ProjectFiles,
    ) -> None:
        self._text_normalizer = text_normalizer
        self._speech_synthesizer = speech_synthesizer
        self._aligner = aligner
        self._profile = profile
        self._video_folder = video_folder
        self._files = files

    @property
    def name(self) -> Station:
        return Station.VOICE

    @property
    def tools_used(self) -> tuple[Tool, ...]:
        return (self._text_normalizer, self._speech_synthesizer, self._aligner)

    def run(self, job: Job) -> Job:
        for scene in job.brief.scenes:
            job = self._voice_for(job, scene)
        return job

    def _voice_for(self, job: Job, scene: Scene) -> Job:
        made_from = {
            "scene.line": scene.line,
            "scene.mood": scene.mood or "",
            "language": self._profile.settings.language,
            "adapter.text_normalizer": adapter_text(self._profile, ToolPort.TEXT_NORMALIZER),
            "adapter.speech_synthesizer": adapter_text(self._profile, ToolPort.SPEECH_SYNTHESIZER),
            "adapter.aligner": adapter_text(self._profile, ToolPort.ALIGNER),
        }
        if sound_is_still_good(job, scene.number, made_from, self._video_folder, self._files):
            return job
        result = f"{VOICE_FOLDER}/scene-{scene.number}.wav"
        audio_path = self._video_folder / result
        spoken_line = self._text_normalizer.to_spoken(scene.line)
        spoken_text = spoken_line.text
        if not self._speech_synthesizer.speak(spoken_text, scene.mood, audio_path):
            raise NothingUsableError(f"scene {scene.number}: the voice made no audio")
        word_timings = self._aligner.align(audio_path, spoken_text)
        # The fingerprint is taken only now, when the sound file is complete.
        made_from[file_key(result)] = self._files.fingerprint(audio_path)
        return self._record(job, scene, result, made_from, spoken_line, word_timings)

    def _record(
        self,
        job: Job,
        scene: Scene,
        result: str,
        made_from: dict[str, str],
        spoken_line: SpokenLine,
        word_timings: tuple[WordTiming, ...],
    ) -> Job:
        record = StationRecord(
            scene_number=scene.number,
            station=Station.VOICE,
            result=result,
            made_from=made_from,
            word_timings=word_timings,
            spoken_line=spoken_line,
        )
        return job.with_record(record)
