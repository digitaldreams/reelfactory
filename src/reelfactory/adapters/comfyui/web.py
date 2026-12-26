"""The web requests to a running ComfyUI, each with its own time limit.

A request that only timed out is asked again while the program runs, because ComfyUI is silent
for a while as it loads its model. A dead program, a lost connection or a refusal is not
waited for. Python's built-in web client is enough for this (decision 47).
"""

import http.client
import json
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from typing import NoReturn

from reelfactory.domain.errors import ToolNotReadyError

LONGEST_SERVER_TEXT = 200  # characters of ComfyUI's own words kept in an error message
REQUEST_SECONDS = 30.0  # the limit of one web request; a silent program never hangs the engine


class NoAnswerError(Exception):
    """The program is dead, the connection is lost, the answer is broken or time is up."""


def it_answers(url: str, timeout_seconds: float) -> bool:
    """True when `/system_stats` answers: the program is up."""
    try:
        with urllib.request.urlopen(f"{url}/system_stats", timeout=timeout_seconds):
            return True
    except OSError, http.client.HTTPException:  # not listening yet, or a half answer
        return False


def ask(
    url: str,
    deadline: float,
    still_running: Callable[[], bool],
    body: bytes | None = None,
    a_400_is_a_refused_workflow: bool = False,
) -> bytes:
    """One request with its own time limit, asked again while it only times out.

    `deadline` is a `time.monotonic()` value. Raises NoAnswerError when time is up, the program
    is no longer running, the connection is lost or the server answers with an error. With
    `a_400_is_a_refused_workflow`, HTTP 400 raises ToolNotReadyError with ComfyUI's words; if
    those words stall or are cut off while they are read, that is a lost connection.
    """
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise NoAnswerError("time is up")
        request = urllib.request.Request(
            url, data=body, headers={"Content-Type": "application/json"}
        )
        try:
            with urllib.request.urlopen(
                request, timeout=min(REQUEST_SECONDS, remaining)
            ) as response:
                return response.read()
        except urllib.error.HTTPError as error:
            with error:
                if a_400_is_a_refused_workflow and error.code == 400:
                    _raise_refused(error)
            raise NoAnswerError(f"HTTP {error.code}") from error
        except TimeoutError as error:
            _require_a_running_program(still_running, error)
        except urllib.error.URLError as error:
            if not isinstance(error.reason, TimeoutError):
                raise NoAnswerError(str(error.reason)) from error
            _require_a_running_program(still_running, error)
        except (ConnectionError, http.client.HTTPException) as error:
            raise NoAnswerError("the connection was lost") from error


def _require_a_running_program(still_running: Callable[[], bool], cause: Exception) -> None:
    """A slow answer is asked again, but only from a program that still runs."""
    if not still_running():
        raise NoAnswerError("the program ended") from cause


def _raise_refused(error: urllib.error.HTTPError) -> NoReturn:
    """A wrong option, or an add-on that did not load: ComfyUI names the node and the value."""
    try:
        raw = error.read().decode("utf-8", errors="replace")
    except (TimeoutError, ConnectionError, http.client.HTTPException) as lost:
        raise NoAnswerError("the words of the refusal were cut off") from lost
    raise ToolNotReadyError(
        f"ComfyUI refused the workflow: {_refusal_words(raw)[:LONGEST_SERVER_TEXT]}",
        "check the options in the profile (model, sampler, scheduler), "
        "or the add-on ComfyUI-GGUF (docs/setup.md section 4.1b)",
    ) from error


def _refusal_words(raw: str) -> str:
    """The node errors first (node id, message, details), else the error, else the raw text.

    The details can hold a very long list, so the node and the value come at the start.
    """
    try:
        answer = json.loads(raw)
    except json.JSONDecodeError:
        return raw
    if not isinstance(answer, dict):
        return raw
    node_words = _node_error_words(answer.get("node_errors"))
    if node_words:
        return node_words
    error = answer.get("error")
    if isinstance(error, str):
        return error
    if isinstance(error, dict):
        return _join(error.get("message"), error.get("details")) or raw
    return raw


def _node_error_words(node_errors: object) -> str:
    if not isinstance(node_errors, dict):
        return ""
    found: list[str] = []
    for node_id, entry in node_errors.items():
        errors = entry.get("errors") if isinstance(entry, dict) else None
        for error in errors if isinstance(errors, list) else []:
            if isinstance(error, dict):
                found.append(
                    f"node {node_id}: " + _join(error.get("message"), error.get("details"))
                )
    return "; ".join(found)


def _join(message: object, details: object) -> str:
    return ": ".join(str(part) for part in (message, details) if part)


def saved_files(outputs: object) -> list[tuple[str, str]]:
    """Every saved picture of ComfyUI's `outputs` as (subfolder, filename), in order."""
    files: list[tuple[str, str]] = []
    if not isinstance(outputs, dict):
        return files
    for node in outputs.values():
        images = node.get("images") if isinstance(node, dict) else None
        for image in images if isinstance(images, list) else []:
            if isinstance(image, dict) and isinstance(image.get("filename"), str):
                subfolder = image.get("subfolder")
                files.append((subfolder if isinstance(subfolder, str) else "", image["filename"]))
    return files
