"""What the Draw Things adapters share: talking to the one app, and checking sizes and numbers.

The painter and the motion maker both call the same local API server, so the readiness check,
the server's error words and the size rule live here once (decision 88).
"""

import contextlib
import http.client
import json
import urllib.error
import urllib.request

from reelfactory.domain.errors import ToolNotReadyError

# Draw Things rounds each side of a picture to a multiple of 64 (864 became 832), so only such
# sizes are accepted: the file then has exactly the size the profile asked for (B10). The app
# also refuses a side outside 128 to 8192 (HTTP 422).
SIZE_STEP = 64
SMALLEST_SIDE = 128
LARGEST_SIDE = 8192

LONGEST_SERVER_TEXT = 200  # characters of the server's own words kept in an error message


def turn_on_the_api(url: str) -> str:
    """The fix when Draw Things does not answer; the API server can speak HTTP or gRPC."""
    return f"open Draw Things and turn on its API server, with the HTTP protocol, at {url}"


def check_the_app_answers(url: str, timeout_seconds: float) -> None:
    """Read the app's options to see it answers; no model loads (decision 48).

    Draw Things lists no models, so a wrong model name shows only at the first request.
    """
    request = urllib.request.Request(url + "/sdapi/v1/options")
    try:
        with urllib.request.urlopen(request, timeout=timeout_seconds):
            return
    except (
        urllib.error.URLError,
        TimeoutError,
        ConnectionError,
        http.client.HTTPException,
    ) as error:
        raise ToolNotReadyError(
            f"Draw Things does not answer at {url}", turn_on_the_api(url)
        ) from error


def is_number(value: object) -> bool:
    """A real number; Python counts True and False as numbers, but a profile means no such thing."""
    return isinstance(value, int | float) and not isinstance(value, bool)


def require_a_size_the_app_accepts(option: str, side: int) -> None:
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


def server_words(error: urllib.error.HTTPError) -> str:
    """What the server said about a refused request, shortened."""
    text = error.read().decode("utf-8", errors="replace")
    with contextlib.suppress(json.JSONDecodeError, KeyError, TypeError):
        text = str(json.loads(text)["detail"])  # not that JSON shape: keep the raw text
    return text[:LONGEST_SERVER_TEXT]
