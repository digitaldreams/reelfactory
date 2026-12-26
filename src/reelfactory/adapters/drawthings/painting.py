"""One painting request to Draw Things, tried a few times: the painter and the changer share it.

Draw Things runs as its own app, so no painting library is an engine dependency. It speaks
HTTP, and Python's built-in web client is enough for that (decision 47).

Every setting goes with every request, so settings left over in the app never apply (decision 73).
"""

import base64
import binascii
import http.client
import io
import json
import urllib.error
import urllib.request
from collections.abc import Callable

from PIL import Image

from reelfactory.adapters.drawthings.app import (
    check_the_app_answers,
    is_number,
    server_words,
    turn_on_the_api,
)
from reelfactory.domain.errors import ToolNotReadyError


class DrawThingsPainting:
    """Asks the app for one picture, from words alone or starting from another picture."""

    def __init__(
        self,
        url: str,
        model: str,
        steps: int,
        guidance: float,
        sampler: str,
        tries: int,
        wait_seconds: float,
        timeout_seconds: float,
        ready_timeout_seconds: float,
        sleep: Callable[[float], None],
        fix_hint: str,
    ) -> None:
        """`fix_hint` says which options to look at when the app refuses a request."""
        for option, text in (("url", url), ("model", model), ("sampler", sampler)):
            if not isinstance(text, str) or not text.strip():
                raise ValueError(f"option '{option}' must be text that is not empty")
        if not url.startswith(("http://", "https://")):
            raise ValueError("option 'url' must start with http:// or https://")
        for option, whole in (
            ("steps", steps),
            ("tries", tries),
        ):
            if not isinstance(whole, int) or isinstance(whole, bool) or whole < 1:
                raise ValueError(f"option '{option}' must be a whole number, 1 or more")
        for option, seconds in (
            ("timeout_seconds", timeout_seconds),
            ("ready_timeout_seconds", ready_timeout_seconds),
        ):
            if not is_number(seconds) or seconds <= 0:
                raise ValueError(f"option '{option}' must be a number above zero")
        if not is_number(wait_seconds) or wait_seconds < 0:
            raise ValueError("option 'wait_seconds' must be a number, 0 or more")
        if not is_number(guidance) or guidance <= 0:
            raise ValueError("option 'guidance' must be a number above zero")
        self._url = url.rstrip("/")
        self._model = model
        self._steps = steps
        self._guidance = guidance
        self._sampler = sampler
        self._tries = tries
        self._wait_seconds = wait_seconds
        self._timeout_seconds = timeout_seconds
        self._ready_timeout_seconds = ready_timeout_seconds
        self._sleep = sleep
        self._fix_hint = fix_hint

    def paint(
        self, prompt: str, size: tuple[int, int], start_from: Image.Image | None = None
    ) -> Image.Image | None:
        """The painting, or None when the app gave nothing in every try (B19).

        Raises ToolNotReadyError when Draw Things is not running at all: waiting would not
        start it.
        """
        body = self._request_body(prompt, size)
        way = "txt2img"
        if start_from is not None:
            body["init_images"] = [_as_base64(start_from)]
            way = "img2img"
        for attempt in range(1, self._tries + 1):
            picture = self._ask_once(way, body)
            if picture is not None:
                return picture
            if attempt < self._tries:
                self._sleep(self._wait_seconds)
        return None

    def check_ready(self) -> None:
        """Check the API server answers; a wrong model name shows only at the first picture."""
        check_the_app_answers(self._url, self._ready_timeout_seconds)

    def _request_body(self, prompt: str, size: tuple[int, int]) -> dict[str, object]:
        """Every setting, each time. Seed -1 lets Draw Things pick a random one."""
        width, height = size
        return {
            "prompt": prompt,
            "negative_prompt": "",  # else the app's own leftover negative prompt would apply
            "width": width,
            "height": height,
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

    def _ask_once(self, way: str, body: dict[str, object]) -> Image.Image | None:
        """One request. The picture, or None when the app gave nothing usable.

        A timeout, a dropped connection (also while the request is still being sent), a server
        error and an empty or broken reply all mean "gave nothing". So does a refusal whose words
        stall or are cut off. A refused request (4xx, such as a wrong model name) that is read
        normally and a server that is not there at all raise ToolNotReadyError: asking again
        would not help.
        """
        request = urllib.request.Request(
            f"{self._url}/sdapi/v1/{way}",
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        try:
            return self._exchange(request)
        except TimeoutError, ConnectionError, http.client.HTTPException:
            # Also a 4xx whose words stall or are cut off: the next try reads them.
            return None
        except urllib.error.URLError as error:
            if isinstance(error.reason, TimeoutError) or _is_a_dropped_connection(error.reason):
                # urllib wraps a drop while the request is still being sent in a URLError.
                return None
            raise ToolNotReadyError(
                f"Draw Things is not running at {self._url}", turn_on_the_api(self._url)
            ) from error

    def _exchange(self, request: urllib.request.Request) -> Image.Image | None:
        """Do the request and read the answer, the words of a refusal too.

        Kept apart from `_ask_once` so that every read falls under its one set of
        timeout and dropped-connection handling.
        """
        try:
            with urllib.request.urlopen(request, timeout=self._timeout_seconds) as response:
                return _first_picture(response.read())
        except urllib.error.HTTPError as error:
            with error:
                if 400 <= error.code < 500:
                    raise ToolNotReadyError(
                        f"Draw Things refused the request (HTTP {error.code}): "
                        f"{server_words(error)}",
                        self._fix_hint,
                    ) from error
            return None


def _is_a_dropped_connection(reason: object) -> bool:
    """True for a connection that was made and then lost (reset, broken pipe, aborted).

    A refused connection is also a ConnectionError, but nothing is listening: that is
    "not running", not a drop.
    """
    return isinstance(reason, ConnectionError) and not isinstance(reason, ConnectionRefusedError)


def _as_base64(picture: Image.Image) -> str:
    buffer = io.BytesIO()
    picture.save(buffer, format="PNG")
    return base64.b64encode(buffer.getvalue()).decode("ascii")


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
