"""The Strata vision model: answers questions about pictures and ranks them, through the app.

Strata runs as its own app with an OpenAI-style local API, so no model library is an engine
dependency. It speaks HTTP, and Python's built-in web client is enough for that (decision 47).

The profile's options (all optional, the defaults are the coffee page's):
- `url`, `model`: where Strata listens, and which model answers.
- `check_effort`, `fact_effort`: how hard the model thinks, for checks and for fact questions
  (none, minimal, low, medium or high). Ranking uses the fact level (decisions 75 and 76).
- `check_max_tokens`, `fact_max_tokens`: the longest reply, in tokens, for the same two.
- `picture_size`: the longer side, in pixels, of each picture the model is shown (decision 77).
- `timeout_seconds`: how long to wait for one answer.
- `ready_timeout_seconds`: how long the readiness check waits.
- `release_wait_seconds`, `release_check_seconds`: how long, and how often, `release` looks for
  Strata to unload its model (decision 97).

An unreadable reply is asked once more. A reply with fewer answers than questions is unreadable
too. When the second one is unreadable as well, the yes/no question gives no answers at all
(None), so no question is failed that the checker never answered (decision 78), and a ranking
keeps the given order. Neither is an error, because nothing
is wrong with the tool.
"""

import contextlib
import http.client
import json
import re
import time
import urllib.error
import urllib.request
from collections.abc import Sequence
from pathlib import Path
from typing import TypeGuard

from reelfactory.adapters.strata.picture import picture_as_data_url
from reelfactory.domain.errors import TemporaryError, ToolNotReadyError
from reelfactory.domain.picture_questions import QuestionKind

# Temperature 0: the same picture and question give the same answer, so a check can be repeated.
TEMPERATURE = 0
# Each question is asked this many times in all when the reply is unreadable or the server fails.
TRIES = 2
EFFORTS = ("none", "minimal", "low", "medium", "high")
CHECK_THE_OPTIONS = "check the vision model options in the profile (url, model, efforts)"
LONGEST_SERVER_TEXT = 200  # characters of the server's own words kept in an error message

NETWORK_ERRORS = (
    urllib.error.URLError,
    TimeoutError,
    ConnectionError,
    http.client.HTTPException,
)
# The format lines are protocol, not taste: the engine needs the reply in this shape.
ANSWERS_FORMAT = 'Reply with ONLY one JSON object: {"answers": [true, ...]}'
ORDER_FORMAT = 'Reply with ONLY one JSON object: {"order": [best_index, ...]}'


def _is_number(value: object) -> bool:
    """A real number; Python counts True and False as numbers, but a profile means no such thing."""
    return isinstance(value, int | float) and not isinstance(value, bool)


def _is_whole(value: object) -> TypeGuard[int]:
    """A whole number; True and False are not (see `_is_number`)."""
    return isinstance(value, int) and not isinstance(value, bool)


class _ServerFailedError(Exception):
    """Strata answered with a server error (5xx). Only used inside this module."""


class StrataVisionModel:
    """Looks at pictures with the model loaded in the Strata app."""

    def __init__(
        self,
        url: str = "http://127.0.0.1:47831/v1",
        model: str = "inkling-2-mini-sq-10",
        check_effort: str = "low",
        fact_effort: str = "medium",
        check_max_tokens: int = 800,
        fact_max_tokens: int = 2000,
        picture_size: int = 768,
        timeout_seconds: float = 300,
        ready_timeout_seconds: float = 10,
        release_wait_seconds: float = 180,
        release_check_seconds: float = 5,
    ) -> None:
        for option, text in (("url", url), ("model", model)):
            if not isinstance(text, str) or not text.strip():
                raise ValueError(f"option '{option}' must be text that is not empty")
        if not url.startswith(("http://", "https://")):
            raise ValueError("option 'url' must start with http:// or https://")
        for option, effort in (("check_effort", check_effort), ("fact_effort", fact_effort)):
            if effort not in EFFORTS:
                raise ValueError(f"option '{option}' must be one of: {', '.join(EFFORTS)}")
        for option, whole in (
            ("check_max_tokens", check_max_tokens),
            ("fact_max_tokens", fact_max_tokens),
            ("picture_size", picture_size),
        ):
            if not _is_whole(whole) or whole < 1:
                raise ValueError(f"option '{option}' must be a whole number, 1 or more")
        for option, seconds in (
            ("timeout_seconds", timeout_seconds),
            ("ready_timeout_seconds", ready_timeout_seconds),
            ("release_check_seconds", release_check_seconds),
        ):
            if not _is_number(seconds) or seconds <= 0:
                raise ValueError(f"option '{option}' must be a number above zero")
        if not _is_number(release_wait_seconds) or release_wait_seconds < 0:
            raise ValueError("option 'release_wait_seconds' must be a number, 0 or more")
        self._url = url.rstrip("/")
        self._model = model
        self._check_effort = check_effort
        self._fact_effort = fact_effort
        self._check_max_tokens = check_max_tokens
        self._fact_max_tokens = fact_max_tokens
        self._picture_size = picture_size
        self._timeout_seconds = timeout_seconds
        self._ready_timeout_seconds = ready_timeout_seconds
        self._release_wait_seconds = release_wait_seconds
        self._release_check_seconds = release_check_seconds
        self._asked_something = False  # set by `_ask`, cleared when `release` starts

    def answer_yes_no(
        self,
        picture_path: Path,
        questions: Sequence[str],
        checking_prompt: str,
        description: str,
        kind: QuestionKind,
    ) -> tuple[bool, ...] | None:
        """One answer per question, in order: yes is True; None when no reply was readable.

        A reply with fewer answers than questions is unreadable (decision 78); extra answers are
        ignored. Checks think at the check level
        (B21); facts think at the fact level and also get the picture's description (B17).
        """
        if not questions:
            return ()
        lines = [checking_prompt]
        if kind is QuestionKind.FACT:
            lines.append(f"The picture was made from this description: {description}")
        lines += _numbered(questions, first=1)
        lines.append(ANSWERS_FORMAT)
        if kind is QuestionKind.FACT:
            effort, max_tokens = self._fact_effort, self._fact_max_tokens
        else:
            effort, max_tokens = self._check_effort, self._check_max_tokens
        answers = self._ask(
            "\n".join(lines),
            [picture_path],
            effort,
            max_tokens,
            key="answers",
            at_least=len(questions),
        )
        if answers is None:
            return None
        return tuple(answer is True for answer in answers[: len(questions)])

    def rank(self, picture_paths: Sequence[Path], ranking_prompt: str) -> tuple[int, ...]:
        """The positions of the pictures, best first; always every position once (B12).

        Ranking is a fact-level question (decision 76). With fewer than two pictures there is
        nothing to choose, so the model is not asked.
        """
        given_order = tuple(range(len(picture_paths)))
        if len(picture_paths) < 2:
            return given_order
        lines = [
            ranking_prompt,
            "The pictures follow in order, numbered from 0:",
            *_numbered([f"picture {number}" for number in given_order], first=0),
            ORDER_FORMAT,
        ]
        order = self._ask(
            "\n".join(lines),
            picture_paths,
            self._fact_effort,
            self._fact_max_tokens,
            key="order",
        )
        if order is None:
            return given_order
        return _complete_order(order, len(picture_paths))

    def check_ready(self) -> None:
        """Check Strata answers and lists the model, loaded or not (decisions 48, 85)."""
        try:
            listed = self._read_models()
        except NETWORK_ERRORS as error:
            raise ToolNotReadyError(
                f"Strata does not answer at {self._url}", self._open_and_load()
            ) from error
        self._require_the_model_listed(listed)

    def release(self) -> None:
        """Wait until Strata has unloaded its model, so its memory is free (decisions 77, 97).

        Strata keeps its model loaded until the app closes, unless its "Unload after idle seconds"
        is set (off by default). The engine does not use Strata's unload call: it needs the
        engine's own address and key (decision 102). So this only waits until the model list says
        "unloaded". It waits only when this run asked something, checks every
        `release_check_seconds`, and gives up after `release_wait_seconds` (0 means do not wait).
        It raises nothing: a Strata that is gone holds no memory.
        """
        if not self._asked_something:
            return
        self._asked_something = False
        give_up_at = time.monotonic() + self._release_wait_seconds
        while self._model_is_loaded() and time.monotonic() < give_up_at:
            time.sleep(self._release_check_seconds)

    def _read_models(self) -> bytes:
        """Strata's raw list of models; the network errors in `NETWORK_ERRORS` pass through."""
        request = urllib.request.Request(self._url + "/models")
        with urllib.request.urlopen(request, timeout=self._ready_timeout_seconds) as response:
            return response.read()

    def _model_is_loaded(self) -> bool:
        """True only when Strata lists the model with the status "loaded"; any trouble is False."""
        try:
            models = json.loads(self._read_models())["data"]
            return any(_is_loaded(model) and self._model in _names_of(model) for model in models)
        except (*NETWORK_ERRORS, ValueError, KeyError, TypeError):
            # ValueError covers JSONDecodeError and UnicodeDecodeError, both kinds of it.
            return False

    def _open_and_load(self) -> str:
        return f"open Strata and load {self._model}"

    def _require_the_model_listed(self, listed: bytes) -> None:
        """Raise unless Strata lists the model, by id or alias, whatever its status.

        When "Unload after idle seconds" is set in Strata, it unloads the model and loads it
        again on the next question, so "unloaded" is as ready as "loaded" (decision 85).
        """
        try:
            models = json.loads(listed)["data"]
            mine = [model for model in models if self._model in _names_of(model)]
        except ValueError, KeyError, TypeError:  # ValueError: bad JSON or bad text bytes
            raise ToolNotReadyError(
                f"Strata at {self._url} did not list its models as expected",
                f"check the url option of the vision model; Strata's list is at {self._url}/models",
            ) from None
        if not mine:
            raise ToolNotReadyError(
                f"Strata does not list the model {self._model}", self._open_and_load()
            )

    def _ask(
        self,
        text: str,
        picture_paths: Sequence[Path],
        effort: str,
        max_tokens: int,
        key: str,
        at_least: int = 0,
    ) -> list[object] | None:
        """Ask up to `TRIES` times; the list under `key` in the reply, or None when never readable.

        A list shorter than `at_least` is not readable.

        A server error (5xx) is asked again too; when the last try fails that way it is a
        TemporaryError, because the server may be well again later.
        """
        self._asked_something = True
        pictures = [
            {
                "type": "image_url",
                "image_url": {"url": picture_as_data_url(path, self._picture_size)},
            }
            for path in picture_paths
        ]
        body = {
            "model": self._model,
            "temperature": TEMPERATURE,
            "max_tokens": max_tokens,
            "reasoning_effort": effort,
            "messages": [{"role": "user", "content": [{"type": "text", "text": text}, *pictures]}],
        }
        for try_number in range(1, TRIES + 1):
            try:
                reply = self._post(body)
            except _ServerFailedError as error:
                if try_number == TRIES:
                    raise TemporaryError(
                        f"Strata at {self._url} failed on {TRIES} tries in a row"
                    ) from error
                continue
            found = _json_object(reply)
            if isinstance(found, dict):
                listed = found.get(key)
                if isinstance(listed, list) and len(listed) >= at_least:
                    return listed
        return None

    def _post(self, body: dict[str, object]) -> str:
        """One chat request; the text of the model's reply (empty when it has none).

        Raises ToolNotReadyError when Strata is not running or refuses the request (asking again
        would not help), TemporaryError for a timeout, and `_ServerFailedError` for a 5xx.
        """
        request = urllib.request.Request(
            self._url + "/chat/completions",
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        try:
            return self._exchange(request)
        except TimeoutError as error:
            raise self._too_slow() from error
        except (ConnectionError, http.client.IncompleteRead) as error:
            # An answer cut off in the middle is a drop too, not a server that is not HTTP.
            raise TemporaryError(f"Strata dropped the connection at {self._url}") from error
        except urllib.error.URLError as error:
            if isinstance(error.reason, TimeoutError):
                raise self._too_slow() from error
            if _is_a_dropped_connection(error.reason):
                # urllib wraps a drop while the request is still being sent in a URLError.
                raise TemporaryError(f"Strata dropped the connection at {self._url}") from error
            raise ToolNotReadyError(
                f"Strata is not running at {self._url}", self._open_and_load()
            ) from error
        except http.client.HTTPException as error:
            raise ToolNotReadyError(
                f"Strata at {self._url} does not speak HTTP", self._open_and_load()
            ) from error

    def _exchange(self, request: urllib.request.Request) -> str:
        """Do the request and read the answer, the words of a refusal too.

        Kept apart from `_post` so that every read falls under its one set of timeout and
        dropped-connection handling.
        """
        try:
            with urllib.request.urlopen(request, timeout=self._timeout_seconds) as response:
                return _reply_text(response.read())
        except urllib.error.HTTPError as error:
            with error:
                if 400 <= error.code < 500:
                    raise ToolNotReadyError(
                        f"Strata refused the request (HTTP {error.code}): {_server_words(error)}",
                        CHECK_THE_OPTIONS,
                    ) from error
            raise _ServerFailedError from error

    def _too_slow(self) -> TemporaryError:
        return TemporaryError(f"Strata did not answer within {self._timeout_seconds} s")


def _names_of(model: object) -> list[object]:
    """The id and the aliases of one listed model; an odd entry gives an empty list."""
    if not isinstance(model, dict):
        return []
    meta = model.get("meta")
    aliases = meta.get("aliases", []) if isinstance(meta, dict) else []
    return [model.get("id"), *(aliases if isinstance(aliases, list) else [])]


def _is_loaded(model: object) -> bool:
    """Whether one listed model has the status "loaded"; an odd entry has not."""
    status = model.get("status") if isinstance(model, dict) else None
    return isinstance(status, dict) and status.get("value") == "loaded"


def _numbered(lines: Sequence[str], first: int) -> list[str]:
    return [f"{number}. {line}" for number, line in enumerate(lines, start=first)]


def _reply_text(reply: bytes) -> str:
    """The model's words from a chat reply: `content` is text, or a list of parts with text."""
    try:
        content = json.loads(reply)["choices"][0]["message"]["content"]
    except json.JSONDecodeError, KeyError, IndexError, TypeError:
        return ""
    if isinstance(content, list):
        parts = [part.get("text", "") for part in content if isinstance(part, dict)]
        return " ".join(str(part) for part in parts)
    return content if isinstance(content, str) else ""


def _json_object(text: str) -> object:
    """The JSON object in the model's words, after its `<think>` part; None when there is none."""
    # A reply cut off inside its thinking has no closing tag: all of it is thinking.
    without_thinking = re.sub(r"<think>.*?(</think>|$)", "", text, flags=re.DOTALL)
    found = re.search(r"\{.*\}", without_thinking, flags=re.DOTALL)
    if found is None:
        return None
    try:
        return json.loads(found.group(0))
    except json.JSONDecodeError:
        return None


def _complete_order(order: Sequence[object], count: int) -> tuple[int, ...]:
    """Keep the valid positions, each once, then add the missing ones in their given order."""
    chosen: list[int] = []
    for position in order:
        if _is_whole(position) and 0 <= position < count and position not in chosen:
            chosen.append(position)
    return tuple(chosen + [number for number in range(count) if number not in chosen])


def _is_a_dropped_connection(reason: object) -> bool:
    """True for a connection that was made and then lost (reset, broken pipe, aborted).

    A refused connection is also a ConnectionError, but nothing is listening: that is
    "not running", not a drop.
    """
    return isinstance(reason, ConnectionError) and not isinstance(reason, ConnectionRefusedError)


def _server_words(error: urllib.error.HTTPError) -> str:
    """What the server said about a refused request, shortened."""
    text = error.read().decode("utf-8", errors="replace")
    with contextlib.suppress(json.JSONDecodeError, KeyError, TypeError):
        text = str(json.loads(text)["error"]["message"])  # another shape: keep the raw text
    return text[:LONGEST_SERVER_TEXT]
