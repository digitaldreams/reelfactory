"""Contract tests for the renderer port, run against the fake and the Pillow renderer.

The inputs are small real files made here (a PNG and a WAV), so one test serves both.
"""

import wave
from pathlib import Path

import pytest
from PIL import Image
from timeline_parts import entry_of, timeline_of

from reelfactory.adapters.fakes import FakeRenderer
from reelfactory.adapters.pillow import PillowRenderer
from reelfactory.domain.inspection import ContactTile
from reelfactory.domain.project_layout import frame_file_name
from reelfactory.domain.timeline import Timeline
from reelfactory.ports.renderer import Renderer


@pytest.fixture(params=[FakeRenderer, PillowRenderer], ids=["fake", "pillow"])
def renderer(request: pytest.FixtureRequest) -> Renderer:
    return request.param()


FONTS = Path(__file__).parents[2] / "shared" / "fonts"
INTER = FONTS / "InterDisplay-Bold.ttf"
LONG_A = "extraordinarily"
LONG_B = "incomprehensibly"


@pytest.fixture(params=[FakeRenderer, PillowRenderer], ids=["fake", "pillow"])
def font_renderer(request: pytest.FixtureRequest) -> Renderer:
    """The same, but a fake told what its font lacks: Bangla letters, as Inter has none."""
    if request.param is FakeRenderer:
        return FakeRenderer(cannot_draw="\u0995\u09ab\u09bf \u200d", too_wide=(LONG_A, LONG_B))
    return PillowRenderer()


@pytest.fixture
def timeline(tmp_path: Path) -> Timeline:
    """One two-second scene whose picture and voice exist as real, tiny files."""
    Image.new("RGB", (60, 90), (120, 80, 40)).save(tmp_path / "1.png")
    with wave.open(str(tmp_path / "1.wav"), "wb") as voice:
        voice.setnchannels(1)
        voice.setsampwidth(2)
        voice.setframerate(8000)
        voice.writeframes(bytes(2 * 8000 * 2))
    return timeline_of(entry_of(1, 0, 2, tmp_path)).model_copy(update={"width": 54, "height": 96})


def test_render_fills_the_frames_folder_and_writes_the_audio(
    renderer: Renderer, timeline: Timeline, tmp_path: Path
) -> None:
    frames = tmp_path / "frames"
    audio = tmp_path / "audio.wav"

    renderer.render(timeline, frames, audio)

    assert any(frames.iterdir())
    assert audio.is_file()
    assert audio.stat().st_size > 0


def test_render_names_the_frames_by_the_project_layout(
    renderer: Renderer, timeline: Timeline, tmp_path: Path
) -> None:
    """Decision 66: the finisher reads `frame-000001.png` and on, counting from 1."""
    frames = tmp_path / "frames"

    renderer.render(timeline, frames, tmp_path / "audio.wav")

    names = sorted(file.name for file in frames.iterdir())
    assert names[0] == frame_file_name(1)
    assert names == [frame_file_name(number) for number in range(1, len(names) + 1)]


def test_the_preview_sheet_file_exists_after_the_call(
    renderer: Renderer, timeline: Timeline, tmp_path: Path
) -> None:
    sheet = tmp_path / "made" / "preview.png"

    renderer.make_preview_sheet(timeline, sheet)

    assert sheet.is_file()
    assert sheet.stat().st_size > 0


def test_the_look_sheet_file_exists_after_the_call(
    renderer: Renderer, timeline: Timeline, tmp_path: Path
) -> None:
    frames = tmp_path / "frames"
    renderer.render(timeline, frames, tmp_path / "audio.wav")
    sheet = tmp_path / "made" / "look.png"

    renderer.make_look_sheet(timeline, frames, sheet)

    assert sheet.is_file()
    assert sheet.stat().st_size > 0


def test_b61_the_contact_sheet_file_exists_after_the_call(
    renderer: Renderer, timeline: Timeline, tmp_path: Path
) -> None:
    picture = tmp_path / "1.png"  # made by the `timeline` fixture
    tiles = [ContactTile(picture, "0.00 s  #1"), ContactTile(picture, "1.20 s  #1  jump")]
    sheet = tmp_path / "made" / "check.png"

    renderer.make_contact_sheet(timeline, tiles, sheet)

    assert sheet.is_file()
    assert sheet.stat().st_size > 0


def test_b05_a_letter_the_font_has_is_not_reported(font_renderer: Renderer) -> None:
    assert font_renderer.characters_it_cannot_draw("coffee", INTER) == ()


def test_b05_spaces_and_invisible_characters_are_never_reported(font_renderer: Renderer) -> None:
    assert font_renderer.characters_it_cannot_draw("a b\u00a0c\n\u200d", INTER) == ()


def test_b05_each_missing_character_is_reported_once_in_order_of_appearance(
    font_renderer: Renderer,
) -> None:
    missing = font_renderer.characters_it_cannot_draw("\u09ab a \u0995 \u09ab \u0995", INTER)

    assert missing == ("\u09ab", "\u0995")


BIG = 200
WIDE_LINE = 960


def test_b60_a_long_word_at_a_big_size_is_wider_than_the_line(font_renderer: Renderer) -> None:
    wide = font_renderer.words_wider_than(f"a {LONG_A} b", INTER, BIG, WIDE_LINE)

    assert wide == (LONG_A,)


def test_b60_a_short_word_at_a_big_size_fits(font_renderer: Renderer) -> None:
    assert font_renderer.words_wider_than("a coffee b", INTER, BIG, WIDE_LINE) == ()


def test_b60_each_wide_word_is_reported_once_in_order_of_appearance(
    font_renderer: Renderer,
) -> None:
    """Inter at 200 px: both long words are far wider than the line, `a` is not."""
    text = f"{LONG_B} a {LONG_A} {LONG_B}"
    wide = font_renderer.words_wider_than(text, INTER, BIG, WIDE_LINE)

    assert wide == (LONG_B, LONG_A)
