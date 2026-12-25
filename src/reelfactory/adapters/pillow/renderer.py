"""The Pillow renderer: draws every frame of the timeline as a PNG file and mixes the sound
(README decisions 39, 51, 57, 58).

It decides nothing. Every time, size, colour and place comes from the timeline. The file
`frame-000001.png` shows second 0 of the video, the next one shows 1 / fps, and so on. The video
ends where the end card ends, or where the last scene ends when there is no end card.
The sound mix is in `mix.py`.
"""

import math
from collections.abc import Iterator, Sequence
from pathlib import Path

from PIL import Image, features

from reelfactory.adapters.pillow.effects import EffectsDrawing
from reelfactory.adapters.pillow.glyphs import characters_without_glyph
from reelfactory.adapters.pillow.journey import JourneyDrawing
from reelfactory.adapters.pillow.mix import write_mix
from reelfactory.adapters.pillow.pictures import load_picture, picture_on_frame
from reelfactory.adapters.pillow.sheets import contact_sheet, grid_sheet
from reelfactory.adapters.pillow.text import (
    Sprite,
    label_sprites,
    name_sprite,
    title_sprite,
    words_wider_than,
)
from reelfactory.domain.errors import ToolNotReadyError
from reelfactory.domain.inspection import ContactTile
from reelfactory.domain.project_layout import CLIP_FRAMES_GLOB, FRAME_FILES_GLOB, frame_file_name
from reelfactory.domain.timeline import CameraView, Label, Timeline, TimelineEntry, looped

# Level 1 is the fastest PNG compression: a 60 second video is nearly 2000 big frames.
PNG_COMPRESSION = 1
# The end card: the picture just filling the frame, no zoom, in the middle.
FILLING_THE_FRAME = CameraView(zoom=1, across=0.5, down=0.5)
RAQM_FIX_HINT = (
    "install fribidi (`brew install fribidi`), then link it once where Pillow looks for it: "
    "`sudo mkdir -p /usr/local/lib && "
    "sudo ln -s /opt/homebrew/lib/libfribidi.0.dylib /usr/local/lib/libfribidi.dylib`"
)


class PillowRenderer:
    """Draws frames and mixes the sound. It holds no model."""

    def check_ready(self) -> None:
        """Ready only when Pillow can shape text (raqm), or Bangla letters come out broken (B95).

        Raises ToolNotReadyError with the fix. This only asks Pillow; nothing heavy is loaded.
        """
        if not features.check_feature("raqm"):
            raise ToolNotReadyError(
                "Pillow cannot shape text (its raqm layout is missing), so Bangla letters "
                "would be drawn broken",
                fix_hint=RAQM_FIX_HINT,
            )

    def release(self) -> None:
        """Nothing is loaded between calls."""

    def make_contact_sheet(
        self, timeline: Timeline, tiles: Sequence[ContactTile], sheet_path: Path
    ) -> None:
        """The given pictures in a grid, each with its caption under it (README 93)."""
        sheets = timeline.sheets
        sheet = contact_sheet(
            _open_tiles(tiles),
            sheets.look_columns,
            sheets.picture_width,
            timeline.text_style.font_path,
        )
        _save_sheet(sheet, sheet_path)

    def characters_it_cannot_draw(self, text: str, font_path: Path) -> tuple[str, ...]:
        """The characters of `text` this font file cannot draw (B05)."""
        return characters_without_glyph(text, font_path)

    def words_wider_than(
        self, text: str, font_path: Path, size: int, widest_line: int
    ) -> tuple[str, ...]:
        """The words of `text` too wide for a line at this size (B60)."""
        return words_wider_than(text, font_path, size, widest_line)

    def render(self, timeline: Timeline, frames_folder: Path, audio_path: Path) -> None:
        """Write the mixed sound to `audio_path` and the frames into `frames_folder`.

        The sound goes first: it takes a moment, and a bad sound file is found before the
        minutes of drawing.
        """
        write_mix(timeline, video_seconds(timeline), audio_path)
        self.draw_frames(timeline, frames_folder)

    def draw_frames(self, timeline: Timeline, frames_folder: Path) -> None:
        """Write `frame-000001.png`, `frame-000002.png`, ... into `frames_folder`."""
        frames_folder.mkdir(parents=True, exist_ok=True)
        for old_frame in frames_folder.glob(FRAME_FILES_GLOB):
            old_frame.unlink()  # a shorter re-render must not leave the old end behind
        drawing = _Drawing(timeline)
        for number in range(1, frame_count(timeline) + 1):
            frame = drawing.frame_at((number - 1) / timeline.fps)
            frame.save(
                frames_folder / frame_file_name(number),
                format="PNG",
                compress_level=PNG_COMPRESSION,
            )

    def make_preview_sheet(self, timeline: Timeline, sheet_path: Path) -> None:
        """One row for each scene, one still for each preview moment, drawn like a video frame.

        Only those stills are drawn, so it takes seconds even for a long video.
        """
        drawing = _Drawing(timeline)
        sheets = timeline.sheets
        stills = (
            drawing.frame_at(_moment_in(entry, moment, timeline.fps))
            for entry in timeline.entries
            for moment in sheets.preview_moments
        )
        sheet = grid_sheet(
            stills, len(sheets.preview_moments), len(timeline.entries), sheets.picture_width
        )
        _save_sheet(sheet, sheet_path)

    def make_look_sheet(self, timeline: Timeline, frames_folder: Path, sheet_path: Path) -> None:
        """Frames spread evenly over the drawn video, left to right and top to bottom."""
        sheets = timeline.sheets
        frame_files = sorted(frames_folder.glob(FRAME_FILES_GLOB))
        picked = _spread_evenly(frame_files, sheets.look_columns * sheets.look_rows)
        sheet = grid_sheet(
            _open_all(picked), sheets.look_columns, sheets.look_rows, sheets.picture_width
        )
        _save_sheet(sheet, sheet_path)


def video_seconds(timeline: Timeline) -> float:
    """Where the video ends: the end card's end, else the last scene's end."""
    if timeline.end_card is not None:
        return timeline.end_card.start + timeline.end_card.seconds
    return timeline.entries[-1].end


def _moment_in(entry: TimelineEntry, moment: float, fps: int) -> float:
    """The second of the video at `moment` (0 to 1) of the scene, a frame before its end at most."""
    last_frame_start = entry.end - 1 / fps
    return min(entry.start + moment * entry.length, last_frame_start)


def _spread_evenly(files: list[Path], wanted: int) -> list[Path]:
    """`wanted` files spread evenly over the list; all of them when there are fewer."""
    count = min(wanted, len(files))
    return [files[index * len(files) // count] for index in range(count)]


def _open_all(files: list[Path]) -> Iterator[Image.Image]:
    for file in files:
        with Image.open(file) as frame:
            yield frame.convert("RGB")


def _open_tiles(tiles: Sequence[ContactTile]) -> Iterator[tuple[Image.Image, str]]:
    for tile in tiles:
        with Image.open(tile.picture_path) as picture:
            yield picture.convert("RGB"), tile.caption


def _save_sheet(sheet: Image.Image, sheet_path: Path) -> None:
    sheet_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(sheet_path, format="PNG")


def frame_count(timeline: Timeline) -> int:
    return max(1, round(video_seconds(timeline) * timeline.fps))


class _Drawing:
    """Everything that is drawn more than once is made once here: pictures and text sprites."""

    def __init__(self, timeline: Timeline) -> None:
        self._timeline = timeline
        self._size = (timeline.width, timeline.height)
        self._pictures: dict[Path, Image.Image] = {}
        self._clip_files: dict[Path, list[Path]] = {}
        self._effects: dict[int, EffectsDrawing] = {}
        self._title = title_sprite(timeline.title.text, timeline.text_style, timeline.width)
        self._labels = {
            entry.scene_number: _sprites_of(entry, timeline) for entry in timeline.entries
        }
        self._journeys = {
            entry.scene_number: JourneyDrawing(entry.journey)
            for entry in timeline.entries
            if entry.journey is not None
        }

    def frame_at(self, seconds: float) -> Image.Image:
        """The finished frame for one moment of the video."""
        end_card = self._timeline.end_card
        if end_card is not None and seconds >= end_card.start:
            return self._still(end_card.picture_path)
        index = self._entry_index_at(seconds)
        entry = self._timeline.entries[index]
        frame = self._scene_picture(index, seconds)
        self._draw_labels(frame, entry, seconds - entry.start)
        self._draw_title(frame, seconds)
        return frame

    def _entry_index_at(self, seconds: float) -> int:
        """The last scene that has started; the first scene before anything has started."""
        started = [i for i, entry in enumerate(self._timeline.entries) if entry.start <= seconds]
        return started[-1] if started else 0

    def _picture(self, path: Path) -> Image.Image:
        if path not in self._pictures:
            self._pictures[path] = load_picture(path)
        return self._pictures[path]

    def _still(self, path: Path) -> Image.Image:
        """A full-screen picture with no camera move (the end card)."""
        return picture_on_frame(self._picture(path), self._size, FILLING_THE_FRAME)

    def _scene_picture(self, index: int, seconds: float) -> Image.Image:
        """The scene's picture or clip frame, dissolved in from the scene before."""
        entry = self._timeline.entries[index]
        into_scene = seconds - entry.start
        frame = self._moving_picture(entry, seconds)
        if index > 0 and 0 <= into_scene < entry.dissolve_seconds:
            before = self._timeline.entries[index - 1]
            last_frame = self._moving_picture(before, before.start + before.length)
            return Image.blend(last_frame, frame, into_scene / entry.dissolve_seconds)
        return frame

    def _clip_frame(self, folder: Path, frame_in_clip: int, view: CameraView) -> Image.Image:
        """The clip frame for a frame number in the scene: forward, again and again (B42).

        Clip frames are read when they are drawn and not kept, because a clip holds many
        full-size frames.
        """
        if folder not in self._clip_files:
            self._clip_files[folder] = sorted(folder.glob(CLIP_FRAMES_GLOB))
        files = self._clip_files[folder]
        picture = load_picture(files[looped(frame_in_clip, len(files))])
        return picture_on_frame(picture, self._size, view)

    def _moving_picture(self, entry: TimelineEntry, seconds: float) -> Image.Image:
        """The scene's picture or clip frame at a video moment, with the scene's camera."""
        into_scene = seconds - entry.start
        view = entry.camera.view_at(into_scene)
        if entry.clip_folder is None:
            frame = picture_on_frame(self._painting(entry, into_scene), self._size, view)
            if entry.scene_number in self._journeys:
                self._journeys[entry.scene_number].draw_on(frame, into_scene)
            return frame
        # Whole frame numbers, so each video frame moves the clip on by exactly one frame,
        # and the scene opens on clip frame 0 even when it starts between two video frames.
        fps = self._timeline.fps
        frame_in_clip = first_video_frame_of(seconds, fps) - first_video_frame_of(entry.start, fps)
        return self._clip_frame(entry.clip_folder, frame_in_clip, view)

    def _painting(self, entry: TimelineEntry, into_scene: float) -> Image.Image:
        """The painting the scene holds now, with its effects drawn on it when it has any.

        Only a scene that changes in steps holds more than one (README 132, 134).
        """
        painting = self._picture(entry.picture_at(into_scene))
        if entry.effects is None:
            return painting
        number = entry.scene_number
        if number not in self._effects:
            self._effects[number] = EffectsDrawing(entry.effects, painting, self._size)
        return self._effects[number].picture_at(into_scene)

    def _draw_labels(self, frame: Image.Image, entry: TimelineEntry, into_scene: float) -> None:
        """Labels show from their start until the scene ends, fading out over its last seconds."""
        for label, sprite in self._labels[entry.scene_number]:
            if into_scene >= label.start:
                opacity = _opacity(entry.length - into_scene, label.fade_out_seconds)
                _paste(frame, sprite, opacity)

    def _draw_title(self, frame: Image.Image, seconds: float) -> None:
        title = self._timeline.title
        if seconds < title.seconds:
            _paste(frame, self._title, _opacity(title.seconds - seconds, title.fade_out_seconds))


def _sprites_of(entry: TimelineEntry, timeline: Timeline) -> list[tuple[Label, Sprite]]:
    """Each label with its drawn pill: the stacked ones, then the names below their stops."""
    style, width = timeline.text_style, timeline.width
    stacked = [label for label in entry.labels if label.under is None]
    pills = label_sprites(tuple(label.text for label in stacked), style, width)
    names = [
        (label, name_sprite(label.text, label.under, style, width))
        for label in entry.labels
        if label.under is not None
    ]
    return [*zip(stacked, pills, strict=True), *names]


def first_video_frame_of(start: float, fps: int) -> int:
    """The number of the first video frame whose time is at or after `start` seconds.

    It is the same test as `_entry_index_at` ("the scene has started": start <= time), except
    for a tiny allowance that keeps 1.05 s at 20 fps (21.000000000000004) at frame 21. Used for
    both a scene's start and a moment inside it, so the difference is never negative.
    """
    return math.ceil(start * fps - 1e-6)


def _opacity(seconds_left: float, fade_out_seconds: float) -> float:
    """1 until the last `fade_out_seconds`, then a straight line down to 0 at the end (B53)."""
    if fade_out_seconds <= 0 or seconds_left >= fade_out_seconds:
        return 1
    return max(seconds_left, 0) / fade_out_seconds


def _paste(frame: Image.Image, sprite: Sprite, opacity: float) -> None:
    if opacity <= 0:
        return
    picture = sprite.faded(opacity)
    frame.paste(picture, (sprite.left, sprite.top), picture)
