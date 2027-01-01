"""What the YouTube channel and the insights reader share: one web call and Google's token.

Both turn a refresh token into a short access token the same way, and both read answers the
same way, so the code lives once in this package. No message here holds a secret or an address.
"""

import http.client
import json
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from email.message import Message
from http.client import HTTPMessage
from typing import IO, cast

from reelfactory.adapters.youtube.login import LOGIN_AGAIN, error_of
from reelfactory.domain.errors import TemporaryError, ToolNotReadyError

CLIENT_NAMES = ("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET")


@dataclass(frozen=True)
class Reply:
    """One answer: its status, its headers (names in lower case) and its body."""

    status: int
    headers: dict[str, str]
    body: bytes


class DroppedError(Exception):
    """The connection was lost or timed out; only this package sees it."""


class _KeepRedirects(urllib.request.HTTPRedirectHandler):
    """Follows nothing: YouTube's 308 means "go on", not "look elsewhere"."""

    def redirect_request(
        self,
        req: urllib.request.Request,
        fp: IO[bytes],
        code: int,
        msg: str,
        headers: HTTPMessage,
        newurl: str,
    ) -> None:
        return None


_OPENER = urllib.request.build_opener(_KeepRedirects)


def exchange(request: urllib.request.Request, timeout_seconds: float) -> Reply:
    """Send one request; a refusal is a reply, a lost connection `DroppedError`."""
    try:
        with _OPENER.open(request, timeout=timeout_seconds) as response:
            return Reply(response.status, _lower(response.headers), response.read())
    except urllib.error.HTTPError as error:
        return Reply(error.code, _lower(error.headers), error.read())
    except http.client.HTTPException, OSError:
        # OSError covers URLError, time-outs and refused or dropped connections.
        raise DroppedError from None


def fresh_access_token(
    client_id: str | None,
    client_secret: str | None,
    refresh_token: str | None,
    token_address: str,
    timeout_seconds: float,
) -> str:
    """Trade the saved refresh token for an access token; a missing secret says what to fix."""
    missing = [
        name
        for name, value in zip(CLIENT_NAMES, (client_id, client_secret), strict=True)
        if not value
    ]
    if missing:
        raise ToolNotReadyError(
            f"{' and '.join(missing)} not set",
            f"put {' and '.join(f'{name}=...' for name in missing)} in the project's .env",
        )
    if not refresh_token:
        raise ToolNotReadyError("no YouTube login", "run `reel connect --youtube`")
    form = {
        "grant_type": "refresh_token",
        "refresh_token": refresh_token,
        "client_id": client_id or "",
        "client_secret": client_secret or "",
    }
    request = urllib.request.Request(
        token_address, data=urllib.parse.urlencode(form).encode(), method="POST"
    )
    try:
        reply = exchange(request, timeout_seconds)
    except DroppedError:
        raise TemporaryError("Google could not be reached (lost connection or time out)") from None
    if reply.status != 200:
        raise _token_refusal(reply)
    token = json_object(reply.body).get("access_token")
    if not isinstance(token, str) or not token:
        raise ToolNotReadyError("Google gave no access token", LOGIN_AGAIN)
    return token


def json_object(body: bytes) -> dict[str, object]:
    """A body that is not a JSON object gives {}: the callers then handle the missing field."""
    try:
        decoded = cast("object", json.loads(body))
    except ValueError:
        return {}
    return cast("dict[str, object]", decoded) if isinstance(decoded, dict) else {}


def reason_of(detail: dict[str, object]) -> str:
    """The first reason word of a Google error (`errors[0].reason`), or "" when none."""
    problems = detail.get("errors")
    if isinstance(problems, list) and problems:
        first = cast("object", problems[0])
        if isinstance(first, dict):
            reason = cast("dict[str, object]", first).get("reason")
            if isinstance(reason, str):
                return reason
    return ""


def _lower(headers: Message) -> dict[str, str]:
    return {name.lower(): value for name, value in headers.items()}


def _token_refusal(reply: Reply) -> ToolNotReadyError | TemporaryError:
    detail = json_object(reply.body)
    if detail.get("error") == "invalid_grant":
        return ToolNotReadyError("the YouTube login has ended", LOGIN_AGAIN)
    return error_of(
        reply.status,
        reply.body,
        "the YouTube login",
        f"check YOUTUBE_CLIENT_ID and YOUTUBE_CLIENT_SECRET in the project's .env, "
        f"then {LOGIN_AGAIN}",
    )
