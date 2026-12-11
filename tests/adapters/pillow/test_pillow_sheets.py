"""Tests for the Pillow renderer's sheets: B57 (preview sheet) and B58 (look sheet).

Each scene's picture is one plain colour, so what a cell shows is known from one pixel.
"""

from pathlib import Path

import pytest
from PIL import Image
from timeline_parts import STILL, sheets_of, style_of

from reelfactory.adapters.pillow import PillowRenderer
from reelfactory.domain.inspection import ContactTile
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
    sheets = sheets_of().model_copy(
        update={"picture_width": PICTURE_WIDTH, "preview_moments": (0.0, 0.5, 1.0)}
    )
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


def tiles_of(folder: Path, count: int, caption: str = "") -> list[ContactTile]:
    return [
        ContactTile(scene(folder, number, 0).picture_path, caption)
        for number in range(1, count + 1)
    ]


def test_b61_the_contact_sheet_has_the_profiles_columns_and_a_row_for_each_four_tiles(
    tmp_path: Path,
) -> None:
    timeline = timeline_of(scenes_in(tmp_path, 1))
    path = tmp_path / "check.png"

    PillowRenderer().make_contact_sheet(timeline, tiles_of(tmp_path, 5), path)

    with Image.open(path) as sheet:
        assert sheet.width == 4 * PICTURE_WIDTH  # look_columns is 4
        assert sheet.height > 2 * CELL_HEIGHT  # two rows, each with room for its caption
        assert sheet.height < 3 * CELL_HEIGHT
        row_height = sheet.height // 2
        for index in range(5):
            column, row = index % 4, index // 4
            middle = (column * PICTURE_WIDTH + PICTURE_WIDTH // 2, row * row_height + 10)
            assert sheet.convert("RGB").getpixel(middle) == (grey_of(index + 1),) * 3


def lit_pixels_under_the_picture(sheet: Image.Image, column: int) -> int:
    """Pixels brighter than the background in the caption strip of the first row."""
    strip = sheet.convert("L").crop(
        (column * PICTURE_WIDTH, CELL_HEIGHT, (column + 1) * PICTURE_WIDTH, sheet.height)
    )
    return sum(strip.histogram()[129:])


def test_b61_a_caption_is_drawn_under_its_picture_and_none_when_it_is_empty(
    tmp_path: Path,
) -> None:
    timeline = timeline_of(scenes_in(tmp_path, 1))
    tiles = [*tiles_of(tmp_path, 1, "12.40 s  #2  jump"), *tiles_of(tmp_path, 1, "")]
    path = tmp_path / "check.png"

    PillowRenderer().make_contact_sheet(timeline, tiles, path)

    with Image.open(path) as sheet:
        assert lit_pixels_under_the_picture(sheet, 0) > 20
        assert lit_pixels_under_the_picture(sheet, 1) == 0


def caption_strip_with_font(folder: Path, font_name: str, caption: str) -> bytes:
    """The pixels of the caption strip of a one-tile contact sheet drawn with this font."""
    timeline = timeline_of(scenes_in(folder, 1))
    style = style_of(font_name)
    timeline = timeline.model_copy(update={"text_style": style})
    path = folder / f"{font_name}.png"

    PillowRenderer().make_contact_sheet(timeline, tiles_of(folder, 1, caption), path)

    with Image.open(path) as sheet:
        strip = sheet.convert("L").crop((0, CELL_HEIGHT, PICTURE_WIDTH, sheet.height))
        assert sum(strip.histogram()[129:]) > 0  # something was drawn, whichever font it was
        return strip.tobytes()


def test_b61_a_caption_is_drawn_with_the_profiles_font_so_bangla_can_be_shown(
    tmp_path: Path,
) -> None:
    """Inter has no Bangla letters and draws a box for each, so only Hind Siliguri differs."""
    bangla = "\u0995\u09ab\u09bf"

    with_inter = caption_strip_with_font(tmp_path, "InterDisplay-Bold.ttf", bangla)
    with_hind = caption_strip_with_font(tmp_path, "HindSiliguri-Bold.ttf", bangla)

    assert with_inter != with_hind


def test_b61_the_contact_sheet_uses_the_columns_of_the_profile(tmp_path: Path) -> None:
    timeline = timeline_of(scenes_in(tmp_path, 1))
    three = timeline.sheets.model_copy(update={"look_columns": 3})
    path = tmp_path / "check.png"

    PillowRenderer().make_contact_sheet(
        timeline.model_copy(update={"sheets": three}), tiles_of(tmp_path, 4), path
    )

    with Image.open(path) as sheet:
        assert sheet.width == 3 * PICTURE_WIDTH
        assert (
            2 * CELL_HEIGHT < sheet.height < 3 * CELL_HEIGHT
        )  # four tiles in three columns: two rows


def test_b61_a_sheet_of_no_tiles_is_refused(tmp_path: Path) -> None:
    timeline = timeline_of(scenes_in(tmp_path, 1))

    with pytest.raises(ValueError, match="at least one"):
        PillowRenderer().make_contact_sheet(timeline, [], tmp_path / "check.png")
