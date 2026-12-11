"""Small timeline pieces for tests that only need some valid timeline, not a built one.

Tests import this module by its plain name: pytest puts the `tests` folder on the path.
"""

from pathlib import Path

from reelfactory.domain.timeline import (
    CameraMove,
    SheetLook,
    TextStyle,
    Timeline,
    TimelineEntry,
    Title,
)

STILL = CameraMove(zoom_from=1, zoom_to=1, seconds=1)
FONTS = Path(__file__).parents[1] / "shared" / "fonts"


def style_of(font_name: str = "InterDisplay-Bold.ttf") -> TextStyle:
    """A text style like the sample profile's, with a real font from `shared/fonts/`."""
    return TextStyle(
        font_path=FONTS / font_name,
        title_size=120,
        title_colour="#FFFFFF",
        title_height=520,
        title_outline_colour="#1A1A1A",
        title_outline_width=12,
        label_size=62,
        label_colour="#FFFFFF",
        label_height=300,
        label_background_colour="#2B2B2B",
        label_padding=28,
        label_gap=20,
        widest_line=960,
    )


def sheets_of() -> SheetLook:
    """Sheet numbers like the sample profile's."""
    return SheetLook(preview_moments=(0.3, 0.85), look_columns=4, look_rows=3, picture_width=270)


def entry_of(number: int, start: float, length: float, folder: Path) -> TimelineEntry:
    """A cut-in scene with no labels or sounds, its files named under `folder`."""
    return TimelineEntry(
        scene_number=number,
        start=start,
        length=length,
        picture_path=folder / f"{number}.png",
        voice_path=folder / f"{number}.wav",
        camera=STILL,
    )


def timeline_of(*entries: TimelineEntry) -> Timeline:
    return Timeline(
        width=1080,
        height=1920,
        fps=30,
        text_style=style_of(),
        sheets=sheets_of(),
        title=Title(text="Title", seconds=2, fade_out_seconds=0),
        entries=entries,
    )
