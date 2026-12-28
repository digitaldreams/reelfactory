"""One web call to Facebook's Graph API, and how its refusals are read (B124, B125).

The channel's upload reuses this module. A failed call is told by status or kind only: never by
the text urllib gives (it can hold an address with a token in the query), and any text Facebook sent
has every secret the call knows removed first, so a message that echoes a token cannot show it.
"""

import http.client
import json
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Iterable
from dataclasses import dataclass
from typing import cast

from reelfactory.domain.errors import TemporaryError, ToolNotReadyError

LOGIN_AGAIN = "run `reel connect --facebook` again"
BAD_TOKEN_CODE = 190
NOT_ALLOWED_CODES = frozenset({10, *range(200, 300)})
HIDDEN = "…"


class UnreadableAnswerError(ToolNotReadyError):
    """A good (2xx) answer that is not a JSON object.

    Its own kind, because after a finish the owner must not be told to log in again: the finish
    may have gone through, and the channel settles that by asking for the status.
    """

    def __init__(self) -> None:
        super().__init__("Facebook's answer was not understood", LOGIN_AGAIN)


@dataclass(frozen=True)
class GraphAddresses:
    """Facebook's fixed address and version; tests point it at a pretend server."""

    base: str = "https://graph.facebook.com/v27.0"


GRAPH = GraphAddresses()


def get(
    address: str,
    query: dict[str, str],
    token: str | None,
    secrets: Iterable[str],
    timeout_seconds: float,
    what: str,
    refusal_hint: str = LOGIN_AGAIN,
) -> dict[str, object]:
    """GET `address` with the query; the token goes in the Authorization header, not the address.

    `secrets` are every secret value known to the caller; none of them may reach a message.
    """
    full = f"{address}?{urllib.parse.urlencode(query)}" if query else address
    request = urllib.request.Request(full, headers=_authorization(token))
    return send_request(request, secrets, timeout_seconds, what, refusal_hint)


def post_form(
    address: str,
    form: dict[str, str],
    token: str | None,
    secrets: Iterable[str],
    timeout_seconds: float,
    what: str,
    refusal_hint: str = LOGIN_AGAIN,
) -> dict[str, object]:
    """POST `form` to `address`, the token in the Authorization header, like `get`."""
    request = urllib.request.Request(
        address,
        data=urllib.parse.urlencode(form).encode(),
        method="POST",
        headers=_authorization(token),
    )
    return send_request(request, secrets, timeout_seconds, what, refusal_hint)


def send_request(
    request: urllib.request.Request,
    secrets: Iterable[str],
    timeout_seconds: float,
    what: str,
    refusal_hint: str = LOGIN_AGAIN,
) -> dict[str, object]:
    """Send one request and read Facebook's JSON answer; failures are told without any address."""
    try:
        with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
            return object_of(response.read())
    except urllib.error.HTTPError as error:
        raise error_of(error.code, error.read(), what, tuple(secrets), refusal_hint) from None
    except http.client.HTTPException, OSError:
        # OSError covers URLError, time-outs and refused or dropped connections.
        raise TemporaryError(
            "Facebook could not be reached (lost connection or time out)"
        ) from None


def _authorization(token: str | None) -> dict[str, str]:
    return {"Authorization": f"OAuth {token}"} if token else {}


def object_of(body: bytes) -> dict[str, object]:
    try:
        decoded = cast("object", json.loads(body))
    except ValueError:
        raise UnreadableAnswerError from None
    if not isinstance(decoded, dict):
        raise UnreadableAnswerError
    return cast("dict[str, object]", decoded)


def error_of(
    status: int,
    body: bytes,
    what: str,
    secrets: Iterable[str],
    refusal_hint: str = LOGIN_AGAIN,
) -> ToolNotReadyError | TemporaryError:
    """Facebook's refusal told by its code; a busy Facebook is temporary.

    `refusal_hint` is for any other refusal: what the owner should do about it.
    """
    if status >= 500 or status == 429:
        return TemporaryError(f"Facebook is busy (status {status})")
    code, message = _error_fields(body)
    said = without_secrets(message, secrets) or f"status {status}"
    if code == BAD_TOKEN_CODE:
        return ToolNotReadyError(
            f"Facebook refused {what}: the token was refused or has expired",
            f"copy a new token in Graph API Explorer and {LOGIN_AGAIN}",
        )
    if code in NOT_ALLOWED_CODES:
        return ToolNotReadyError(
            f"Facebook refused {what}: a permission is missing ({said})",
            f"tick every permission in Graph API Explorer, copy a new token, then {LOGIN_AGAIN}",
        )
    return ToolNotReadyError(f"Facebook refused {what} ({said})", refusal_hint)


def without_secrets(text: str, secrets: Iterable[str]) -> str:
    """`text` with every secret value replaced, whole, by an ellipsis."""
    for secret in sorted(secrets, key=len, reverse=True):
        if secret:
            text = text.replace(secret, HIDDEN)
    return text


def _error_fields(body: bytes) -> tuple[int | None, str]:
    try:
        detail = object_of(body).get("error")
    except ToolNotReadyError:
        return None, ""
    if not isinstance(detail, dict):
        return None, ""
    fields = cast("dict[str, object]", detail)
    code = fields.get("code")
    message = fields.get("message")
    return (
        code if isinstance(code, int) else None,
        message if isinstance(message, str) else "",
    )
