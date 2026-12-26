"""The HTTP side of a local Ollama server, shared by the phonon voice and the Molmo checker."""

import http.client
import json
import urllib.error
import urllib.request
from collections.abc import Mapping

from reelfactory.domain.errors import TemporaryError, ToolNotReadyError

START_OLLAMA = "start Ollama: `ollama serve`"


class OllamaServer:
    """Sends requests to one Ollama and turns its troubles into the engine's errors."""

    def __init__(self, url: str, ready_timeout_seconds: float) -> None:
        self._url = url
        self._ready_timeout_seconds = ready_timeout_seconds

    def ask_for_readiness(self, path: str, payload: Mapping[str, object] | None) -> bytes:
        """Send a readiness question; any trouble is "not ready", never another error kind."""
        try:
            status, body = self.send(path, payload, self._ready_timeout_seconds)
        except TemporaryError as error:
            raise ToolNotReadyError(str(error), START_OLLAMA) from error
        if status != 200:
            raise ToolNotReadyError(
                f"Ollama answered {path} with status {status}",
                f"check that {self._url} is Ollama: `ollama serve`",
            )
        return body

    def send(
        self, path: str, payload: Mapping[str, object] | None, timeout_seconds: float
    ) -> tuple[int, bytes]:
        """Send one request and give back the status and body, whatever the status is.

        A GET when there is no payload, else a POST of the payload as JSON.
        Raises ToolNotReadyError when Ollama cannot be reached, TemporaryError on a timeout
        or a connection that drops.
        """
        data = None if payload is None else json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(
            self._url + path, data=data, headers={"Content-Type": "application/json"}
        )
        try:
            return self._exchange(request, timeout_seconds)
        except TimeoutError as error:
            raise _too_slow(timeout_seconds) from error
        except (ConnectionError, http.client.IncompleteRead) as error:
            raise TemporaryError("Ollama dropped the connection while answering") from error
        except http.client.HTTPException as error:
            # What is left of HTTPException (a bad status line): not a drop, not Ollama.
            raise ToolNotReadyError(
                f"the server at {self._url} does not speak HTTP",
                f"check that {self._url} is Ollama: `ollama serve`",
            ) from error
        except urllib.error.URLError as error:
            if isinstance(error.reason, TimeoutError):
                raise _too_slow(timeout_seconds) from error
            if _is_a_dropped_connection(error.reason):
                # urllib wraps a drop while the request is still being sent in a URLError.
                raise TemporaryError("Ollama dropped the connection while answering") from error
            raise ToolNotReadyError(
                f"Ollama is not running at {self._url}", START_OLLAMA
            ) from error

    @staticmethod
    def _exchange(request: urllib.request.Request, timeout_seconds: float) -> tuple[int, bytes]:
        """Do the request and read the whole answer, an error answer too.

        Kept apart from `send` so that every read, the error body's as well, falls under
        the one set of timeout and dropped-connection handling there.
        """
        try:
            with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
                return response.status, response.read()
        except urllib.error.HTTPError as error:
            # An answer with an error status is still an answer: the caller decides on it.
            with error:
                return error.code, error.read()


def _is_a_dropped_connection(reason: object) -> bool:
    """True for a connection that was made and then lost (reset, broken pipe, aborted).

    A refused connection is also a ConnectionError, but nothing is listening: that is
    "not running", not a drop.
    """
    return isinstance(reason, ConnectionError) and not isinstance(reason, ConnectionRefusedError)


def server_message(body: bytes) -> str:
    """The error text Ollama sent, or the start of the body when it is not Ollama's usual JSON."""
    try:
        message = json.loads(body)["error"]["message"]
    except json.JSONDecodeError, KeyError, TypeError:
        return body[:200].decode("utf-8", errors="replace")
    return str(message)


def _too_slow(timeout_seconds: float) -> TemporaryError:
    return TemporaryError(f"Ollama did not answer in {timeout_seconds} seconds")


def listed(body: bytes, key: str, field: str | None = None) -> set[str]:
    """The names under `key` in an Ollama answer; each item's `field` when the items are objects."""
    try:
        items = json.loads(body)[key]
        return {item if field is None else item[field] for item in items}
    except (json.JSONDecodeError, KeyError, TypeError) as error:
        raise ToolNotReadyError(
            "Ollama gave an answer this engine cannot read", START_OLLAMA
        ) from error


def full_name(model: str) -> str:
    """The name Ollama lists a model by: `phonon` is listed as `phonon:latest`."""
    return model if ":" in model else f"{model}:latest"
