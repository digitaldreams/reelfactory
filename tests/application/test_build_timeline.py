"""Tests for the timeline the Render station builds (decision 50): B50, B51, B52, B55, cues."""

from pathlib import Path

import pytest
from factory_line import FACTS, FRONT, SAMPLE, FactoryLine

from reelfactory.application.brief_reader import read_brief
from reelfactory.application.profile_loader import load_profile
from reelfactory.application.render import RenderStation
from reelfactory.application.timeline import move_name
from reelfactory.domain.brief import Transition
from reelfactory.domain.errors import ProfileWrongError, UnknownError
from reelfactory.domain.job import Job, Station
from reelfactory.domain.profile import PROFILE_FILES, CameraSettings
from reelfactory.domain.spoken import SpokenLine, SpokenPiece
from reelfactory.domain.timeline import CameraMove, Timeline

# Spoken: "In one hundred forty years coffee grew here." The fake aligner gives every spoken word
# 0.4 s, so "one" starts at 0.4 and "years" at 1.6. Eight words end at 3.2 s.
LINE = "In 140 years coffee grew here."
LINE_END = 3.2
TAIL = 0.3


def job_of_scenes(*extras: str) -> Job:
    """A job whose scenes all say LINE; each argument is the extra field lines of one scene."""
    text = FRONT
    for number, extra in enumerate(extras, start=1):
        text += f"## Scene {number}\n- Line: {LINE}\n- Picture: A ship\n{extra}\n"
    return Job(brief=read_brief(text + FACTS))


def built_timeline(
    factory: FactoryLine, job: Job, station: RenderStation | None = None
) -> Timeline:
    made = factory.made_before_motion(job)
    (station or factory.render).run(made)
    timeline = factory.renderer.calls[-1].arguments[0]
    assert isinstance(timeline, Timeline)
    return timeline


def station_with(factory: FactoryLine, *changes: tuple[str, str], extra: str = "") -> RenderStation:
    """A Render station whose profile has some sample settings replaced, or more text added."""
    texts = {path: (SAMPLE / path).read_text() for path in PROFILE_FILES}
    for old, new in changes:
        assert old in texts["settings.toml"]
        texts["settings.toml"] = texts["settings.toml"].replace(old, new)
    texts["settings.toml"] += extra
    profile = load_profile("sample", texts)
    return RenderStation(
        factory.renderer, factory.finisher, profile, factory.video_folder, factory.files
    )


def add_file(factory: FactoryLine, name: str) -> Path:
    path = factory.video_folder / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x")
    return path


def test_b50_the_timeline_has_the_profiles_size_and_rate(factory: FactoryLine) -> None:
    timeline = built_timeline(factory, job_of_scenes(""))

    assert (timeline.width, timeline.height, timeline.fps) == (1080, 1920, 30)


def test_the_timeline_has_the_title_for_the_profiles_seconds(factory: FactoryLine) -> None:
    timeline = built_timeline(factory, job_of_scenes(""))

    assert (timeline.title.text, timeline.title.seconds) == ("T", 2.5)


def test_the_title_fades_out_over_the_profiles_text_fade_out_seconds(
    factory: FactoryLine,
) -> None:
    timeline = built_timeline(factory, job_of_scenes(""))

    assert timeline.title.fade_out_seconds == 0.28


def test_the_timeline_has_the_text_style_with_the_fonts_full_path(factory: FactoryLine) -> None:
    font = add_file(factory, "fonts/Other.ttf")
    station = station_with(
        factory, ("InterDisplay-Bold.ttf", "Other.ttf"), ("title_size = 120", "title_size = 90")
    )

    style = built_timeline(factory, job_of_scenes(""), station).text_style

    assert style.font_path == font
    assert (style.title_size, style.title_height, style.title_outline_width) == (90, 520, 12)
    assert (style.label_size, style.label_height, style.label_padding) == (62, 300, 28)
    assert (style.title_colour, style.label_background_colour) == ("#FFFFFF", "#2B2B2B")
    assert (style.label_gap, style.widest_line) == (20, 960)


def test_a_font_that_is_gone_when_the_timeline_is_built_is_an_unknown_error(
    factory: FactoryLine,
) -> None:
    station = station_with(factory, ("InterDisplay-Bold.ttf", "Gone.ttf"))
    made = factory.made_before_motion(job_of_scenes(""))

    with pytest.raises(UnknownError, match=r"font 'fonts/Gone\.ttf' is gone"):
        station.run(made)


def test_a_scene_lasts_until_its_last_word_ends_plus_the_tail(factory: FactoryLine) -> None:
    first, second = built_timeline(factory, job_of_scenes("", "")).entries

    assert first.length == pytest.approx(LINE_END + TAIL)
    assert second.start == pytest.approx(first.end)


def test_b51_scenes_come_in_with_cuts_unless_the_brief_says_dissolve(factory: FactoryLine) -> None:
    entries = built_timeline(factory, job_of_scenes("", "- Transition: dissolve\n")).entries

    assert [(entry.comes_in, entry.dissolve_seconds) for entry in entries] == [
        (Transition.CUT, 0),
        (Transition.DISSOLVE, 0.5),
    ]


def test_b51_the_first_scene_comes_in_with_a_cut_even_when_it_asks_for_a_dissolve(
    factory: FactoryLine,
) -> None:
    (entry,) = built_timeline(factory, job_of_scenes("- Transition: dissolve\n")).entries

    assert (entry.comes_in, entry.dissolve_seconds) == (Transition.CUT, 0)


def test_b52_the_default_camera_is_the_profiles_slow_push_in(factory: FactoryLine) -> None:
    (entry,) = built_timeline(factory, job_of_scenes("")).entries

    assert (entry.camera.zoom_from, entry.camera.zoom_to, entry.camera.seconds) == (1.1, 1.2, 3)


def test_b52_a_scene_can_name_another_move(factory: FactoryLine) -> None:
    first, second = built_timeline(factory, job_of_scenes("- Camera: still\n", "")).entries

    assert (first.camera.zoom_from, first.camera.zoom_to) == (1.0, 1.0)
    assert second.camera.zoom_to == 1.2


def test_an_unknown_camera_that_passed_no_check_is_an_unknown_error(
    factory: FactoryLine,
) -> None:
    """`reel check` reports the camera as a brief error; the builder only guards its own input."""
    made = factory.made_before_motion(job_of_scenes("- Camera: swoop\n"))

    with pytest.raises(UnknownError, match="scene 1: camera 'swoop'"):
        factory.render.run(made)
    assert factory.renderer.calls == []


def test_a_word_cue_on_a_number_lands_on_its_spoken_words_time(factory: FactoryLine) -> None:
    (entry,) = built_timeline(factory, job_of_scenes("- Text: 140 years @ 140\n")).entries

    (label,) = entry.labels
    assert label.text == "140 years"  # on the screen the digits stay
    assert label.start == pytest.approx(0.4)  # "one" is the second spoken word
    assert label.fade_out_seconds == 0.28


def test_a_word_cue_on_a_plain_word_lands_on_that_words_time(factory: FactoryLine) -> None:
    (entry,) = built_timeline(factory, job_of_scenes("- Text: Coffee @ coffee\n")).entries

    assert entry.labels[0].start == pytest.approx(2.0)  # "coffee" is the sixth spoken word


def test_a_seconds_cue_and_no_cue_on_labels(factory: FactoryLine) -> None:
    extra = "- Text: Late @ 1.5s\n- Text: Early\n"

    (entry,) = built_timeline(factory, job_of_scenes(extra)).entries

    assert [(label.text, label.start) for label in entry.labels] == [("Late", 1.5), ("Early", 0)]


def test_b55_sounds_are_found_by_name_and_start_like_labels_at_the_profiles_level(
    factory: FactoryLine,
) -> None:
    birds = add_file(factory, "sounds/birds.wav")
    add_file(factory, "sounds/rain.wav")
    extra = "- Sound: birds\n- Sound: rain @ years\n- Sound: birds @ 2s\n"

    (entry,) = built_timeline(factory, job_of_scenes(extra)).entries

    assert [(sound.file_path, sound.start) for sound in entry.sounds] == [
        (birds, 0),
        (factory.video_folder / "sounds" / "rain.wav", pytest.approx(1.6)),
        (birds, 2),
    ]
    assert {sound.level for sound in entry.sounds} == {0.3}


def test_b55_the_only_audio_in_the_timeline_is_the_voice_and_the_sound_effects(
    factory: FactoryLine,
) -> None:
    birds = add_file(factory, "sounds/birds.wav")

    timeline = built_timeline(factory, job_of_scenes("- Sound: birds\n", ""))

    audio_files = {
        path
        for entry in timeline.entries
        for path in (entry.voice_path, *(sound.file_path for sound in entry.sounds))
    }
    voices = {entry.voice_path for entry in timeline.entries}
    assert audio_files == voices | {birds}


def test_b55_a_music_table_in_the_profile_is_an_unknown_setting() -> None:
    texts = {path: (SAMPLE / path).read_text() for path in PROFILE_FILES}
    texts["settings.toml"] += '\n[music]\nfile = "song.mp3"\n'

    with pytest.raises(ProfileWrongError, match="music: unknown setting"):
        load_profile("sample", texts)


def test_a_sound_that_is_gone_when_the_timeline_is_built_is_an_unknown_error(
    factory: FactoryLine,
) -> None:
    """`reel check` reports a missing sound as a brief error; the builder only guards itself."""
    made = factory.made_before_motion(job_of_scenes("", "- Sound: birds\n"))

    with pytest.raises(UnknownError, match=r"scene 2: 'sounds/birds.wav' is gone"):
        factory.render.run(made)
    assert factory.renderer.calls == []


def test_without_an_end_card_table_the_timeline_has_no_end_card(factory: FactoryLine) -> None:
    assert built_timeline(factory, job_of_scenes("")).end_card is None


def test_an_end_card_starts_after_the_last_scene(factory: FactoryLine) -> None:
    card = add_file(factory, "end.png")
    station = station_with(factory, extra='\n[end_card]\nfile = "end.png"\nseconds = 2\n')

    timeline = built_timeline(factory, job_of_scenes("", ""), station)

    assert timeline.end_card is not None
    assert timeline.end_card.picture_path == card
    assert timeline.end_card.start == pytest.approx(timeline.entries[-1].end)
    assert timeline.end_card.seconds == 2


def test_an_end_card_file_that_is_gone_when_the_timeline_is_built_is_an_unknown_error(
    factory: FactoryLine,
) -> None:
    station = station_with(factory, extra='\n[end_card]\nfile = "end.png"\nseconds = 2\n')
    made = factory.made_before_motion(job_of_scenes(""))

    with pytest.raises(UnknownError, match=r"end card 'end\.png' is gone"):
        station.run(made)


def test_b50_b52_b55_the_timeline_shows_the_profiles_values_not_fixed_ones(
    factory: FactoryLine,
) -> None:
    add_file(factory, "sounds/birds.wav")
    job = job_of_scenes("- Sound: birds\n")
    station = station_with(
        factory,
        ("width = 1080", "width = 720"),
        ("widest_line = 960", "widest_line = 600"),  # decision 98: the line must fit 720
        ("height = 1920", "height = 1280"),
        ("fps = 30", "fps = 24"),
        ("zoom_from = 1.1", "zoom_from = 1.05"),
        ("zoom_to = 1.2", "zoom_to = 1.3"),
        ("seconds = 3", "seconds = 4"),
        ("effects_level = 0.3", "effects_level = 0.2"),
    )

    timeline = built_timeline(factory, job, station)

    (entry,) = timeline.entries
    assert (timeline.width, timeline.height, timeline.fps) == (720, 1280, 24)
    assert (entry.camera.zoom_from, entry.camera.zoom_to, entry.camera.seconds) == (1.05, 1.3, 4)
    assert [sound.level for sound in entry.sounds] == [0.2]


@pytest.mark.parametrize(
    "change",
    [
        ("fps = 30", "fps = 24"),
        ("dissolve_seconds = 0.5", "dissolve_seconds = 0.6"),
        ("text_fade_out_seconds = 0.28", "text_fade_out_seconds = 0.3"),
        ("title_seconds = 2.5", "title_seconds = 3"),
        ("scene_tail_seconds = 0.3", "scene_tail_seconds = 0.4"),
        ("effects_level = 0.3", "effects_level = 0.2"),
        ("zoom_to = 1.2", "zoom_to = 1.3"),
        ("title_size = 120", "title_size = 100"),
        ('label_colour = "#FFFFFF"', 'label_colour = "#EEEEEE"'),
        ("label_gap = 20", "label_gap = 24"),
        ("widest_line = 960", "widest_line = 900"),
        ("preview_moments = [0.3, 0.85]", "preview_moments = [0.3, 0.9]"),
        ("look_columns = 4", "look_columns = 5"),
        ("look_rows = 3", "look_rows = 2"),
        ("picture_width = 270", "picture_width = 300"),
        ("InterDisplay-Bold.ttf", "Inter-Medium.ttf"),
    ],
)
def test_a_changed_timeline_setting_renders_again(
    factory: FactoryLine, change: tuple[str, str]
) -> None:
    add_file(factory, "fonts/Inter-Medium.ttf")
    made = factory.made_before_motion(job_of_scenes(""))
    first = factory.render.run(made)

    station_with(factory, change).run(first)

    assert len(factory.renders) == 2


@pytest.mark.parametrize(
    "new_extra",
    ["- Text: Hi\n", "- Camera: still\n", "- Transition: dissolve\n", "- Sound: birds\n"],
)
def test_a_changed_label_camera_transition_or_sound_renders_again(
    factory: FactoryLine, new_extra: str
) -> None:
    """The second scene changes; a dissolve only means something on a scene that is not first."""
    add_file(factory, "sounds/birds.wav")
    first = factory.render.run(factory.made_before_motion(job_of_scenes("", "")))
    changed = Job(brief=job_of_scenes("", new_extra).brief, records=first.records)

    factory.render.run(changed)

    assert len(factory.renders) == 2


def test_a_changed_font_file_renders_again(factory: FactoryLine) -> None:
    first = factory.render.run(factory.made_before_motion(job_of_scenes("")))
    (factory.video_folder.parents[1] / "shared" / "fonts" / "InterDisplay-Bold.ttf").write_bytes(
        b"a newer font"
    )

    factory.render.run(first)

    assert len(factory.renders) == 2


def test_a_changed_end_card_file_renders_again(factory: FactoryLine) -> None:
    add_file(factory, "end.png")
    station = station_with(factory, extra='\n[end_card]\nfile = "end.png"\nseconds = 2\n')
    first = station.run(factory.made_before_motion(job_of_scenes("")))
    (factory.video_folder / "end.png").write_bytes(b"another picture")

    station.run(first)

    assert len(factory.renders) == 2


def with_voice_record_changed(job: Job, **changes: object) -> Job:
    """The job with its voice records changed, as a damaged saved job would be."""
    records = tuple(
        record.model_copy(update=changes) if record.station is Station.VOICE else record
        for record in job.records
    )
    return job.model_copy(update={"records": records})


def test_a_cue_with_no_spoken_line_is_an_unknown_error(factory: FactoryLine) -> None:
    made = factory.made_before_motion(job_of_scenes("- Text: Hi @ years\n"))

    with pytest.raises(UnknownError, match="scene 1: the voice has no spoken line"):
        factory.render.run(with_voice_record_changed(made, spoken_line=None))


def test_a_cue_word_that_is_not_in_the_spoken_line_is_an_unknown_error(
    factory: FactoryLine,
) -> None:
    made = factory.made_before_motion(job_of_scenes("- Text: Hi @ years\n"))
    other_line = SpokenLine(pieces=(SpokenPiece(written="Other", spoken="Other"),))

    with pytest.raises(UnknownError, match="scene 1: the cue 'years' has no spoken word"):
        factory.render.run(with_voice_record_changed(made, spoken_line=other_line))


def test_b42_a_moving_scene_has_the_clip_and_the_still_camera(factory: FactoryLine) -> None:
    job = factory.motion.run(factory.made_before_motion(job_of_scenes("- Motion: mist\n", "")))

    factory.render.run(job)
    timeline = factory.renderer.calls[-1].arguments[0]
    assert isinstance(timeline, Timeline)
    moving, resting = timeline.entries
    assert moving.clip_folder == factory.video_folder / "clips" / "scene-1"
    assert (moving.camera.zoom_from, moving.camera.zoom_to) == (1.0, 1.0)
    assert resting.clip_folder is None
    assert resting.camera.zoom_to == 1.2  # the profile's default move, as before


def test_a_scene_whose_clip_was_not_made_stays_a_picture_with_its_camera(
    factory: FactoryLine,
) -> None:
    factory.animator.make_nothing_next()
    job = factory.motion.run(factory.made_before_motion(job_of_scenes("- Motion: mist\n")))

    factory.render.run(job)

    timeline = factory.renderer.calls[-1].arguments[0]
    assert isinstance(timeline, Timeline)
    (entry,) = timeline.entries
    assert entry.clip_folder is None
    assert entry.camera.zoom_to == 1.2


def test_a_new_clip_renders_again(factory: FactoryLine) -> None:
    job = factory.motion.run(factory.made_before_motion(job_of_scenes("- Motion: mist\n")))
    rendered = factory.render.run(job)
    changed_clip = job_of_scenes("- Motion: rain\n").model_copy(
        update={"records": rendered.records}
    )

    factory.render.run(factory.motion.run(changed_clip))

    assert len(factory.renders) == 2


def job_with_motion_line_removed(job: Job) -> Job:
    """The same job after the owner deleted the Motion line of scene 1 (the records stay)."""
    return job_of_scenes("").model_copy(update={"records": job.records})


def test_removing_the_motion_line_makes_the_scene_a_picture_again_and_renders_again(
    factory: FactoryLine,
) -> None:
    moving = factory.motion.run(factory.made_before_motion(job_of_scenes("- Motion: mist\n")))
    factory.render.run(moving)

    still = factory.motion.run(job_with_motion_line_removed(moving))
    factory.render.run(still)

    timeline = factory.renderer.calls[-1].arguments[0]
    assert isinstance(timeline, Timeline)
    (entry,) = timeline.entries
    assert entry.clip_folder is None
    assert entry.camera.zoom_to == 1.2  # its own camera again
    assert len(factory.renders) == 2


def test_a_moving_scene_keeps_the_still_move_its_brief_names(factory: FactoryLine) -> None:
    hold = "\n[camera.moves.hold]\nzoom_from = 1.0\nzoom_to = 1.0\nseconds = 2\n"
    station = station_with(factory, extra=hold)
    job = factory.motion.run(
        factory.made_before_motion(job_of_scenes("- Camera: hold\n- Motion: mist\n", ""))
    )

    timeline = built_timeline(factory, job, station)

    assert timeline.entries[0].camera.seconds == 2  # "hold", not the profile's first still move


def test_a_moving_scene_with_no_profile_still_move_is_an_unknown_error() -> None:
    scene = job_of_scenes("").brief.scenes[0]
    push = CameraMove(zoom_from=1.1, zoom_to=1.2, seconds=3)
    camera = CameraSettings(default="push", moves={"push": push})

    with pytest.raises(UnknownError, match="scene 1: the profile has no still camera move"):
        move_name(scene, camera, has_clip=True)
