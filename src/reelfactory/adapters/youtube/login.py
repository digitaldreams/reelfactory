"""The YouTube login: Google's installed-app flow with PKCE and `state` (B123).

The browser opens Google's page; Google answers on a one-use server here on 127.0.0.1; the
code in that answer is traded for a refresh token. Nothing here reads files or the environment.

Every secret (client id and secret, code, verifier, tokens) stays out of every message: the
authorization address holds the client id, so it is never shown, and a failed web call is
described by its status or its kind, never by the text urllib gives, which can hold an address.
"""

import base64
import hashlib
import http.client
import json
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from collections.abc import Callable
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import cast

from reelfactory.domain.errors import TemporaryError, ToolNotReadyError
from reelfactory.domain.export import Account

SCOPE_NAMES = (
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/yt-analytics.readonly",
)
SCOPES = " ".join(SCOPE_NAMES)
LOGIN_AGAIN = "run `reel connect --youtube` again"
CHECK_CLIENT = "check YOUTUBE_CLIENT_ID and YOUTUBE_CLIENT_SECRET in the project's .env"
ANSWER_PAGE = (
    b"<html><body><p>You can close this tab and go back to the terminal.</p></body></html>"
)


@dataclass(frozen=True)
class GoogleAddresses:
    """Google's fixed addresses; tests point them at a pretend server."""

    authorization: str = "https://accounts.google.com/o/oauth2/v2/auth"
    token: str = "https://oauth2.googleapis.com/token"
    channel: str = "https://www.googleapis.com/youtube/v3/channels?part=snippet&mine=true"
    processing: str = "https://www.googleapis.com/youtube/v3/videos?part=processingDetails"
    thumbnail: str = "https://www.googleapis.com/upload/youtube/v3/thumbnails/set?uploadType=media"
    videos: str = "https://www.googleapis.com/youtube/v3/videos?part=status,statistics,snippet"
    playlist_items: str = (
        "https://www.googleapis.com/youtube/v3/playlistItems"
        "?part=snippet,contentDetails&maxResults=50"
    )
    reports: str = "https://youtubeanalytics.googleapis.com/v2/reports"


GOOGLE = GoogleAddresses()


@dataclass(frozen=True)
class Login:
    """What a good login gives: the refresh token to save, and the channel it belongs to."""

    refresh_token: str
    account: Account


@dataclass(frozen=True)
class _Answer:
    """What Google's page sent back to the browser address: the query values."""

    values: dict[str, str]


class _AnswerServer(HTTPServer):
    """Takes the one answer on `/` and ignores other paths such as `/favicon.ico`."""

    def __init__(self) -> None:
        super().__init__(("127.0.0.1", 0), _AnswerHandler)
        self.answer: _Answer | None = None

    @property
    def redirect_uri(self) -> str:
        return f"http://127.0.0.1:{self.server_port}"


class _AnswerHandler(BaseHTTPRequestHandler):
    timeout = 10  # a connection that sends nothing must not hold the wait past its limit

    def do_GET(self) -> None:
        server = cast("_AnswerServer", self.server)
        parts = urllib.parse.urlsplit(self.path)
        if parts.path != "/":
            self.send_error(404)
            return
        pairs = urllib.parse.parse_qsl(parts.query)
        server.answer = _Answer({name: value for name, value in pairs})
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(ANSWER_PAGE)))
        self.end_headers()
        self.wfile.write(ANSWER_PAGE)

    def log_message(self, format: str, *args: object) -> None:
        """Keep the terminal free of the server's log lines (they hold the code)."""


def log_in(
    client_id: str,
    client_secret: str,
    open_browser: Callable[[str], bool] = webbrowser.open,
    addresses: GoogleAddresses = GOOGLE,
    wait_seconds: float = 300,
    timeout_seconds: float = 30,
) -> Login:
    """Run the whole login and return the refresh token and the channel (B123, B125)."""
    verifier = secrets.token_urlsafe(64)
    state = secrets.token_urlsafe(32)
    with _AnswerServer() as server:
        authorization = _authorization_address(
            addresses.authorization, client_id, server.redirect_uri, verifier, state
        )
        if not open_browser(authorization):
            raise ToolNotReadyError(
                "the browser could not be opened",
                "open a browser on this Mac, then run `reel connect --youtube` again",
            )
        answer = _wait_for_answer(server, wait_seconds)
    code = _code_of(answer, state)
    tokens = _exchange(
        addresses.token,
        {
            "code": code,
            "client_id": client_id,
            "client_secret": client_secret,
            "redirect_uri": server.redirect_uri,
            "grant_type": "authorization_code",
            "code_verifier": verifier,
        },
        timeout_seconds,
    )
    refresh_token = tokens.get("refresh_token")
    access_token = tokens.get("access_token")
    if not isinstance(refresh_token, str) or not refresh_token or not isinstance(access_token, str):
        raise ToolNotReadyError(
            "Google gave no refresh token",
            f"remove this app in your Google account's third-party access, then {LOGIN_AGAIN}",
        )
    _require_every_scope(tokens.get("scope"))
    account = who_is_logged_in(access_token, addresses.channel, timeout_seconds)
    return Login(refresh_token, account)


def _require_every_scope(granted: object) -> None:
    """Stop the login when the owner left a permission unticked: nothing is saved then."""
    given = set(granted.split()) if isinstance(granted, str) else set()
    missing = [name.rsplit("/", 1)[1] for name in SCOPE_NAMES if name not in given]
    if missing:
        raise ToolNotReadyError(
            f"Google did not grant every permission (missing: {', '.join(missing)})",
            f"tick every box on Google's page, then {LOGIN_AGAIN}",
        )


def who_is_logged_in(
    access_token: str, channel_address: str = GOOGLE.channel, timeout_seconds: float = 30
) -> Account:
    """The channel this access token belongs to (T20.3b reuses it to check the channel)."""
    request = urllib.request.Request(
        channel_address, headers={"Authorization": f"Bearer {access_token}"}
    )
    reply = _call(request, timeout_seconds, "the channel lookup", LOGIN_AGAIN)
    items = reply.get("items")
    if not isinstance(items, list) or not items:
        raise ToolNotReadyError(
            "this Google account has no YouTube channel",
            "make a YouTube channel in this Google account, then " + LOGIN_AGAIN,
        )
    first = cast("object", items[0])
    return _account_of(first)


def _account_of(item: object) -> Account:
    if isinstance(item, dict):
        fields = cast("dict[str, object]", item)
        snippet = fields.get("snippet")
        identifier = fields.get("id")
        if isinstance(snippet, dict) and isinstance(identifier, str):
            title = cast("dict[str, object]", snippet).get("title")
            if isinstance(title, str) and title and identifier:
                return Account(id=identifier, name=title)
    raise ToolNotReadyError("Google's channel answer was not understood", LOGIN_AGAIN)


def _authorization_address(
    base: str, client_id: str, redirect_uri: str, verifier: str, state: str
) -> str:
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode("ascii")).digest())
    query = urllib.parse.urlencode(
        {
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": SCOPES,
            "code_challenge": challenge.decode("ascii").rstrip("="),
            "code_challenge_method": "S256",
            "state": state,
            "access_type": "offline",
            "prompt": "consent",
        }
    )
    return f"{base}?{query}"


def _wait_for_answer(server: _AnswerServer, wait_seconds: float) -> _Answer:
    """Serve requests until the answer on `/` comes, or the time is up."""
    deadline = time.monotonic() + wait_seconds
    while server.answer is None:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TemporaryError(f"no answer came from the browser in time; {LOGIN_AGAIN}")
        server.timeout = remaining
        server.handle_request()
    return server.answer


def _code_of(answer: _Answer, state: str) -> str:
    """The code of a good answer; a refusal, a wrong state or a missing code stops the login."""
    if "error" in answer.values:
        raise ToolNotReadyError("the login was refused in the browser", LOGIN_AGAIN)
    given_state = answer.values.get("state", "")
    if not secrets.compare_digest(given_state.encode(), state.encode()):
        raise ToolNotReadyError(
            "the answer did not match this login (wrong state), so it was refused", LOGIN_AGAIN
        )
    code = answer.values.get("code")
    if not code:
        raise ToolNotReadyError("the browser's answer held no code", LOGIN_AGAIN)
    return code


def _exchange(
    token_address: str, form: dict[str, str], timeout_seconds: float
) -> dict[str, object]:
    request = urllib.request.Request(token_address, data=urllib.parse.urlencode(form).encode())
    return _call(request, timeout_seconds, "the login", f"{CHECK_CLIENT}, then {LOGIN_AGAIN}")


def _call(
    request: urllib.request.Request, timeout_seconds: float, what: str, refused_hint: str
) -> dict[str, object]:
    """Send one request and return the JSON object; every failure is told without any address.

    `what` names the job for a refusal ("the login"), `refused_hint` is the next step then.
    """
    try:
        with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
            return _object_of(response.read())
    except urllib.error.HTTPError as error:
        raise error_of(error.code, error.read(), what, refused_hint) from None
    except http.client.HTTPException, OSError:
        # OSError covers URLError, time-outs and refused or dropped connections.
        raise TemporaryError("Google could not be reached (lost connection or time out)") from None


def _object_of(body: bytes) -> dict[str, object]:
    try:
        decoded = cast("object", json.loads(body))
    except ValueError:
        raise ToolNotReadyError("Google's answer was not understood", LOGIN_AGAIN) from None
    if not isinstance(decoded, dict):
        raise ToolNotReadyError("Google's answer was not understood", LOGIN_AGAIN)
    return cast("dict[str, object]", decoded)


def error_of(status: int, body: bytes, what: str, hint: str) -> ToolNotReadyError | TemporaryError:
    """Google's refusal by its `error` and description only; a busy Google is temporary."""
    if status >= 500 or status == 429:
        return TemporaryError(f"Google is busy (status {status})")
    try:
        detail = _object_of(body)
    except ToolNotReadyError:
        detail = {}
    code = _text(detail.get("error"))
    description = _text(detail.get("error_description"))
    said = ": ".join(part for part in (code, description) if part) or f"status {status}"
    return ToolNotReadyError(f"Google refused {what} ({said})", hint)


def _text(value: object) -> str:
    return value if isinstance(value, str) else ""
