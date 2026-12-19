"""The OpenAI painter: makes a picture through OpenAI's Image API (README 113).

It speaks HTTP with Python's built-in web client (decision 47). It asks for a PNG and writes the
bytes as they come, so it needs no Pillow, and it does not trim blank edges (decision 71).

The profile's options (all optional, the defaults are the proof page's):
- `model`: the OpenAI image model.
- `quality`: `low`, `medium`, `high`, `xhigh` or `max`; the higher, the more it costs.
- `width`, `height`: the picture size in pixels (B10). OpenAI takes sides that are multiples of
  16, at most 3840, a ratio of at most 3:1 and 655,360 to 8,294,400 pixels; checked when built.
- `url`: where to call.
- `tries`, `wait_seconds`: when OpenAI is busy (a rate limit or a server error), ask this many
  times in all, this many seconds apart; then it is a temporary error for the manager.
- `timeout_seconds`: how long to wait for one picture.
- `ready_timeout_seconds`: how long the readiness check waits.

The API key is not an option: the wiring reads it from the project's `.env` and passes it in.
Nothing here reads files or the environment, prints the key, or puts it in a message.

What counts as what:
- A prompt OpenAI's safety check blocks, and an answer that holds no usable PNG, are weak
  results: `generate` returns False and the station skips that option and flags it (README 32).
- A missing, refused or used-up key or credit, and a refused request, stop the run with a fix.
- A rate limit or server error is tried again; after the last try it is a TemporaryError.
- A timeout or a dropped connection is a TemporaryError at once, with no retry here: the
  request may already have been billed, and the manager decides whether to pay again.
"""

import base64
import binascii
import http.client
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

from reelfactory.domain.errors import TemporaryError, ToolNotReadyError

KEY_VARIABLE = "OPENAI_API_KEY"
PUT_KEY_IN_ENV = f"put {KEY_VARIABLE}=... in the project's .env"
BAD_KEY_FIX = f"the key in .env is not accepted: check {KEY_VARIABLE} in .env"
CHECK_CONNECTION = "check the internet connection"
CHECK_THE_OPTIONS = "check the image generator options (model, quality, size) in settings.toml"
ADD_CREDIT_FIX = (
    "the OpenAI credit or spend limit is used up: add credit or raise the limit "
    "in the OpenAI billing settings"
)
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
QUALITIES = ("low", "medium", "high", "xhigh", "max")

# Error codes (or types) that mean the money is used up: waiting would not help.
OUT_OF_CREDIT = frozenset(
    {
        "insufficient_quota",
        "credit_balance_exhausted",
        "billing_hard_limit_reached",
        "organization_spend_limit_exceeded",
        "project_spend_limit_exceeded",
        "api_key_spend_limit_exceeded",
        "organization_usage_limit_exceeded",
    }
)
# Error codes for a prompt the safety check refuses: a weak result, not a stop.
SAFETY_BLOCKS = frozenset(
    {"moderation_blocked", "content_policy_violation", "image_content_policy_violation"}
)

# The size rules of OpenAI's image models (checked when built, so a wrong size is a profile error).
SIDE_STEP = 16
LONGEST_SIDE = 3840
LONGEST_RATIO = 3
FEWEST_PIXELS = 655_360
MOST_PIXELS = 8_294_400


def _require_text(option: str, value: object) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"option '{option}' must be text that is not empty")


def _require_seconds(option: str, value: object) -> None:
    if isinstance(value, bool) or not isinstance(value, int | float) or value <= 0:
        raise ValueError(f"option '{option}' must be a number above zero")


def _require_wait(option: str, value: object) -> None:
    if isinstance(value, bool) or not isinstance(value, int | float) or value < 0:
        raise ValueError(f"option '{option}' must be a number, 0 or more")


def _require_whole(option: str, value: object) -> None:
    if not isinstance(value, int) or isinstance(value, bool) or value < 1:
        raise ValueError(f"option '{option}' must be a whole number, 1 or more")


def _require_a_size_openai_accepts(width: int, height: int) -> None:
    """Raise ValueError when OpenAI would refuse this picture size, naming the rule."""
    for option, side in (("width", width), ("height", height)):
        if side % SIDE_STEP != 0:
            raise ValueError(f"option '{option}' must be a multiple of {SIDE_STEP}, not {side}")
        if side > LONGEST_SIDE:
            raise ValueError(f"option '{option}' must be at most {LONGEST_SIDE}, not {side}")
    if max(width, height) > LONGEST_RATIO * min(width, height):
        raise ValueError(
            f"options 'width' and 'height': the ratio must be at most {LONGEST_RATIO}:1, "
            f"not {width}x{height}"
        )
    if not FEWEST_PIXELS <= width * height <= MOST_PIXELS:
        raise ValueError(
            f"options 'width' and 'height': the picture must have {FEWEST_PIXELS:,} to "
            f"{MOST_PIXELS:,} pixels, not {width * height:,} ({width}x{height})"
        )


@dataclass(frozen=True)
class _Detail:
    """What OpenAI said about an error: its code, its type and its message."""

    code: str
    kind: str
    message: str


@dataclass(frozen=True)
class _Answer:
    status: int
    headers: Mapping[str, str]
    body: bytes


class OpenAiImageGenerator:
    """Paints pictures with OpenAI's Image API."""

    def __init__(
        self,
        api_key: str | None = None,
        url: str = "https://api.openai.com",
        model: str = "gpt-image-2.6-flare",
        quality: str = "medium",
        width: int = 1088,
        height: int = 1920,
        tries: int = 3,
        wait_seconds: float = 20,
        timeout_seconds: float = 300,
        ready_timeout_seconds: float = 15,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        """`sleep` is only for tests, so the waits between tries need not really happen."""
        _require_text("url", url)
        _require_text("model", model)
        if not url.startswith(("http://", "https://")):
            raise ValueError("option 'url' must start with http:// or https://")
        if quality not in QUALITIES:
            raise ValueError(f"option 'quality' must be one of: {', '.join(QUALITIES)}")
        for option, whole in (("width", width), ("height", height), ("tries", tries)):
            _require_whole(option, whole)
        _require_a_size_openai_accepts(width, height)
        _require_wait("wait_seconds", wait_seconds)
        _require_seconds("timeout_seconds", timeout_seconds)
        _require_seconds("ready_timeout_seconds", ready_timeout_seconds)
        self._api_key = api_key
        self._url = url.rstrip("/")
        self._model = model
        self._quality = quality
        self._width = width
        self._height = height
        self._tries = tries
        self._wait_seconds = wait_seconds
        self._timeout_seconds = timeout_seconds
        self._ready_timeout_seconds = ready_timeout_seconds
        self._sleep = sleep

    def generate(self, description: str, style_prompt: str, output_path: Path) -> bool:
        """Paint the picture and save OpenAI's PNG bytes as they are.

        Returns False for a blocked prompt, or an answer with no PNG in it (a weak result).
        Raises ToolNotReadyError for a key or credit problem or a refused request, and
        TemporaryError when OpenAI stays busy after every try or a request times out.
        """
        payload = {
            "model": self._model,
            "prompt": f"{style_prompt} {description}".strip(),
            "size": f"{self._width}x{self._height}",
            "quality": self._quality,
            "output_format": "png",
            "n": 1,
        }
        for attempt in range(1, self._tries + 1):
            answer = self._send("/v1/images/generations", payload, self._timeout_seconds)
            if answer.status == 200:
                return self._save_picture(answer.body, output_path)
            detail = self._detail_of(answer.body)
            if answer.status == 400 and detail.code in SAFETY_BLOCKS:
                return False
            if not self._is_busy(answer.status, detail):
                raise self._stop_for(answer.status, detail)
            if attempt < self._tries:
                self._sleep(self._wait_seconds)
            else:
                raise TemporaryError(
                    f"OpenAI is busy (status {answer.status}) after {self._tries} tries: "
                    f"{detail.message}",
                    _retry_time_of(answer.headers),
                )
        raise AssertionError("tries is at least 1, so the loop always returns or raises")

    def check_ready(self) -> None:
        """Check the key is there and accepted and the model exists, which costs nothing (48)."""
        path = f"/v1/models/{urllib.parse.quote(self._model, safe='')}"
        try:
            answer = self._send(path, None, self._ready_timeout_seconds)
        except TemporaryError as error:
            raise ToolNotReadyError(str(error), CHECK_CONNECTION) from error
        if answer.status == 200:
            return
        detail = self._detail_of(answer.body)
        if answer.status == 404:
            raise ToolNotReadyError(
                f"OpenAI has no model '{self._model}' for this key (option 'model')",
                "pick an image model your OpenAI account can use and put it in settings.toml",
            )
        if self._is_busy(answer.status, detail):
            raise ToolNotReadyError(
                f"OpenAI is busy (status {answer.status}): {detail.message}", "try again later"
            )
        raise self._stop_for(answer.status, detail)

    def release(self) -> None:
        """Nothing is loaded on this machine, so there is nothing to free."""

    def _save_picture(self, body: bytes, output_path: Path) -> bool:
        """Write the first picture of an answer if it is a PNG; else write nothing, say False."""
        png = _first_png(body)
        if png is None:
            return False
        output_path.parent.mkdir(parents=True, exist_ok=True)
        # Written beside the target and then renamed, so a failure leaves no half picture.
        unfinished = output_path.with_name(output_path.name + ".part")
        try:
            unfinished.write_bytes(png)
            os.replace(unfinished, output_path)
        finally:
            unfinished.unlink(missing_ok=True)
        return True

    @staticmethod
    def _is_busy(status: int, detail: _Detail) -> bool:
        """A rate limit or a server error: asking again may work. Used-up credit never does."""
        if _is_out_of_credit(detail):
            return False
        return status == 429 or status >= 500

    def _stop_for(self, status: int, detail: _Detail) -> ToolNotReadyError:
        """The stop, with its fix, for an answer that waiting would not change."""
        if status == 401 or detail.code == "invalid_api_key":
            # OpenAI's message quotes part of the key, so it is left out.
            return ToolNotReadyError("OpenAI does not accept the key", BAD_KEY_FIX)
        if _is_out_of_credit(detail):
            return ToolNotReadyError(
                f"OpenAI refused the request: {detail.message}", ADD_CREDIT_FIX
            )
        if status == 403:
            return ToolNotReadyError(
                f"OpenAI refused access (status 403): {detail.message}",
                "check the project and organisation of the key, and the supported regions, "
                "in the OpenAI settings",
            )
        return ToolNotReadyError(
            f"OpenAI refused the request (status {status}): {detail.message}", CHECK_THE_OPTIONS
        )

    def _detail_of(self, body: bytes) -> _Detail:
        """Read `{"error": {"code", "type", "message"}}`; fall back to the start of the body.

        The text never holds the key, even if OpenAI quoted it.
        """
        try:
            error = json.loads(body)["error"]
            code, kind, message = error.get("code"), error.get("type"), error.get("message")
            return _Detail(
                code if isinstance(code, str) else "",
                kind if isinstance(kind, str) else "",
                self._without_key(message if isinstance(message, str) else str(error)),
            )
        except json.JSONDecodeError, KeyError, TypeError, AttributeError, UnicodeDecodeError:
            return _Detail("", "", self._without_key(body[:200].decode("utf-8", errors="replace")))

    def _without_key(self, text: str) -> str:
        return text.replace(self._api_key, "[key]") if self._api_key else text

    def _send(
        self, path: str, payload: Mapping[str, object] | None, timeout_seconds: float
    ) -> _Answer:
        """Send one request and give back the answer, whatever its status is.

        A GET when there is no payload, else a POST of the payload as JSON.
        Raises ToolNotReadyError when there is no key or OpenAI cannot be reached, and
        TemporaryError on a timeout or a connection that drops.
        """
        if not self._api_key:
            raise ToolNotReadyError(f"{KEY_VARIABLE} is not set", PUT_KEY_IN_ENV)
        if not _can_be_sent_as_a_key(self._api_key):
            # The message never holds the key: Python would quote it in its own error.
            raise ToolNotReadyError(
                f"{KEY_VARIABLE} has a character a key never has (a space, a line break or "
                "a curly quote)",
                BAD_KEY_FIX,
            )
        data = None if payload is None else json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(
            self._url + path,
            data=data,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self._api_key}",
            },
        )
        try:
            return self._exchange(request, timeout_seconds)
        except TimeoutError as error:
            raise _too_slow(timeout_seconds) from error
        except (ConnectionError, http.client.HTTPException) as error:
            raise TemporaryError("OpenAI dropped the connection while answering") from error
        except urllib.error.URLError as error:
            if isinstance(error.reason, TimeoutError):
                raise _too_slow(timeout_seconds) from error
            if _is_a_dropped_connection(error.reason):
                # urllib wraps a drop while the request is still being sent in a URLError.
                raise TemporaryError("OpenAI dropped the connection while answering") from error
            raise ToolNotReadyError(
                f"OpenAI cannot be reached at {self._url}", CHECK_CONNECTION
            ) from error

    @staticmethod
    def _exchange(request: urllib.request.Request, timeout_seconds: float) -> _Answer:
        """Do the request and read the whole answer, an error answer too.

        Kept apart from `_send` so that every read, the error body's as well, falls under
        the one set of timeout and dropped-connection handling there.
        """
        try:
            with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
                return _Answer(response.status, dict(response.headers), response.read())
        except urllib.error.HTTPError as error:
            # An answer with an error status is still an answer: the caller decides on it.
            with error:
                return _Answer(error.code, dict(error.headers), error.read())


def _can_be_sent_as_a_key(key: str) -> bool:
    """Printable ASCII with no space: the only characters a header can carry safely."""
    return key.isascii() and key.isprintable() and " " not in key


def _is_out_of_credit(detail: _Detail) -> bool:
    """The money is used up, whatever the status says (OpenAI sends 400 or 429)."""
    return detail.code in OUT_OF_CREDIT or detail.kind in OUT_OF_CREDIT


def _first_png(body: bytes) -> bytes | None:
    """The bytes of `data[0].b64_json` when they are a PNG, else None."""
    try:
        encoded = json.loads(body)["data"][0]["b64_json"]
        picture = base64.b64decode(encoded, validate=True)
    except json.JSONDecodeError, KeyError, IndexError, TypeError, binascii.Error, ValueError:
        return None
    return picture if picture.startswith(PNG_SIGNATURE) else None


def _retry_time_of(headers: Mapping[str, str]) -> datetime | None:
    """When the answer's `Retry-After` header (in seconds) says to try again, else None."""
    wait = {name.lower(): value for name, value in headers.items()}.get("retry-after")
    if wait is None or not wait.isdigit():
        return None
    return datetime.now(UTC) + timedelta(seconds=int(wait))


def _too_slow(timeout_seconds: float) -> TemporaryError:
    return TemporaryError(f"OpenAI did not answer in {timeout_seconds:g} seconds")


def _is_a_dropped_connection(reason: object) -> bool:
    """True for a connection that was made and then lost (reset, broken pipe, aborted).

    A refused connection is also a ConnectionError, but nothing is listening: that is
    "cannot be reached", not a drop.
    """
    return isinstance(reason, ConnectionError) and not isinstance(reason, ConnectionRefusedError)
