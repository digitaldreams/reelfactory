"""Tests for the Pillow renderer's sheets: B57 (preview sheet) and B58 (look sheet).

Each scene's picture is one plain colour, so what a cell shows is known from one pixel.
"""

from pathlib import Path

import pytest
from PIL import Image
from timeline_parts import STILL, sheets_of, style_of

from reelfactory.adapters.pillow import PillowRenderer
from reelfactory.domain.timeline import SheetLook, Timeline, TimelineEntry, Title

WIDTH, HEIGHT, FPS = 108, 192, 10
PICTURE_WIDTH = 54
CELL_HEIGHT = 96  # 54 wide at the video's 108 x 192 shape


def grey_of(scene_number: int) -> int:
    return 20 * scene_number


def scene(folder: Path, number: int, start: float, length: float = 1.0) -> TimelineEntry:
    path = folder / f"{number}.png"
    Image.new("RGB", (120, 240), (grey_of(number),) * 3).save(path)
    return TimelineEntry(
        scene_number=number,
        start=start,
        length=length,
        picture_path=path,
        voice_path=folder / f"{number}.wav",
        camera=STILL,
    )


def timeline_of(entries: tuple[TimelineEntry, ...], sheets: SheetLook | None = None) -> Timeline:
    small = sheets_of().model_copy(update={"picture_width": PICTURE_WIDTH})
    return Timeline(
        width=WIDTH,
        height=HEIGHT,
        fps=FPS,
        text_style=style_of().model_copy(update={"title_size": 10, "title_outline_width": 1}),
        sheets=sheets or small,
        # the title is gone before any preview moment, so cells show the plain picture
        title=Title(text="T", seconds=0.01, fade_out_seconds=0),
        entries=entries,
    )


def scenes_in(folder: Path, count: int) -> tuple[TimelineEntry, ...]:
    return tuple(scene(folder, number, number - 1.0) for number in range(1, count + 1))


def grey_at(sheet: Image.Image, column: int, row: int, cell_height: int = CELL_HEIGHT) -> int:
    """The grey of the middle of one cell."""
    pixel = sheet.convert("RGB").getpixel(
        (column * PICTURE_WIDTH + PICTURE_WIDTH // 2, row * cell_height + cell_height // 2)
    )
    assert isinstance(pixel, tuple)
    return pixel[0]


def test_b57_the_preview_has_a_row_for_each_scene_and_a_column_for_each_moment(
    tmp_path: Path,
) -> None:
    timeline = timeline_of(scenes_in(tmp_path, 3))
    path = tmp_path / "preview.png"

    PillowRenderer().make_preview_sheet(timeline, path)

    with Image.open(path) as sheet:
        assert sheet.size == (2 * PICTURE_WIDTH, 3 * CELL_HEIGHT)
        for row in range(3):
            for column in range(2):
                assert grey_at(sheet, column, row) == grey_of(row + 1)


def test_b57_the_moments_come_from_the_profile(tmp_path: Path) -> None:
    sheets = sheets_of().model_copy(update={"picture_width": PICTURE_WIDTH})
    sheets = sheets.model_copy(update={"preview_moments": (0.0, 0.5, 1.0)})
    timeline = timeline_of(scenes_in(tmp_path, 2), sheets)
    path = tmp_path / "preview.png"

    PillowRenderer().make_preview_sheet(timeline, path)

    with Image.open(path) as sheet:
        assert sheet.size == (3 * PICTURE_WIDTH, 2 * CELL_HEIGHT)
        # moment 1 is the scene's end: still the same scene, never the next one's picture
        assert grey_at(sheet, 2, 0) == grey_of(1)


def draw_look_frames(timeline: Timeline, folder: Path) -> Path:
    frames = folder / "frames"
    PillowRenderer().draw_frames(timeline, frames)
    return frames


def test_b58_the_look_sheet_has_the_columns_and_rows_of_the_profile(tmp_path: Path) -> None:
    timeline = timeline_of(scenes_in(tmp_path, 12))  # 12 seconds, 120 frames
    frames = draw_look_frames(timeline, tmp_path)
    path = tmp_path / "look.png"

    PillowRenderer().make_look_sheet(timeline, frames, path)

    with Image.open(path) as sheet:
        assert sheet.size == (4 * PICTURE_WIDTH, 3 * CELL_HEIGHT)
        # twelve cells over twelve one-second scenes: cell n shows scene n+1
        greys = [grey_at(sheet, number % 4, number // 4) for number in range(12)]
        assert greys == [grey_of(number) for number in range(1, 13)]


def test_b58_changing_the_columns_changes_the_sheet(tmp_path: Path) -> None:
    timeline = timeline_of(scenes_in(tmp_path, 4))
    frames = draw_look_frames(timeline, tmp_path)
    wider = timeline.sheets.model_copy(update={"look_columns": 6, "look_rows": 1})
    path = tmp_path / "look.png"

    PillowRenderer().make_look_sheet(timeline.model_copy(update={"sheets": wider}), frames, path)

    with Image.open(path) as sheet:
        assert sheet.size == (6 * PICTURE_WIDTH, CELL_HEIGHT)


def test_b58_with_fewer_frames_than_cells_the_sheet_uses_the_frames_there_are(
    tmp_path: Path,
) -> None:
    timeline = timeline_of((scene(tmp_path, 1, 0.0, length=0.3),))  # three frames
    frames = draw_look_frames(timeline, tmp_path)
    path = tmp_path / "look.png"

    PillowRenderer().make_look_sheet(timeline, frames, path)

    with Image.open(path) as sheet:
        assert sheet.size == (4 * PICTURE_WIDTH, 3 * CELL_HEIGHT)
        assert grey_at(sheet, 2, 0) == grey_of(1)
        assert grey_at(sheet, 3, 0) == 0  # no frame for this cell
        assert sheet.mode == "RGB"


def test_a_look_sheet_without_any_frame_is_refused(tmp_path: Path) -> None:
    timeline = timeline_of(scenes_in(tmp_path, 1))
    (tmp_path / "frames").mkdir()

    with pytest.raises(ValueError, match="at least one frame"):
        PillowRenderer().make_look_sheet(timeline, tmp_path / "frames", tmp_path / "look.png")
