"""The Draw Things motion maker: Wan 2.2 makes the motion, optical flow bends the sharp picture.

Wan runs in the Draw Things app and is asked through its local API server, as the painter is
(decision 88). Wan's own frames are small and soft, so only their motion is used: `flow.py`
bends the original picture by it (B40) and keeps the picture fixed at its ground (B41).

The picture is read once and cut to the video's shape from its centre, as the renderer does;
that is the still the frames are made from. A smaller copy of it is Wan's first frame. Unlike
the painter, a request that times out is a TemporaryError, not "made nothing": a clip takes
minutes, so the manager decides whether to wait and ask again. A still that cannot be read is an
UnknownError naming the file, since the pictures station already accepted it.

The profile's options (all optional, the defaults are the coffee page's):
- `url`: where Draw Things listens.
- `width`, `height`: the size of the clip frames, which is the video's size.
- `model`, `wan_width`, `wan_height`, `frames`, `steps`, `guidance`, `shift`, `sampler`,
  `strength`, `seed`: how Wan makes its clip. Wan works small (the sides are multiples of 64),
  and `strength` is how far it may depart from the picture.
- `style`, `avoid`: Wan's own words, set in the profile like its model name. The prompt is the
  scene's motion description and the style joined with a space (a join that suits any
  language); `avoid` is the negative prompt. The brief's `Motion` line stays the content.
- `target_pixels`, `max_gain`: Wan's motion varies, so it is scaled until the biggest
  movement is about `target_pixels` of the frame, but by no more than `max_gain` times.
- `ground_line`, `full_motion_at`: shares of the height, counted from the top. Nothing moves
  at or below the ground line; motion grows to full at `full_motion_at` and above it. (The
  default 0.4 is the number coffee called `ANCHOR`, but there it was a place counted differently;
  here it is a position from the top.)
- `jpeg_quality`: the quality of the saved frames, 1 to 100.
- `tries`, `wait_seconds`: when the app gives nothing, ask this many times in all, this many
  seconds apart.
- `timeout_seconds`: how long to wait for one Wan clip, which takes minutes.
- `ready_timeout_seconds`: how long the readiness check waits.
"""

import base64
import binascii
import http.client
import json
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from pathlib import Path

import cv2
import numpy as np

from reelfactory.adapters.drawthings.app import (
    check_the_app_answers,
    is_number,
    require_a_size_the_app_accepts,
    server_words,
    turn_on_the_api,
)
from reelfactory.adapters.drawthings.flow import Picture, Strength, bend_the_still, motion_weights
from reelfactory.domain.errors import TemporaryError, ToolNotReadyError, UnknownError
from reelfactory.domain.project_layout import CLIP_FRAMES_GLOB, clip_frame_file_name

CHECK_THE_OPTIONS = (
    "check the motion generator options in the profile; download the Wan model in Draw Things"
)


class DrawThingsMotionGenerator:
    """Makes a clip of a picture moving, with Wan in Draw Things."""

    def __init__(
        self,
        url: str = "http://127.0.0.1:7860",
        width: int = 1080,
        height: int = 1920,
        model: str = "wan_v2.2_5b_ti2v_q8p.ckpt",
        wan_width: int = 512,
        wan_height: int = 896,
        frames: int = 121,
        steps: int = 20,
        guidance: float = 5,
        shift: float = 5,
        sampler: str = "UniPC Trailing",
        strength: float = 0.62,
        seed: int = 4242,
        style: str = "",
        avoid: str = "",
        target_pixels: float = 14,
        max_gain: float = 3,
        ground_line: float = 0.88,
        full_motion_at: float = 0.4,
        jpeg_quality: int = 93,
        tries: int = 2,
        wait_seconds: float = 30,
        timeout_seconds: float = 1800,
        ready_timeout_seconds: float = 10,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        """`sleep` is only for tests, so the wait between tries need not really happen."""
        for option, text in (("url", url), ("model", model), ("sampler", sampler)):
            if not isinstance(text, str) or not text.strip():
                raise ValueError(f"option '{option}' must be text that is not empty")
        for option, text in (("style", style), ("avoid", avoid)):
            if not isinstance(text, str):
                raise ValueError(f"option '{option}' must be text")
        if not url.startswith(("http://", "https://")):
            raise ValueError("option 'url' must start with http:// or https://")
        for option, whole in (
            ("width", width),
            ("height", height),
            ("wan_width", wan_width),
            ("wan_height", wan_height),
            ("frames", frames),
            ("steps", steps),
            ("tries", tries),
        ):
            if not isinstance(whole, int) or isinstance(whole, bool) or whole < 1:
                raise ValueError(f"option '{option}' must be a whole number, 1 or more")
        if frames < 2:
            raise ValueError("option 'frames' must be 2 or more, for a clip that moves")
        for option, side in (("wan_width", wan_width), ("wan_height", wan_height)):
            require_a_size_the_app_accepts(option, side)
        if not isinstance(seed, int) or isinstance(seed, bool):
            raise ValueError("option 'seed' must be a whole number")
        if not isinstance(jpeg_quality, int) or isinstance(jpeg_quality, bool):
            raise ValueError("option 'jpeg_quality' must be a whole number from 1 to 100")
        if not 1 <= jpeg_quality <= 100:
            raise ValueError("option 'jpeg_quality' must be a whole number from 1 to 100")
        for option, number in (
            ("guidance", guidance),
            ("shift", shift),
            ("target_pixels", target_pixels),
            ("timeout_seconds", timeout_seconds),
            ("ready_timeout_seconds", ready_timeout_seconds),
        ):
            if not is_number(number) or number <= 0:
                raise ValueError(f"option '{option}' must be a number above zero")
        if not is_number(max_gain) or max_gain < 1:
            raise ValueError("option 'max_gain' must be a number, 1 or more")
        if not is_number(strength) or not 0 < strength <= 1:
            raise ValueError("option 'strength' must be a number above 0, up to 1")
        if not is_number(wait_seconds) or wait_seconds < 0:
            raise ValueError("option 'wait_seconds' must be a number, 0 or more")
        if not (is_number(ground_line) and is_number(full_motion_at)):
            raise ValueError("options 'ground_line' and 'full_motion_at' must be numbers")
        if not 0 <= full_motion_at < ground_line <= 1:
            raise ValueError(
                "options 'full_motion_at' and 'ground_line' must satisfy "
                "0 <= full_motion_at < ground_line <= 1"
            )
        self._url = url.rstrip("/")
        self._size = (width, height)
        self._wan_size = (wan_width, wan_height)
        self._wan_settings = {
            "model": model,
            "width": wan_width,
            "height": wan_height,
            "num_frames": frames,
            "steps": steps,
            "guidance_scale": guidance,
            "shift": shift,
            "sampler": sampler,
            "strength": strength,
            "seed": seed,
        }
        self._style = style
        self._avoid = avoid
        self._strength = Strength(target_pixels, max_gain)
        self._ground_line = ground_line
        self._full_motion_at = full_motion_at
        self._jpeg_quality = jpeg_quality
        self._tries = tries
        self._wait_seconds = wait_seconds
        self._timeout_seconds = timeout_seconds
        self._ready_timeout_seconds = ready_timeout_seconds
        self._sleep = sleep

    def animate(self, picture_path: Path, motion_description: str, output_folder: Path) -> bool:
        """Make the clip and write its frames; False when Wan gave nothing in every try.

        Raises ToolNotReadyError when Draw Things is not running or refuses the request, and
        TemporaryError when Wan does not finish in time (the manager waits and retries).
        """
        still = _read_still(picture_path, self._size)
        body = self._request_body(still, motion_description)
        for attempt in range(1, self._tries + 1):
            wan_frames = self._ask_once(body)
            if wan_frames is not None:
                self._write_clip(still, wan_frames, output_folder)
                return True
            if attempt < self._tries:
                self._sleep(self._wait_seconds)
        return False

    def check_ready(self) -> None:
        """Check the API server answers; a missing Wan model shows only at the first clip."""
        check_the_app_answers(self._url, self._ready_timeout_seconds)

    def release(self) -> None:
        """Does nothing: Draw Things has no call to unload its model; the app manages its memory."""

    def _request_body(self, still: Picture, motion_description: str) -> dict[str, object]:
        """Every setting, each time, and the still at Wan's size as the first frame."""
        small = cv2.resize(still, self._wan_size, interpolation=cv2.INTER_AREA)
        small_png = cv2.imencode(".png", small)[1].tobytes()
        return {
            **self._wan_settings,
            "prompt": f"{motion_description} {self._style}".strip(),
            "negative_prompt": self._avoid,  # always sent, else the app's leftover one applies
            "init_images": [base64.b64encode(small_png).decode()],
        }

    def _ask_once(self, body: dict[str, object]) -> list[Picture] | None:
        """One request. Wan's frames, or None when the app gave nothing usable.

        A server error, a dropped connection and an empty or broken reply mean "gave nothing".
        A refused request (4xx, such as a missing Wan model) and a server that is not there at
        all raise ToolNotReadyError. A clip that does not finish in time is a TemporaryError:
        the manager decides whether to wait.
        """
        request = urllib.request.Request(
            self._url + "/sdapi/v1/img2img",
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=self._timeout_seconds) as response:
                return _frames_in(response.read())
        except urllib.error.HTTPError as error:
            if 400 <= error.code < 500:
                raise ToolNotReadyError(
                    f"Draw Things refused the request (HTTP {error.code}): {server_words(error)}",
                    CHECK_THE_OPTIONS,
                ) from error
            return None
        except TimeoutError as error:
            raise self._too_slow() from error
        except ConnectionError, http.client.HTTPException:
            return None
        except urllib.error.URLError as error:
            if isinstance(error.reason, TimeoutError):
                raise self._too_slow() from error
            raise ToolNotReadyError(
                f"Draw Things is not running at {self._url}", turn_on_the_api(self._url)
            ) from error

    def _too_slow(self) -> TemporaryError:
        return TemporaryError(f"Wan did not finish in {self._timeout_seconds:g} seconds")

    def _write_clip(self, still: Picture, wan_frames: list[Picture], output_folder: Path) -> None:
        """Replace the folder's frames with the still bent by Wan's motion."""
        output_folder.mkdir(parents=True, exist_ok=True)
        for old_frame in output_folder.glob(CLIP_FRAMES_GLOB):
            old_frame.unlink()  # a remake must not keep frames of the clip before
        width, height = self._size
        weights = motion_weights(width, height, self._ground_line, self._full_motion_at)
        bent_frames = bend_the_still(still, wan_frames, weights, self._strength)
        for number, frame in enumerate(bent_frames):
            path = output_folder / clip_frame_file_name(number)
            cv2.imwrite(str(path), frame, [cv2.IMWRITE_JPEG_QUALITY, self._jpeg_quality])


def _read_still(path: Path, size: tuple[int, int]) -> Picture:
    """The picture cut from its centre to the video's shape, at the video's size.

    This is what the renderer does with a picture of another shape, so the clip matches it.
    A file that cannot be read is an UnknownError: the pictures station already accepted it.
    """
    picture = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if picture is None:
        raise UnknownError(f"{path} is not a picture that can be read")
    width, height = size
    picture_height, picture_width = picture.shape[:2]
    # Compare with whole-number products, so no rounding decides which side is cut.
    if picture_width * height > picture_height * width:  # too wide: cut the sides
        kept_width = picture_height * width // height
        left = (picture_width - kept_width) // 2
        picture = picture[:, left : left + kept_width]
    else:  # too tall, or the right shape: cut the top and bottom
        kept_height = picture_width * height // width
        top = (picture_height - kept_height) // 2
        picture = picture[top : top + kept_height, :]
    return cv2.resize(picture, size, interpolation=cv2.INTER_AREA)


def _frames_in(reply: bytes) -> list[Picture] | None:
    """Wan's frames from the reply, or None when it holds fewer than two usable ones."""
    try:
        encoded = json.loads(reply)["images"]
        frames = [_decode(text) for text in encoded]
    except json.JSONDecodeError, KeyError, TypeError, binascii.Error:
        return None
    if len(frames) < 2 or any(frame is None for frame in frames):
        return None
    return [frame for frame in frames if frame is not None]


def _decode(text: str) -> Picture | None:
    """One frame from its base64 text, None when it is empty or not a picture."""
    raw = base64.b64decode(text)
    if not raw:
        return None  # OpenCV raises, rather than answers None, for no bytes at all
    return cv2.imdecode(np.frombuffer(raw, dtype=np.uint8), cv2.IMREAD_COLOR)
