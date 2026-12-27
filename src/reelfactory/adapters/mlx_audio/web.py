"""The one web request to a running mlx-audio: say a line, get a WAV back.

Python's built-in web client is enough for this (decision 47). The request has three ways to
go wrong, and the adapter treats each one differently, so each has its own error:
- `NoAnswerError`: nothing came back (refused, reset, hung up, time is up). The program may
  have ended, so the adapter starts it again once.
- `BrokenAnswerError`: the status and headers came, then the sound was cut off (the connection
  was reset or closed too soon). If the program still runs, it refused this line for good (a
  wrong voice); the adapter looks at its log. Time running out is never this: mlx-audio sends
  its headers before the voice is made, so a slow line stalls while the body is read, and that
  is "time is up" (`NoAnswerError`), however far the answer had come.
- `ErrorAnswerError`: the server answered with an HTTP error and said why.
"""

import http.client
import json
import urllib.error
import urllib.request

LONGEST_SERVER_TEXT = 200  # characters of mlx-audio's own words kept in an error message


class NoAnswerError(Exception):
    """No answer at all: the program is gone, the connection is lost or time is up."""


class BrokenAnswerError(Exception):
    """The answer began and then the sound was cut off while it was read."""


class ErrorAnswerError(Exception):
    """The server answered with an HTTP error; `words` is what it said, cut to a short text."""

    def __init__(self, status: int, words: str) -> None:
        super().__init__(f"HTTP {status}: {words}")
        self.status = status
        self.words = words


def post_speech(url: str, body: bytes, timeout_seconds: float) -> bytes:
    """Post the JSON `body` and return the whole answer. Raises one of the three errors above."""
    request = urllib.request.Request(
        url, data=body, headers={"Content-Type": "application/json"}, method="POST"
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
            return _read_sound(response)
    except urllib.error.HTTPError as error:
        with error:
            raise ErrorAnswerError(error.code, _words_of(error)) from error
    except TimeoutError as error:
        raise NoAnswerError("time is up") from error
    except urllib.error.URLError as error:
        raise NoAnswerError(str(error.reason)) from error
    except (ConnectionError, http.client.HTTPException) as error:
        raise NoAnswerError("the connection was lost") from error


def _read_sound(response: http.client.HTTPResponse) -> bytes:
    """Read the body. A `TimeoutError` is not caught here: it goes up as "time is up"."""
    try:
        return response.read()
    except (ConnectionError, http.client.HTTPException) as error:  # IncompleteRead is one
        raise BrokenAnswerError(f"the answer broke off ({type(error).__name__})") from error


def _words_of(error: urllib.error.HTTPError) -> str:
    """The server's words: the `detail` of a JSON answer, else the raw text; a short text.

    If the words themselves are cut off, that is a lost connection, not an answer.
    """
    try:
        raw = error.read().decode("utf-8", errors="replace")
    except (TimeoutError, ConnectionError, http.client.HTTPException) as lost:
        raise NoAnswerError("the words of the error were cut off") from lost
    return _detail_of(raw).strip()[:LONGEST_SERVER_TEXT]


def _detail_of(raw: str) -> str:
    try:
        answer = json.loads(raw)
    except json.JSONDecodeError:
        return raw
    if isinstance(answer, dict) and "detail" in answer:
        detail = answer["detail"]
        return detail if isinstance(detail, str) else json.dumps(detail)
    return raw
