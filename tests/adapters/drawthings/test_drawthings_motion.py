"""The Draw Things motion maker against a small local server that plays Wan (no real app).

The played clip is small and made of noise, so optical flow finds its motion quickly; the
tests check what the adapter promises about the frames it writes, not what Wan would draw.
"""

import base64
import itertools
import json
import socket
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import pytest
from played_drawthings import EMPTY_REPLY, Dropped, PlayedDrawThings, Reply

from reelfactory.adapters.drawthings import DrawThingsMotionGenerator
from reelfactory.adapters.drawthings.flow import motion_weights
from reelfactory.domain.errors import TemporaryError, ToolNotReadyError, UnknownError
from reelfactory.domain.project_layout import clip_frame_file_name

SIZE = (128, 256)  # the clip frames, and Wan's frames in these tests: width, height
FRAMES = 6
GROUND_LINE = 0.75
FULL_MOTION_AT = 0.25
WEIGHT_BLUR_REACH = 30  # pixels around the ramp's ends that the soft edge touches


def painted_still() -> np.ndarray:
    """A sharp picture: smoothed grey noise with strong contrast, so its edges are fine and many."""
    grey_noise = np.random.default_rng(1).random((SIZE[1], SIZE[0])).astype(np.float32)
    noise = np.stack([grey_noise] * 3, axis=-1)  # no colour noise, which JPEG would smear
    soft = cv2.GaussianBlur(noise, (0, 0), 1.2)
    stretched = (soft - soft.min()) / (soft.max() - soft.min())
    return (stretched * 255).astype(np.uint8)


def wan_frames() -> list[np.ndarray]:
    """Soft frames whose texture slides one more pixel to the right in each frame."""
    base = cv2.GaussianBlur(painted_still(), (0, 0), 3)
    return [np.roll(base, shift, axis=1) for shift in range(FRAMES)]


def reply_of(frames: list[np.ndarray]) -> bytes:
    encoded = [
        base64.b64encode(cv2.imencode(".png", frame)[1].tobytes()).decode() for frame in frames
    ]
    return json.dumps({"images": encoded}).encode()


def sharpness(picture: np.ndarray) -> float:
    """Variance of the Laplacian: high for fine detail, low for a blur."""
    grey = cv2.cvtColor(picture, cv2.COLOR_BGR2GRAY)
    return float(cv2.Laplacian(grey, cv2.CV_64F).var())


def mover(url: str, waits: list[float] | None = None, **options: Any) -> DrawThingsMotionGenerator:
    settings: dict[str, Any] = {
        "width": SIZE[0],
        "height": SIZE[1],
        "wan_width": SIZE[0],
        "wan_height": SIZE[1],
        "frames": FRAMES,
        "target_pixels": 6,
        "ground_line": GROUND_LINE,
        "full_motion_at": FULL_MOTION_AT,
    }
    settings.update(options)
    sleeps = [] if waits is None else waits
    return DrawThingsMotionGenerator(url=url, sleep=sleeps.append, **settings)


@pytest.fixture
def drawthings() -> Iterator[PlayedDrawThings]:
    server = PlayedDrawThings()
    yield server
    server.stop()


@pytest.fixture
def still_file(tmp_path: Path) -> Path:
    path = tmp_path / "still.png"
    cv2.imwrite(str(path), painted_still())
    return path


def read_picture(path: Path) -> np.ndarray:
    picture = cv2.imread(str(path))
    assert picture is not None, f"{path} is not a readable picture"
    return picture


def written_frames(folder: Path) -> list[np.ndarray]:
    return [read_picture(file) for file in sorted(folder.glob("*.jpg"))]


def test_a_clip_is_written_as_numbered_frames_at_the_video_size(
    drawthings: PlayedDrawThings, still_file: Path, tmp_path: Path
) -> None:
    drawthings.replies = [reply_of(wan_frames())]
    output = tmp_path / "clips" / "scene-1"

    assert mover(drawthings.url).animate(still_file, "leaves sway", output) is True

    names = [file.name for file in sorted(output.glob("*"))]
    assert names == [clip_frame_file_name(number) for number in range(FRAMES)]
    assert all(frame.shape[:2] == (SIZE[1], SIZE[0]) for frame in written_frames(output))


def top_shift(folder: Path, scale: int) -> float:
    """How far the top rows of the last frame moved sideways from the first, in pixels."""
    rows = 32 * scale
    first, *_, last = written_frames(folder)
    top = [
        cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)[:rows].astype(np.float32) for frame in (first, last)
    ]
    window = cv2.createHanningWindow((SIZE[0] * scale, rows), cv2.CV_32F)  # steadies the edges
    (move_x, _), _ = cv2.phaseCorrelate(top[0], top[1], window)
    return abs(float(move_x))


def test_wans_motion_is_scaled_up_to_the_video_size(
    drawthings: PlayedDrawThings, still_file: Path, tmp_path: Path
) -> None:
    """Wan's frames are small: a video twice as big shows twice the movement."""
    drawthings.replies = [reply_of(wan_frames())] * 2
    options: dict[str, Any] = {
        "target_pixels": 0.01
    }  # so the gain stays 1 and only the scaling differs
    mover(drawthings.url, **options).animate(still_file, "leaves sway", tmp_path / "small")
    twice = {"width": SIZE[0] * 2, "height": SIZE[1] * 2, **options}
    mover(drawthings.url, **twice).animate(still_file, "leaves sway", tmp_path / "big")

    small = top_shift(tmp_path / "small", scale=1)
    big = top_shift(tmp_path / "big", scale=2)
    assert small > 1
    assert big == pytest.approx(2 * small, rel=0.25)


def test_a_wide_picture_is_cut_at_the_sides_not_squashed(
    drawthings: PlayedDrawThings, tmp_path: Path
) -> None:
    square = cv2.resize(painted_still(), (SIZE[1], SIZE[1]))  # twice as wide as the video wants
    square_file = tmp_path / "square.png"
    cv2.imwrite(str(square_file), square)
    drawthings.replies = [reply_of(wan_frames())]
    output = tmp_path / "clip"

    mover(drawthings.url).animate(square_file, "leaves sway", output)

    first = written_frames(output)[0].astype(int)
    left = (SIZE[1] - SIZE[0]) // 2
    centre = square[:, left : left + SIZE[0]].astype(int)
    squashed = cv2.resize(square, SIZE).astype(int)
    assert np.abs(first - centre).mean() < 4
    assert np.abs(first - squashed).mean() > 20


def test_a_tall_picture_is_cut_at_the_top_and_bottom(
    drawthings: PlayedDrawThings, tmp_path: Path
) -> None:
    tall = cv2.resize(painted_still(), (SIZE[0], SIZE[1] * 2))  # twice as tall as the video wants
    tall_file = tmp_path / "tall.png"
    cv2.imwrite(str(tall_file), tall)
    drawthings.replies = [reply_of(wan_frames())]
    output = tmp_path / "clip"

    mover(drawthings.url).animate(tall_file, "leaves sway", output)

    first = written_frames(output)[0].astype(int)
    top = SIZE[1] // 2
    centre = tall[top : top + SIZE[1]].astype(int)
    assert np.abs(first - centre).mean() < 4


def test_a_picture_that_cannot_be_read_is_an_unknown_error(
    drawthings: PlayedDrawThings, tmp_path: Path
) -> None:
    broken = tmp_path / "broken.png"
    broken.write_bytes(b"not a picture")

    with pytest.raises(UnknownError, match=r"broken\.png"):
        mover(drawthings.url).animate(broken, "leaves sway", tmp_path / "clip")
    assert drawthings.requests == []


def test_b40_the_frames_keep_the_stills_sharpness_where_wans_own_frames_are_soft(
    drawthings: PlayedDrawThings, still_file: Path, tmp_path: Path
) -> None:
    drawthings.replies = [reply_of(wan_frames())]
    output = tmp_path / "clip"

    mover(drawthings.url).animate(still_file, "leaves sway", output)

    still = read_picture(still_file)
    for frame in written_frames(output):
        assert sharpness(frame) > 0.7 * sharpness(still)
    assert sharpness(wan_frames()[-1]) < 0.1 * sharpness(still)


def test_b40_frame_0_is_the_still_up_to_jpeg_loss(
    drawthings: PlayedDrawThings, still_file: Path, tmp_path: Path
) -> None:
    drawthings.replies = [reply_of(wan_frames())]
    output = tmp_path / "clip"

    mover(drawthings.url).animate(still_file, "leaves sway", output)

    still = read_picture(still_file)
    difference = np.abs(written_frames(output)[0].astype(int) - still.astype(int))
    assert difference.mean() < 4


def test_b41_the_ground_stays_fixed_and_motion_grows_towards_the_top(
    drawthings: PlayedDrawThings, still_file: Path, tmp_path: Path
) -> None:
    drawthings.replies = [reply_of(wan_frames())]
    output = tmp_path / "clip"

    mover(drawthings.url).animate(still_file, "leaves sway", output)

    first, *_, last = written_frames(output)
    change = np.abs(last.astype(int) - first.astype(int)).mean(axis=(1, 2))  # per row
    ground = int(GROUND_LINE * SIZE[1]) + WEIGHT_BLUR_REACH
    full = int(FULL_MOTION_AT * SIZE[1]) - WEIGHT_BLUR_REACH
    middle = (int(GROUND_LINE * SIZE[1]) + int(FULL_MOTION_AT * SIZE[1])) // 2
    assert change[ground:].max() < 3  # JPEG noise only
    assert change[:full].mean() > 2 * change[ground:].mean() + 5
    assert change[middle - 10 : middle + 10].mean() < change[:full].mean()


def test_b41_the_ramp_is_zero_at_the_ground_line_and_full_above_the_full_motion_line() -> None:
    weights = motion_weights(SIZE[0], SIZE[1], GROUND_LINE, FULL_MOTION_AT)

    assert weights[SIZE[1] - 1, 0] == pytest.approx(0, abs=0.01)
    assert weights[0, 0] == pytest.approx(1, abs=0.01)
    column = weights[:, 0]
    assert all(upper >= lower for upper, lower in itertools.pairwise(column))
    halfway = round((GROUND_LINE + FULL_MOTION_AT) / 2 * SIZE[1])
    assert weights[halfway, 0] == pytest.approx(0.5, abs=0.05)  # a ramp, not a hard step


def test_the_frames_of_an_earlier_clip_are_removed(
    drawthings: PlayedDrawThings, still_file: Path, tmp_path: Path
) -> None:
    drawthings.replies = [reply_of(wan_frames())]
    output = tmp_path / "clip"
    output.mkdir()
    stray = output / clip_frame_file_name(99)
    stray.write_bytes(b"old")

    mover(drawthings.url).animate(still_file, "leaves sway", output)

    assert not stray.exists()


@pytest.mark.parametrize(
    "nothing",
    [
        EMPTY_REPLY,
        reply_of(wan_frames()[:1]),
        (500, b""),
        Dropped(),
        json.dumps({"images": [base64.b64encode(b"not a picture").decode()] * 3}).encode(),
        json.dumps({"images": ["", ""]}).encode(),
    ],
    ids=["empty", "one-frame", "server-error", "dropped", "garbage", "empty-strings"],
)
def test_nothing_from_wan_gives_false_after_the_tries_and_leaves_the_folder_alone(
    drawthings: PlayedDrawThings, still_file: Path, tmp_path: Path, nothing: Reply
) -> None:
    drawthings.replies = [nothing] * 2
    waits: list[float] = []
    output = tmp_path / "clip"

    result = mover(drawthings.url, waits).animate(still_file, "leaves sway", output)

    assert result is False
    assert len(drawthings.requests) == 2
    assert waits == [30]
    assert not output.exists()


def test_one_empty_reply_then_a_clip_gives_true(
    drawthings: PlayedDrawThings, still_file: Path, tmp_path: Path
) -> None:
    drawthings.replies = [EMPTY_REPLY, reply_of(wan_frames())]

    assert mover(drawthings.url).animate(still_file, "leaves sway", tmp_path / "clip") is True


def test_every_setting_is_sent_with_the_style_after_the_description(
    drawthings: PlayedDrawThings, still_file: Path, tmp_path: Path
) -> None:
    drawthings.replies = [reply_of(wan_frames())]
    generator = mover(drawthings.url, style="soft paint", avoid="people")

    generator.animate(still_file, "leaves sway", tmp_path / "clip")

    sent = drawthings.requests[0]
    assert sent["prompt"] == "leaves sway soft paint"
    assert sent["negative_prompt"] == "people"
    assert sent["model"] == "wan_v2.2_5b_ti2v_q8p.ckpt"
    assert sent["num_frames"] == FRAMES
    assert (sent["width"], sent["height"]) == SIZE
    assert sent["seed"] == 4242
    first_frame = sent["init_images"]
    assert isinstance(first_frame, list)
    assert len(first_frame) == 1


def test_no_style_and_no_words_to_avoid_are_sent_by_default(
    drawthings: PlayedDrawThings, still_file: Path, tmp_path: Path
) -> None:
    drawthings.replies = [reply_of(wan_frames())]

    mover(drawthings.url).animate(still_file, "leaves sway", tmp_path / "clip")

    assert drawthings.requests[0]["prompt"] == "leaves sway"
    assert drawthings.requests[0]["negative_prompt"] == ""


def test_a_refused_request_is_not_ready_with_the_servers_words_and_is_not_retried(
    drawthings: PlayedDrawThings, still_file: Path, tmp_path: Path
) -> None:
    drawthings.replies = [(422, json.dumps({"detail": "model not found"}).encode())]
    waits: list[float] = []

    with pytest.raises(ToolNotReadyError) as refused:
        mover(drawthings.url, waits).animate(still_file, "leaves sway", tmp_path / "clip")

    assert "HTTP 422" in str(refused.value)
    assert "model not found" in str(refused.value)
    assert "Wan model" in refused.value.fix_hint
    assert len(drawthings.requests) == 1
    assert waits == []


def test_a_server_that_is_not_running_is_not_ready_not_nothing(
    still_file: Path, tmp_path: Path
) -> None:
    gone = mover("http://127.0.0.1:1")

    with pytest.raises(ToolNotReadyError) as from_animate:
        gone.animate(still_file, "leaves sway", tmp_path / "clip")
    with pytest.raises(ToolNotReadyError) as from_check:
        gone.check_ready()
    assert "API server" in from_animate.value.fix_hint
    assert "http://127.0.0.1:1" in from_check.value.fix_hint


def test_a_clip_that_does_not_finish_in_time_is_a_temporary_error(
    still_file: Path, tmp_path: Path
) -> None:
    with socket.socket() as silent:  # accepts the call and never answers
        silent.bind(("127.0.0.1", 0))
        silent.listen()
        url = f"http://127.0.0.1:{silent.getsockname()[1]}"

        with pytest.raises(TemporaryError, match="did not finish"):
            mover(url, timeout_seconds=0.3).animate(still_file, "leaves sway", tmp_path / "clip")


def test_readiness_passes_when_the_server_answers(drawthings: PlayedDrawThings) -> None:
    mover(drawthings.url).check_ready()


@pytest.mark.parametrize(
    "option",
    [
        {"url": "localhost"},
        {"model": " "},
        {"style": 3},
        {"frames": 1},
        {"frames": True},
        {"wan_width": 500},
        {"seed": 1.5},
        {"jpeg_quality": 101},
        {"strength": 0},
        {"max_gain": 0.5},
        {"target_pixels": 0},
        {"timeout_seconds": 0},
        {"tries": 0},
        {"ground_line": 1.5},
        {"full_motion_at": 0.9},
        {"ground_line": "low"},
    ],
)
def test_a_wrong_option_value_is_refused(option: dict[str, Any]) -> None:
    with pytest.raises(ValueError, match=next(iter(option))):
        DrawThingsMotionGenerator(**option)
