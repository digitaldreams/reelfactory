"""Build the timeline the renderer draws from (README decision 50).

The renderer decides nothing, so every time, level and move is worked out here from the brief,
the profile and the voice's word timings. Only the scenes in the current brief are used (B91).

Where things come from:

- a scene lasts until its last spoken word ends, plus the profile's short tail
- a label or sound with a word cue starts when that spoken word starts (decision 41); with a
  seconds cue, at those seconds; with no cue, at the scene start
- a scene's camera move is the move its `Camera` names, or the profile's default; a moving
  scene (one with a clip, README 87) keeps a still move: the one it names, else the profile's
  first still move. A scene with a traveller keeps a still move too, so the picture's stops stay
  where the brief puts them (README 131), and so does a scene that changes, so only the change
  is seen (README 134)
- each changed picture shows from when the cue of its `Change` is said
- a traveller is at each stop when the stop's cue is said, and the stop's name shows from then on
- a scene comes in with a dissolve when the brief says so, otherwise with a cut; the first scene
  always comes in with a cut, because nothing comes before it
- the text style is the profile's `[text]` table, with the font's full path from the asset lookup
- a sound effect `birds` is the file `sounds/birds.wav`, found like any asset: the video's
  folder, then the page theme, then `shared/`

Validate (`reel check`) already refused a camera, sound, font or end card that cannot be used,
so this builder does not repeat those messages: a file that is gone now is an unknown error.
"""

from pathlib import Path

from reelfactory.domain.brief import EffectKind, Scene, TimedItem, Transition
from reelfactory.domain.effects import Arrival, Effects, LightWakes, Rain, Steam
from reelfactory.domain.errors import UnknownError
from reelfactory.domain.job import Job, Station, StationRecord, made_a_clip
from reelfactory.domain.profile import CameraSettings, Profile
from reelfactory.domain.project_layout import clip_frame_file_name, sound_file_name
from reelfactory.domain.route import Place
from reelfactory.domain.spoken import cue_position
from reelfactory.domain.timeline import (
    CameraMove,
    EndCard,
    HeldPicture,
    Journey,
    JourneyStop,
    Label,
    Sound,
    TextStyle,
    Timeline,
    TimelineEntry,
    Title,
)
from reelfactory.ports.project_files import ProjectFiles


def move_name(scene: Scene, camera: CameraSettings, has_clip: bool = False) -> str:
    """The name of the scene's camera move: the one its brief names, else the profile's default.

    A scene with a clip, a traveller or a change keeps a still move (87, 90, 131, 134): the one it
    names (Validate checked that it holds still), else the profile's first still move.
    """
    if not has_clip and scene.traveller is None and not scene.changes:
        return scene.camera or camera.default
    still = scene.camera or camera.still_move_name()
    if still is None:
        raise UnknownError(f"scene {scene.number}: the profile has no still camera move")
    return still


def clip_of(job: Job, scene: Scene) -> StationRecord | None:
    """The scene's Motion record when it holds a clip; None when the scene stays a picture.

    A scene without a Motion line has no clip, even if an old record is still there.
    """
    if scene.motion is None:
        return None
    motion = job.record_for(scene.number, Station.MOTION)
    if motion is None or not made_a_clip(motion):
        return None
    return motion


def scene_records(job: Job, scene: Scene) -> tuple[StationRecord, StationRecord]:
    """The scene's picture and voice records. Missing ones are a bug in the run order."""
    picture = job.record_for(scene.number, Station.PICTURES)
    voice = job.record_for(scene.number, Station.VOICE)
    if picture is None or voice is None or not voice.word_timings:
        raise UnknownError(f"scene {scene.number}: render ran before its picture and voice")
    return picture, voice


def changes_record(job: Job, scene: Scene) -> StationRecord:
    """The record of the scene's changed pictures. A missing one is a bug in the run order."""
    record = job.record_for(scene.number, Station.CHANGES)
    if record is None:
        raise UnknownError(f"scene {scene.number}: render ran before its changes were painted")
    return record


def scene_length(voice: StationRecord, tail_seconds: float) -> float:
    """How long a scene lasts: until its last spoken word ends, plus the profile's short tail.

    One rule for the video and for the detail page's storyboard, so their times always agree.
    The voice must have word timings (`scene_records` checks that before the video is built).
    """
    return voice.word_timings[-1].end + tail_seconds


class TimelineBuilder:
    """Builds the timeline of one job; it only reads files, through the project files port."""

    def __init__(self, profile: Profile, video_folder: Path, files: ProjectFiles) -> None:
        self._profile = profile
        self._video_folder = video_folder
        self._files = files

    def build(self, job: Job) -> Timeline:
        settings = self._profile.settings
        entries: list[TimelineEntry] = []
        start = 0.0
        for scene in job.brief.scenes:
            entry = self._entry(job, scene, start, is_first=not entries)
            entries.append(entry)
            start = entry.end
        return Timeline(
            width=settings.video.width,
            height=settings.video.height,
            fps=settings.video.fps,
            text_style=self._text_style(),
            sheets=settings.sheets,
            title=Title(
                text=job.brief.title,
                seconds=settings.timing.title_seconds,
                fade_out_seconds=settings.timing.text_fade_out_seconds,
            ),
            entries=tuple(entries),
            end_card=self._end_card(start),
        )

    def _entry(self, job: Job, scene: Scene, start: float, is_first: bool) -> TimelineEntry:
        timing = self._profile.settings.timing
        picture, voice = scene_records(job, scene)
        dissolves = scene.transition is Transition.DISSOLVE and not is_first
        clip = clip_of(job, scene)
        return TimelineEntry(
            scene_number=scene.number,
            start=start,
            length=scene_length(voice, timing.scene_tail_seconds),
            picture_path=self._found(scene, picture.result),
            voice_path=self._found(scene, voice.result),
            word_timings=voice.word_timings,
            clip_folder=None if clip is None else self._clip_folder(scene, clip.result),
            camera=self._camera_move(scene, has_clip=clip is not None),
            comes_in=Transition.DISSOLVE if dissolves else Transition.CUT,
            dissolve_seconds=timing.dissolve_seconds if dissolves else 0,
            labels=tuple(
                Label(
                    text=label.text,
                    start=_start_of(scene, label, voice),
                    fade_out_seconds=timing.text_fade_out_seconds,
                )
                for label in scene.labels
            )
            + self._stop_names(scene, voice),
            journey=self._journey(scene, voice),
            effects=self._effects(scene, voice),
            changes=self._changes(job, scene, voice),
            sounds=tuple(self._sound(scene, sound, voice) for sound in scene.sounds),
        )

    def _changes(self, job: Job, scene: Scene, voice: StationRecord) -> tuple[HeldPicture, ...]:
        """The changed pictures of the scene, each with the second its word is said."""
        if not scene.changes:
            return ()
        names = changes_record(job, scene).changed_pictures
        return tuple(
            HeldPicture(
                picture_path=self._found(scene, name), start=_start_of(scene, change, voice)
            )
            for change, name in zip(scene.changes, names, strict=True)
        )

    def _stop_names(self, scene: Scene, voice: StationRecord) -> tuple[Label, ...]:
        """The name of each stop, a label that sits below its place."""
        fade_out_seconds = self._profile.settings.timing.text_fade_out_seconds
        return tuple(
            Label(
                text=stop.text,
                start=_start_of(scene, stop, voice),
                fade_out_seconds=fade_out_seconds,
                under=Place(stop.x, stop.y),
            )
            for stop in scene.stops
        )

    def _journey(self, scene: Scene, voice: StationRecord) -> Journey | None:
        if scene.traveller is None:
            return None
        look = self._profile.settings.journey
        if look is None:
            raise UnknownError(f"scene {scene.number}: the profile has no [journey] table")
        return Journey(
            traveller_path=self._found(scene, scene.traveller),
            look=look,
            stops=tuple(
                JourneyStop(place=Place(stop.x, stop.y), arrives=_start_of(scene, stop, voice))
                for stop in scene.stops
            ),
        )

    def _effects(self, scene: Scene, voice: StationRecord) -> Effects | None:
        """Each effect of the scene with its second worked out (README 132).

        One that has no places yet is left out; the `effects_without_places` check says so.
        """
        placed = [effect for effect in scene.effects if effect.places]
        if not placed:
            return None
        look = self._profile.settings.effects
        if look is None:
            raise UnknownError(f"scene {scene.number}: the profile has no [effects] table")
        lights: list[LightWakes] = []
        steam: list[Steam] = []
        rain: list[Rain] = []
        arrivals: list[Arrival] = []
        for effect in placed:
            start = _start_of(scene, effect, voice)
            match effect.kind:
                case EffectKind.LIGHT:
                    lights.append(LightWakes(lamps=effect.places, start=start))
                case EffectKind.RAIN:
                    rain.append(Rain(corners=effect.places, start=start))
                case EffectKind.STEAM:
                    steam.append(
                        Steam(place=effect.places[0], width=effect.width or 1, start=start)
                    )
                case EffectKind.ARRIVES:
                    arrivals.append(
                        Arrival(
                            picture_path=self._found(scene, effect.file or ""),
                            place=effect.places[0],
                            width=effect.width or 1,
                            start=start,
                        )
                    )
        return Effects(
            look=look,
            lights=tuple(lights),
            steam=tuple(steam),
            rain=tuple(rain),
            arrivals=tuple(arrivals),
        )

    def _clip_folder(self, scene: Scene, clip: str) -> Path:
        """The clip's folder, found through its first frame."""
        return self._found(scene, f"{clip}/{clip_frame_file_name(0)}").parent

    def _camera_move(self, scene: Scene, has_clip: bool) -> CameraMove:
        camera = self._profile.settings.camera
        name = move_name(scene, camera, has_clip)
        if name not in camera.moves:
            raise UnknownError(f"scene {scene.number}: camera '{name}' is not a profile move")
        return camera.moves[name]

    def _sound(self, scene: Scene, sound: TimedItem, voice: StationRecord) -> Sound:
        return Sound(
            file_path=self._found(scene, sound_file_name(sound.text)),
            start=_start_of(scene, sound, voice) + self._falls_for(scene, sound),
            level=self._profile.settings.sound.effects_level,
            fade_out_seconds=self._profile.settings.sound.fade_out_seconds,
        )

    def _falls_for(self, scene: Scene, sound: TimedItem) -> float:
        """A sound with the same cue as an arriving thing is heard as it lands (README 133)."""
        look = self._profile.settings.effects
        lands = any(
            effect.kind is EffectKind.ARRIVES
            and effect.places
            and (effect.cue_word, effect.cue_seconds) == (sound.cue_word, sound.cue_seconds)
            for effect in scene.effects
        )
        return look.landing_seconds if look is not None and lands else 0.0

    def _text_style(self) -> TextStyle:
        text = self._profile.settings.text
        font_path = self._files.find_asset(text.font, self._video_folder, self._profile.name)
        if font_path is None:
            raise UnknownError(f"the font '{text.font}' is gone")
        return TextStyle(font_path=font_path, **text.model_dump(exclude={"font"}))

    def _end_card(self, start: float) -> EndCard | None:
        settings = self._profile.settings.end_card
        if settings is None:
            return None
        path = self._files.find_asset(settings.file, self._video_folder, self._profile.name)
        if path is None:
            raise UnknownError(f"the end card '{settings.file}' is gone")
        return EndCard(picture_path=path, start=start, seconds=settings.seconds)

    def _found(self, scene: Scene, name: str) -> Path:
        path = self._files.find_asset(name, self._video_folder, self._profile.name)
        if path is None:
            raise UnknownError(f"scene {scene.number}: '{name}' is gone")
        return path


def _start_of(scene: Scene, item: TimedItem, voice: StationRecord) -> float:
    """When a label, sound or stop starts, in seconds from the scene start (see the top)."""
    if item.cue_seconds is not None:
        return item.cue_seconds
    if item.cue_word is None:
        return 0.0
    if voice.spoken_line is None:
        raise UnknownError(f"scene {scene.number}: the voice has no spoken line")
    position = cue_position(voice.spoken_line, item.cue_word)
    if position is None or position.start >= len(voice.word_timings):
        raise UnknownError(f"scene {scene.number}: the cue '{item.cue_word}' has no spoken word")
    return voice.word_timings[position.start].start
