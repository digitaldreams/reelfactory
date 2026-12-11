"""The Draw Things painter: makes a picture through the app's local API server.

Draw Things runs as its own app, so no painting library is an engine dependency. It speaks
HTTP, and Python's built-in web client is enough for that (decision 47).

Every setting goes with every request, so settings left over in the app never apply (decision 73).

The profile's options (all optional, the defaults are the coffee page's):
- `url`: where Draw Things listens.
- `width`, `height`: the picture size in pixels (B10).
- `model`, `steps`, `guidance`, `sampler`: how the picture is painted.
- `tries`, `wait_seconds`: when the app gives nothing, ask this many times in all, this many
  seconds apart (B19).
- `largest_blank_strip`: the widest blank edge strip to cut off, as a share of a side (B18).
- `timeout_seconds`: how long to wait for one picture.
- `ready_timeout_seconds`: how long the readiness check waits.
"""

import base64
import binascii
import contextlib
import http.client
import io
import json
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from pathlib import Path

from PIL import Image

from reelfactory.adapters.drawthings.trim import trim_blank_edges
from reelfactory.domain.errors import ToolNotReadyError

# Draw Things rounds each side of a picture to a multiple of 64 (864 became 832), so only such
# sizes are accepted: the file then has exactly the size the profile asked for (B10). The app
# also refuses a side outside 128 to 8192 (HTTP 422).
SIZE_STEP = 64
SMALLEST_SIDE = 128
LARGEST_SIDE = 8192

CHECK_THE_OPTIONS = "check the image generator options in the profile (model, sampler, size)"
LONGEST_SERVER_TEXT = 200  # characters of the server's own words kept in an error message


def _turn_on_the_api(url: str) -> str:
    """The fix when Draw Things does not answer; the API server can speak HTTP or gRPC."""
    return f"open Draw Things and turn on its API server, with the HTTP protocol, at {url}"


def _is_number(value: object) -> bool:
    """A real number; Python counts True and False as numbers, but a profile means no such thing."""
    return isinstance(value, int | float) and not isinstance(value, bool)


def _require_a_size_the_app_accepts(option: str, side: int) -> None:
    """Refuse a side Draw Things would refuse or round, and say which size to use instead."""
    if side < SMALLEST_SIDE:
        raise ValueError(
            f"{option} {side} is too small: Draw Things needs {SMALLEST_SIDE} to {LARGEST_SIDE} "
            f"(try {SMALLEST_SIDE})"
        )
    if side > LARGEST_SIDE:
        raise ValueError(
            f"{option} {side} is too large: Draw Things needs {SMALLEST_SIDE} to {LARGEST_SIDE} "
            f"(try {LARGEST_SIDE})"
        )
    if side % SIZE_STEP != 0:
        below = side // SIZE_STEP * SIZE_STEP
        raise ValueError(
            f"{option} {side} must be a multiple of {SIZE_STEP}, because Draw Things rounds "
            f"the sides to multiples of {SIZE_STEP} (try {below} or {below + SIZE_STEP})"
        )


class DrawThingsImageGenerator:
    """Paints pictures with Draw Things."""

    def __init__(
        self,
        url: str = "http://127.0.0.1:7860",
        width: int = 896,
        height: int = 1600,
        model: str = "flux_3_klein_i4x.ckpt",
        steps: int = 16,
        guidance: float = 1,
        sampler: str = "DDIM Trailing",
        tries: int = 3,
        wait_seconds: float = 30,
        largest_blank_strip: float = 0.08,
        timeout_seconds: float = 1200,
        ready_timeout_seconds: float = 10,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        """`sleep` is only for tests, so the waits between tries need not really happen."""
        for option, text in (("url", url), ("model", model), ("sampler", sampler)):
            if not isinstance(text, str) or not text.strip():
                raise ValueError(f"option '{option}' must be text that is not empty")
        if not url.startswith(("http://", "https://")):
            raise ValueError("option 'url' must start with http:// or https://")
        for option, whole in (
            ("width", width),
            ("height", height),
            ("steps", steps),
            ("tries", tries),
        ):
            if not isinstance(whole, int) or isinstance(whole, bool) or whole < 1:
                raise ValueError(f"option '{option}' must be a whole number, 1 or more")
        for option, side in (("width", width), ("height", height)):
            _require_a_size_the_app_accepts(option, side)
        for option, seconds in (
            ("timeout_seconds", timeout_seconds),
            ("ready_timeout_seconds", ready_timeout_seconds),
        ):
            if not _is_number(seconds) or seconds <= 0:
                raise ValueError(f"option '{option}' must be a number above zero")
        if not _is_number(wait_seconds) or wait_seconds < 0:
            raise ValueError("option 'wait_seconds' must be a number, 0 or more")
        if not _is_number(guidance) or guidance <= 0:
            raise ValueError("option 'guidance' must be a number above zero")
        if not _is_number(largest_blank_strip) or not 0 <= largest_blank_strip < 0.5:
            raise ValueError("option 'largest_blank_strip' must be a number from 0 up to 0.5")
        self._url = url.rstrip("/")
        self._width = width
        self._height = height
        self._model = model
        self._steps = steps
        self._guidance = guidance
        self._sampler = sampler
        self._tries = tries
        self._wait_seconds = wait_seconds
        self._largest_blank_strip = largest_blank_strip
        self._timeout_seconds = timeout_seconds
        self._ready_timeout_seconds = ready_timeout_seconds
        self._sleep = sleep

    def generate(self, description: str, style_prompt: str, output_path: Path) -> bool:
        """Paint the picture, trim its blank edges and save it as a PNG.

        Returns False when the app gave nothing in every try (B19). Raises ToolNotReadyError
        when Draw Things is not running at all: waiting 30 seconds would not start it.
        """
        body = self._request_body(f"{style_prompt} {description}".strip())
        for attempt in range(1, self._tries + 1):
            picture = self._ask_once(body)
            if picture is not None:
                trimmed = trim_blank_edges(picture, self._largest_blank_strip)
                output_path.parent.mkdir(parents=True, exist_ok=True)
                trimmed.save(output_path, format="PNG")
                return True
            if attempt < self._tries:
                self._sleep(self._wait_seconds)
        return False

    def check_ready(self) -> None:
        """Check the API server answers, by reading its options; no model loads (decision 48).

        Draw Things lists no models, so a wrong model name shows only at the first picture.
        """
        request = urllib.request.Request(self._url + "/sdapi/v1/options")
        try:
            with urllib.request.urlopen(request, timeout=self._ready_timeout_seconds):
                return
        except (
            urllib.error.URLError,
            TimeoutError,
            ConnectionError,
            http.client.HTTPException,
        ) as error:
            raise ToolNotReadyError(
                f"Draw Things does not answer at {self._url}", _turn_on_the_api(self._url)
            ) from error

    def release(self) -> None:
        """Does nothing: Draw Things has no call to unload its model; the app manages its memory."""

    def _request_body(self, prompt: str) -> dict[str, object]:
        """Every setting, each time. Seed -1 lets Draw Things pick a random one."""
        return {
            "prompt": prompt,
            "negative_prompt": "",  # else the app's own leftover negative prompt would apply
            "width": self._width,
            "height": self._height,
            "seed": -1,
            "model": self._model,
            "steps": self._steps,
            "guidance_scale": self._guidance,
            "sampler": self._sampler,
            "resolution_dependent_shift": True,
            "strength": 1,
            "batch_size": 1,
            "batch_count": 1,
            "loras": [],
            "controls": [],
            "hires_fix": False,
            "tiled_diffusion": False,
        }

    def _ask_once(self, body: dict[str, object]) -> Image.Image | None:
        """One request. The picture, or None when the app gave nothing usable.

        A timeout, a dropped connection, a server error and an empty or broken reply all mean
        "gave nothing". A refused request (4xx, such as a wrong model name) and a server that is
        not there at all raise ToolNotReadyError: asking again would not help.
        """
        request = urllib.request.Request(
            self._url + "/sdapi/v1/txt2img",
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=self._timeout_seconds) as response:
                return _first_picture(response.read())
        except urllib.error.HTTPError as error:
            if 400 <= error.code < 500:
                raise ToolNotReadyError(
                    f"Draw Things refused the request (HTTP {error.code}): {_server_words(error)}",
                    CHECK_THE_OPTIONS,
                ) from error
            return None
        except TimeoutError, ConnectionError, http.client.HTTPException:
            return None
        except urllib.error.URLError as error:
            if isinstance(error.reason, TimeoutError):
                return None
            raise ToolNotReadyError(
                f"Draw Things is not running at {self._url}", _turn_on_the_api(self._url)
            ) from error


def _first_picture(reply: bytes) -> Image.Image | None:
    """The first picture in the reply, or None when the reply holds none."""
    try:
        pictures = json.loads(reply)["images"]
        png = base64.b64decode(pictures[0])
        picture = Image.open(io.BytesIO(png))
        return picture.convert("RGB")
    except json.JSONDecodeError, KeyError, IndexError, TypeError, binascii.Error:
        return None
    except OSError:  # a cut-off or unreadable picture (UnidentifiedImageError is one too)
        return None


def _server_words(error: urllib.error.HTTPError) -> str:
    """What the server said about a refused request, shortened."""
    text = error.read().decode("utf-8", errors="replace")
    with contextlib.suppress(json.JSONDecodeError, KeyError, TypeError):
        text = str(json.loads(text)["detail"])  # not that JSON shape: keep the raw text
    return text[:LONGEST_SERVER_TEXT]
