"""Unit tests for what the stations make: pictures, voice lines, timings, timeline."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from reelfactory.domain.media import (
    Picture,
    PictureOrigin,
    Timeline,
    TimelineEntry,
    VoiceLine,
    WordTiming,
)

PICTURE = Path("/videos/demo/pictures/scene-1.png")
VOICE = Path("/videos/demo/voice/scene-1.wav")


class TestPicture:
    def test_supplied_picture_has_no_description(self) -> None:
        picture = Picture(scene_number=2, origin=PictureOrigin.SUPPLIED, file_name="ship.jpg")
        assert picture.description is None

    def test_generated_picture_needs_description(self) -> None:
        with pytest.raises(ValidationError):
            Picture(scene_number=1, origin=PictureOrigin.GENERATED, file_name="a.png")
        picture = Picture(
            scene_number=1,
            origin=PictureOrigin.GENERATED,
            file_name="a.png",
            description="A branch",
        )
        assert picture.description == "A branch"

    def test_supplied_picture_with_description_is_rejected(self) -> None:
        with pytest.raises(ValidationError):
            Picture(
                scene_number=1,
                origin=PictureOrigin.SUPPLIED,
                file_name="a.png",
                description="x",
            )

    def test_scene_number_must_be_at_least_one(self) -> None:
        with pytest.raises(ValidationError):
            Picture(scene_number=0, origin=PictureOrigin.SUPPLIED, file_name="a.png")


class TestVoiceLine:
    def test_keeps_written_and_spoken_text(self) -> None:
        line = VoiceLine(written_text="৩৫০ টাকা", spoken_text="সাড়ে তিনশো টাকা", mood="warm")
        assert line.spoken_text == "সাড়ে তিনশো টাকা"
        assert line.mood == "warm"


class TestWordTiming:
    def test_zero_length_word_is_allowed(self) -> None:
        assert WordTiming(word="hi", start=0, end=0).end == 0

    @pytest.mark.parametrize(("start", "end"), [(-0.1, 1), (1, 0.5)])
    def test_bad_times_are_rejected(self, start: float, end: float) -> None:
        with pytest.raises(ValidationError):
            WordTiming(word="hi", start=start, end=end)


class TestTimeline:
    def test_entries_in_order(self) -> None:
        timeline = Timeline(
            entries=(
                TimelineEntry(
                    scene_number=1,
                    start=0,
                    length=2,
                    word_timings=(WordTiming(word="hi", start=0, end=0.5),),
                    picture_path=PICTURE,
                    voice_path=VOICE,
                ),
                TimelineEntry(
                    scene_number=2, start=2, length=3, picture_path=PICTURE, voice_path=VOICE
                ),
            )
        )
        assert timeline.entries[1].end == 5

    def test_overlap_is_rejected(self) -> None:
        with pytest.raises(ValidationError, match="overlap"):
            Timeline(
                entries=(
                    TimelineEntry(
                        scene_number=1, start=0, length=2, picture_path=PICTURE, voice_path=VOICE
                    ),
                    TimelineEntry(
                        scene_number=2, start=1, length=2, picture_path=PICTURE, voice_path=VOICE
                    ),
                )
            )

    def test_needs_an_entry(self) -> None:
        with pytest.raises(ValidationError):
            Timeline(entries=())

    @pytest.mark.parametrize("length", [0, -1])
    def test_entry_length_must_be_above_zero(self, length: float) -> None:
        with pytest.raises(ValidationError):
            TimelineEntry(
                scene_number=1, start=0, length=length, picture_path=PICTURE, voice_path=VOICE
            )

    def test_entry_scene_number_must_be_at_least_one(self) -> None:
        with pytest.raises(ValidationError):
            TimelineEntry(scene_number=0, start=0, length=1, picture_path=PICTURE, voice_path=VOICE)


class TestTimelineEntryFiles:
    @pytest.mark.parametrize("missing", ["picture_path", "voice_path"])
    def test_picture_and_voice_are_both_required(self, missing: str) -> None:
        files = {"picture_path": PICTURE, "voice_path": VOICE}
        del files[missing]
        with pytest.raises(ValidationError, match=missing):
            TimelineEntry.model_validate({"scene_number": 1, "start": 0, "length": 2, **files})

    def test_both_files_are_kept(self) -> None:
        entry = TimelineEntry(
            scene_number=1, start=0, length=2, picture_path=PICTURE, voice_path=VOICE
        )
        assert (entry.picture_path, entry.voice_path) == (PICTURE, VOICE)
