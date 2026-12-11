"""Tests for the Pillow renderer's frames: B50 (size) and B53 (text fades in the last 0.28 s).

The pictures are made here with Pillow itself, in plain colours, so every pixel is known.
The frames are small (270x480 at 20 fps) so the tests stay fast.
"""

from itertools import pairwise
from pathlib import Path

import pytest
from PIL import Image, ImageDraw, ImageFont
from timeline_parts import STILL, sheets_of, style_of

from reelfactory.adapters.pillow import PillowRenderer
from reelfactory.adapters.pillow.renderer import RAQM_FIX_HINT
from reelfactory.adapters.pillow.text import label_sprites, load_font
from reelfactory.domain.brief import Transition
from reelfactory.domain.timeline import (
    CameraMove,
    EndCard,
    Label,
    TextStyle,
    Timeline,
    TimelineEntry,
    Title,
    ping_pong,
)

WIDTH, HEIGHT, FPS = 270, 480, 20
FADE = 0.28
FIRST_GREY = 200
SECOND_GREY = 100
BANGLA_WORD = "কিছু"  # the vowel sign ি is written before its letter, which only shaping does
PILL_GREY = 0x20  # label_background_colour below
TITLE_SECONDS = 0.4


def small_style() -> TextStyle:
    """The sample style made small enough for a 270x480 frame."""
    return style_of().model_copy(
        update={
            "title_size": 30,
            "title_height": 300,
            "title_outline_width": 2,
            "label_size": 20,
            "label_height": 100,
            "label_background_colour": "#202020",
            "label_padding": 10,
            "label_gap": 8,
            "widest_line": 200,
        }
    )


def grey_picture(folder: Path, name: str, grey: int) -> Path:
    path = folder / name
    Image.new("RGB", (300, 600), (grey, grey, grey)).save(path)
    return path


def scene(
    folder: Path, number: int, start: float, grey: int, labels: tuple[Label, ...] = ()
) -> TimelineEntry:
    return TimelineEntry(
        scene_number=number,
        start=start,
        length=1.0,
        picture_path=grey_picture(folder, f"{number}.png", grey),
        voice_path=folder / f"{number}.wav",
        camera=STILL,
        labels=labels,
    )


def timeline_of(*entries: TimelineEntry, end_card: EndCard | None = None) -> Timeline:
    return Timeline(
        width=WIDTH,
        height=HEIGHT,
        fps=FPS,
        text_style=small_style(),
        sheets=sheets_of(),
        title=Title(text="Coffee", seconds=TITLE_SECONDS, fade_out_seconds=FADE),
        entries=entries,
        end_card=end_card,
    )


def draw(timeline: Timeline, folder: Path) -> Path:
    frames = folder / "frames"
    PillowRenderer().draw_frames(timeline, frames)
    return frames


def frame_at(frames: Path, seconds: float) -> Image.Image:
    """The rendered frame that shows this second."""
    return Image.open(frames / f"frame-{round(seconds * FPS) + 1:06d}.png").convert("RGB")


def pixel_at(frame: Image.Image, place: tuple[int, int]) -> tuple[int, int, int]:
    """The colour of one pixel of an RGB frame."""
    pixel = frame.getpixel(place)
    assert isinstance(pixel, tuple)
    red, green, blue = pixel[:3]
    return red, green, blue


def label_opacity(frame: Image.Image, timeline: Timeline, picture_grey: int) -> float:
    """How much of the label's pill shows: 1 is the pill colour, 0 is the plain picture.

    A pixel in the pill's top padding is plain pill colour, so it mixes picture and pill only.
    """
    (sprite,) = label_sprites(("Fresh",), timeline.text_style, WIDTH)
    red, _green, _blue = pixel_at(frame, (WIDTH // 2, sprite.top + 3))
    return (picture_grey - red) / (picture_grey - PILL_GREY)


def labelled_timeline(folder: Path) -> Timeline:
    label = Label(text="Fresh", start=0.2, fade_out_seconds=FADE)
    return timeline_of(
        scene(folder, 1, 0.0, FIRST_GREY, (label,)),
        scene(folder, 2, 1.0, SECOND_GREY),
    )


def test_b50_frames_have_the_timelines_size_and_one_file_per_frame(tmp_path: Path) -> None:
    timeline = labelled_timeline(tmp_path)

    frames = draw(timeline, tmp_path)

    files = sorted(frames.glob("*.png"))
    assert [file.name for file in files[:2]] == ["frame-000001.png", "frame-000002.png"]
    assert len(files) == 2 * FPS  # two scenes of one second
    for file in (files[0], files[-1]):
        assert Image.open(file).size == (WIDTH, HEIGHT)


def test_b50_the_end_card_adds_its_seconds_and_fills_the_frame(tmp_path: Path) -> None:
    card = grey_picture(tmp_path, "card.png", 30)
    timeline = timeline_of(
        scene(tmp_path, 1, 0.0, FIRST_GREY),
        end_card=EndCard(picture_path=card, start=1.0, seconds=0.5),
    )

    frames = draw(timeline, tmp_path)

    assert len(list(frames.glob("*.png"))) == round(1.5 * FPS)
    assert pixel_at(frame_at(frames, 1.0), (5, 5)) == (30, 30, 30)
    assert pixel_at(frame_at(frames, 0.9), (5, 5)) == (FIRST_GREY,) * 3


def test_b53_a_label_is_whole_before_its_last_0_28_s_then_fades_and_is_gone_at_the_cut(
    tmp_path: Path,
) -> None:
    timeline = labelled_timeline(tmp_path)
    frames = draw(timeline, tmp_path)

    before_it_starts = label_opacity(frame_at(frames, 0.1), timeline, FIRST_GREY)
    whole = label_opacity(frame_at(frames, 0.5), timeline, FIRST_GREY)
    just_before_the_fade = label_opacity(frame_at(frames, 0.7), timeline, FIRST_GREY)
    half_gone = label_opacity(frame_at(frames, 0.85), timeline, FIRST_GREY)  # 0.15 s left
    almost_gone = label_opacity(frame_at(frames, 0.95), timeline, FIRST_GREY)  # 0.05 s left
    at_the_cut = label_opacity(frame_at(frames, 1.0), timeline, SECOND_GREY)

    assert before_it_starts == pytest.approx(0, abs=0.02)
    assert whole == pytest.approx(1, abs=0.02)
    assert just_before_the_fade == pytest.approx(1, abs=0.02)
    assert half_gone == pytest.approx(0.15 / FADE, abs=0.05)
    assert almost_gone == pytest.approx(0.05 / FADE, abs=0.05)
    assert at_the_cut == pytest.approx(0, abs=0.02)


def test_b53_the_title_shows_at_the_start_fades_in_its_last_seconds_and_is_gone(
    tmp_path: Path,
) -> None:
    frames = draw(labelled_timeline(tmp_path), tmp_path)
    band = (0, 250, WIDTH, 350)  # where the title (centre 300) is drawn

    def title_ink(seconds: float, grey: int = FIRST_GREY) -> int:
        brightness = frame_at(frames, seconds).crop(band).convert("L").tobytes()
        return sum(1 for level in brightness if level != grey)

    assert title_ink(0.0) > 500
    assert title_ink(0.35) > 0  # still there while it fades
    assert title_ink(0.5) == 0


def test_the_title_is_drawn_less_strongly_while_it_fades_out(tmp_path: Path) -> None:
    frames = draw(labelled_timeline(tmp_path), tmp_path)
    band = (0, 250, WIDTH, 350)

    def brightest(seconds: float) -> int:
        return max(frame_at(frames, seconds).crop(band).convert("L").tobytes())

    assert brightest(0.05) == 255  # white title text, whole
    assert brightest(0.3) < 255  # 0.1 s left of a 0.28 s fade over a grey picture


def test_a_second_label_sits_below_the_first_with_the_profiles_gap() -> None:
    style = small_style()

    first, second = label_sprites(("One", "Two"), style, WIDTH)

    assert first.top + first.image.height // 2 == style.label_height
    assert second.top == first.top + first.image.height + style.label_gap


def test_long_label_text_wraps_at_the_widest_line() -> None:
    style = small_style()
    (short,) = label_sprites(("Fresh",), style, WIDTH)
    (long,) = label_sprites(("Fresh coffee from the hills of the north " * 2,), style, WIDTH)

    assert long.image.width <= style.widest_line + 2 * style.label_padding + 2
    assert long.image.height > 2 * short.image.height


def test_a_camera_move_zooms_in_over_its_seconds_then_holds(tmp_path: Path) -> None:
    # A black picture with a white square in the middle: zooming in makes the square bigger.
    move = CameraMove(zoom_from=1, zoom_to=3, seconds=0.5)
    entry = scene(tmp_path, 1, 0.0, 0).model_copy(update={"camera": move})
    source = Image.new("RGB", (100, 200), (0, 0, 0))
    source.paste((255, 255, 255), (40, 90, 60, 110))
    source.save(entry.picture_path)
    frames = draw(timeline_of(entry), tmp_path)

    def white_pixels(seconds: float) -> int:
        brightness = frame_at(frames, seconds).convert("L").crop((0, 150, WIDTH, 330)).tobytes()
        return sum(1 for level in brightness if level > 200)

    assert white_pixels(0.0) < white_pixels(0.25) < white_pixels(0.5)
    assert white_pixels(0.5) == white_pixels(0.9)  # after the move the picture holds


def test_a_picture_covers_the_frame_with_a_centre_crop(tmp_path: Path) -> None:
    entry = scene(tmp_path, 1, 0.0, 0)
    wide = Image.new("RGB", (600, 300), (255, 0, 0))
    wide.paste((0, 0, 255), (300, 0, 600, 300))  # left half red, right half blue
    wide.save(entry.picture_path)

    frames = draw(timeline_of(entry), tmp_path)

    frame = frame_at(frames, 0.5)
    assert pixel_at(frame, (3, 400)) == (255, 0, 0)  # the red half shows on the left
    assert pixel_at(frame, (WIDTH - 4, 400)) == (0, 0, 255)  # and the blue half on the right


def test_a_dissolve_blends_from_the_last_frame_of_the_scene_before(tmp_path: Path) -> None:
    second = scene(tmp_path, 2, 1.0, SECOND_GREY).model_copy(
        update={"comes_in": Transition.DISSOLVE, "dissolve_seconds": 0.5}
    )
    timeline = timeline_of(scene(tmp_path, 1, 0.0, FIRST_GREY), second)

    frames = draw(timeline, tmp_path)

    middle = (FIRST_GREY + SECOND_GREY) // 2
    assert pixel_at(frame_at(frames, 1.0), (5, 5)) == (FIRST_GREY,) * 3
    assert pixel_at(frame_at(frames, 1.25), (5, 5)) == pytest.approx((middle,) * 3, abs=1)
    assert pixel_at(frame_at(frames, 1.5), (5, 5)) == (SECOND_GREY,) * 3


def test_a_shorter_render_leaves_no_old_frames_in_the_folder(tmp_path: Path) -> None:
    """The renderer owns the frames folder, so old frames never stay."""
    first = scene(tmp_path, 1, 0.0, FIRST_GREY)
    second = scene(tmp_path, 2, 1.0, SECOND_GREY)
    frames = tmp_path / "frames"
    renderer = PillowRenderer()

    renderer.draw_frames(timeline_of(first, second), frames)
    renderer.draw_frames(timeline_of(first), frames)

    assert len(list(frames.glob("frame-*.png"))) == FPS


def letter_shape(font: ImageFont.FreeTypeFont, letter: str) -> bytes:
    """The letter drawn white on black, as bytes, to compare shapes."""
    canvas = Image.new("L", (80, 80))
    ImageDraw.Draw(canvas).text((10, 10), letter, font=font, fill=255)
    return canvas.tobytes()


def test_a_line_of_bangla_renders_with_the_hind_siliguri_font() -> None:
    """Font problems show up now: the profile font draws Bangla letters as different shapes.

    A font without Bangla draws every letter as the same missing-letter box. The word is also
    drawn with the engine's own font loading and with the plain layout: the two differ only when
    raqm joins the letters (B95).
    """
    style = small_style().model_copy(
        update={"font_path": style_of("HindSiliguri-Bold.ttf").font_path, "widest_line": 400}
    )
    letters = "আমরসনবল"
    font = load_font(style, style.label_size)
    assert len({letter_shape(font, letter) for letter in letters}) == len(letters)

    plain = ImageFont.truetype(
        style.font_path, style.label_size, layout_engine=ImageFont.Layout.BASIC
    )
    shaped_word = letter_shape(font, BANGLA_WORD)
    assert shaped_word != letter_shape(plain, BANGLA_WORD), (
        f"Pillow cannot shape text on this machine. Fix: {RAQM_FIX_HINT}"
    )

    (sprite,) = label_sprites(("আমার সোনার বাংলা",), style, WIDTH)

    white = sprite.image.getchannel("R").tobytes().count(255)  # only the text is that red
    assert white > 200  # real text is drawn in the label colour
    assert sprite.image.width > 2 * style.label_padding + 80  # and it is a whole phrase wide


def clip_of_greys(folder: Path, greys: tuple[int, ...]) -> Path:
    """A clip folder whose frame k is plain grey `greys[k]` (JPEG, so only nearly that grey)."""
    clip = folder / "clip"
    clip.mkdir()
    for number, grey in enumerate(greys):
        Image.new("RGB", (WIDTH, HEIGHT), (grey, grey, grey)).save(clip / f"{number:04d}.jpg")
    return clip


def test_b42_the_renderer_plays_the_clip_forward_then_backward(tmp_path: Path) -> None:
    greys = (30, 130, 230)
    entry = scene(tmp_path, 1, 0.0, FIRST_GREY).model_copy(
        update={"clip_folder": clip_of_greys(tmp_path, greys)}
    )

    frames = draw(timeline_of(entry), tmp_path)

    shown = [
        pixel_at(frame_at(frames, number / FPS), (WIDTH // 2, HEIGHT - 5))[0]
        for number in range(2 * len(greys) + 2)
    ]
    expected = [greys[ping_pong(number, len(greys))] for number in range(2 * len(greys) + 2)]
    assert shown == pytest.approx(expected, abs=6)
    assert expected == [30, 130, 230, 130, 30, 130, 230, 130]  # no jump at the turn


def test_b42_a_moving_scene_ignores_its_still_picture_after_frame_zero(tmp_path: Path) -> None:
    entry = scene(tmp_path, 1, 0.0, FIRST_GREY).model_copy(
        update={"clip_folder": clip_of_greys(tmp_path, (30, 230))}
    )

    frames = draw(timeline_of(entry), tmp_path)

    first, second = (frame_at(frames, number / FPS) for number in (0, 1))
    assert pixel_at(first, (5, HEIGHT - 5))[0] == pytest.approx(30, abs=6)
    assert pixel_at(second, (5, HEIGHT - 5))[0] == pytest.approx(230, abs=6)


def test_b42_a_clip_moves_one_frame_per_video_frame_when_the_scene_starts_between_frames(
    tmp_path: Path,
) -> None:
    greys = (0, 20, 40, 60, 80, 100, 120, 140, 160, 180)
    first = scene(tmp_path, 1, 0.0, FIRST_GREY)
    moving = scene(tmp_path, 2, 1.025, FIRST_GREY).model_copy(  # half a frame at 20 fps
        update={"clip_folder": clip_of_greys(tmp_path, greys)}
    )
    frames = draw(timeline_of(first, moving), tmp_path)

    shown = [
        pixel_at(frame_at(frames, number / FPS), (WIDTH // 2, HEIGHT - 5))[0]
        for number in range(21, 29)
    ]

    assert shown[0] == pytest.approx(0, abs=8)  # frame 21 is the first one drawn: clip frame 0
    steps = [later - earlier for earlier, later in pairwise(shown)]
    assert steps == pytest.approx([20] * len(steps), abs=8)  # never 0 or 40


def test_b42_a_dissolve_into_a_moving_scene_starts_from_its_first_clip_frame(
    tmp_path: Path,
) -> None:
    greys = (100, 200, 200, 200)  # a clip whose frame 1 is far from frame 0
    moving = scene(tmp_path, 2, 1.025, 0).model_copy(
        update={
            "clip_folder": clip_of_greys(tmp_path, greys),
            "comes_in": Transition.DISSOLVE,
            "dissolve_seconds": 0.1,
        }
    )
    frames = draw(timeline_of(scene(tmp_path, 1, 0.0, 0), moving), tmp_path)

    first = pixel_at(frame_at(frames, 21 / FPS), (WIDTH // 2, HEIGHT - 5))[0]

    # A quarter of the way in: a quarter of clip frame 0 (100) over the black scene before.
    assert first == pytest.approx(25, abs=6)


def test_a_clip_frame_is_drawn_with_the_scenes_camera(tmp_path: Path) -> None:
    # Frame 0 of the clip: black with a white square in the middle; zooming in grows the square.
    clip = tmp_path / "clip"
    clip.mkdir()
    picture = Image.new("RGB", (100, 200), (0, 0, 0))
    picture.paste((255, 255, 255), (40, 90, 60, 110))
    picture.save(clip / "0000.jpg")
    picture.save(clip / "0001.jpg")
    move = CameraMove(zoom_from=1, zoom_to=3, seconds=0.5)
    entry = scene(tmp_path, 1, 0.0, 0).model_copy(update={"camera": move, "clip_folder": clip})
    frames = draw(timeline_of(entry), tmp_path)

    def white_pixels(seconds: float) -> int:
        brightness = frame_at(frames, seconds).convert("L").crop((0, 150, WIDTH, 330)).tobytes()
        return sum(1 for level in brightness if level > 200)

    assert white_pixels(0.0) < white_pixels(0.5)
