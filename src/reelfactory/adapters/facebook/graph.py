"""One web call to Facebook's Graph API, and how its refusals are read (B124, B125).

The channel's upload reuses this module. A failed call is told by status or kind only: never by
the text urllib gives (it can hold an address with a token in the query), and any text Facebook sent
has every secret the call knows removed first, so a message that echoes a token cannot show it.
"""

import http.client
import json
import mimetypes
import secrets as random_source
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Iterable
from dataclasses import dataclass
from typing import cast

from reelfactory.domain.errors import TemporaryError, ToolNotReadyError
from reelfactory.domain.export import Account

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


class GraphRefusalError(ToolNotReadyError):
    """A refusal Facebook gave with an error code; the code and subcode stay for whoever asked.

    The insights read them: code 100 with subcode 33 says a video is gone, and code 100 alone
    says one metric is no longer valid.
    """

    def __init__(self, message: str, fix_hint: str, code: int | None, subcode: int | None) -> None:
        super().__init__(message, fix_hint)
        self.code = code
        self.subcode = subcode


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


def post_picture(
    address: str,
    fields: dict[str, str],
    picture_field: str,
    picture_name: str,
    picture: bytes,
    token: str | None,
    secrets: Iterable[str],
    timeout_seconds: float,
    what: str,
    refusal_hint: str = LOGIN_AGAIN,
) -> dict[str, object]:
    """POST `fields` and one picture file as `multipart/form-data`, the token in the header.

    The body is built here, byte by byte, with no library: the picture's bytes are never
    changed, the file name is escaped, and the boundary is chosen so it is not in the picture.
    """
    boundary = _boundary_not_in(picture, *fields.values())
    body = _multipart_body(boundary, fields, picture_field, picture_name, picture)
    request = urllib.request.Request(
        address,
        data=body,
        method="POST",
        headers={
            **_authorization(token),
            "Content-Type": f"multipart/form-data; boundary={boundary}",
        },
    )
    return send_request(request, secrets, timeout_seconds, what, refusal_hint)


def _boundary_not_in(*contents: bytes | str) -> str:
    """A random boundary that none of the parts contains, so no part can end the body early."""
    encoded = [part if isinstance(part, bytes) else part.encode() for part in contents]
    while True:
        boundary = f"reelfactory-{random_source.token_hex(16)}"
        if not any(boundary.encode() in part for part in encoded):
            return boundary


def _multipart_body(
    boundary: str,
    fields: dict[str, str],
    picture_field: str,
    picture_name: str,
    picture: bytes,
) -> bytes:
    parts: list[bytes] = []
    for name, value in fields.items():
        parts.append(
            f'--{boundary}\r\nContent-Disposition: form-data; name="{_escaped(name)}"\r\n\r\n'
            f"{value}\r\n".encode()
        )
    kind = mimetypes.guess_type(picture_name)[0] or "application/octet-stream"
    parts.append(
        f'--{boundary}\r\nContent-Disposition: form-data; name="{_escaped(picture_field)}"; '
        f'filename="{_escaped(picture_name)}"\r\nContent-Type: {kind}\r\n\r\n'.encode()
    )
    parts.append(picture)
    parts.append(f"\r\n--{boundary}--\r\n".encode())
    return b"".join(parts)


def _escaped(text: str) -> str:
    """A name inside a quoted header value: quotes, backslashes and line breaks cannot end it."""
    return text.replace("\\", "\\\\").replace('"', '\\"').replace("\r", "%0D").replace("\n", "%0A")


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
    code, subcode, message = _error_fields(body)
    said = without_secrets(message, secrets) or f"status {status}"
    if code == BAD_TOKEN_CODE:
        return GraphRefusalError(
            f"Facebook refused {what}: the token was refused or has expired",
            f"copy a new token in Graph API Explorer and {LOGIN_AGAIN}",
            code,
            subcode,
        )
    if code in NOT_ALLOWED_CODES:
        return GraphRefusalError(
            f"Facebook refused {what}: a permission is missing ({said})",
            f"tick every permission in Graph API Explorer, copy a new token, then {LOGIN_AGAIN}",
            code,
            subcode,
        )
    return GraphRefusalError(f"Facebook refused {what} ({said})", refusal_hint, code, subcode)


def without_secrets(text: str, secrets: Iterable[str]) -> str:
    """`text` with every secret value replaced, whole, by an ellipsis."""
    for secret in sorted(secrets, key=len, reverse=True):
        if secret:
            text = text.replace(secret, HIDDEN)
    return text


def _error_fields(body: bytes) -> tuple[int | None, int | None, str]:
    try:
        detail = object_of(body).get("error")
    except ToolNotReadyError:
        return None, None, ""
    if not isinstance(detail, dict):
        return None, None, ""
    fields = cast("dict[str, object]", detail)
    code = fields.get("code")
    subcode = fields.get("error_subcode")
    message = fields.get("message")
    return (
        code if isinstance(code, int) else None,
        subcode if isinstance(subcode, int) else None,
        message if isinstance(message, str) else "",
    )


def page_of_token(token: str, base: str, timeout_seconds: float) -> Account:
    """A Page token's `/me` is the Page itself: its id and name.

    Shared by the channel and the insights, so both ask the same question the same way.
    """
    reply = get(
        f"{base}/me",
        {"fields": "id,name"},
        token,
        [token],
        timeout_seconds,
        "the Page check",
    )
    identifier = reply.get("id")
    name = reply.get("name")
    if not (isinstance(identifier, str) and identifier and isinstance(name, str) and name):
        raise ToolNotReadyError("Facebook did not say which Page this is", LOGIN_AGAIN)
    return Account(id=identifier, name=name)


def phase_of(reply: dict[str, object], name: str) -> dict[str, object]:
    """One phase of the status answer; {} when it is absent or not an object."""
    status = reply.get("status")
    if not isinstance(status, dict):
        return {}
    phase = cast("dict[str, object]", status).get(name)
    return cast("dict[str, object]", phase) if isinstance(phase, dict) else {}
