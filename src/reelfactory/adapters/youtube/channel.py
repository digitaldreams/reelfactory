"""The YouTube channel: uploads a reel as a private draft, or private with a time (B123, B125).

The upload is YouTube's resumable one: one call starts a session and gives its address, then the
file goes in pieces read from the disk, so a long reel is never held whole in memory. After a
lost connection or a busy answer the adapter asks the session how much arrived and goes on from
there. Once the session has started it is never started again, so a drop after the last byte
cannot make a second video. An expired session stops the export: the owner runs it again.

The thumbnail goes after that, in a call of its own: YouTube may drop a Short's thumbnail that
comes before it has finished processing the video, so the adapter waits for that first (B126).

Nothing here reads files or the environment: the wiring hands in the keys. No message holds a
secret, the session address (it holds an upload id) or any address at all.
"""

import http.client
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from email.message import Message
from http.client import HTTPMessage
from pathlib import Path
from typing import IO, cast

from reelfactory.adapters.youtube.login import (
    GOOGLE,
    LOGIN_AGAIN,
    GoogleAddresses,
    error_of,
    who_is_logged_in,
)
from reelfactory.domain.errors import TemporaryError, ToolNotReadyError, UnknownError
from reelfactory.domain.export import Account
from reelfactory.domain.post import PostText, YoutubeText
from reelfactory.domain.profile import ExportSettings

UPLOAD_START = (
    "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status"
)
STUDIO_LINK = "https://studio.youtube.com/video/{id}/edit"
PIECE_STEP = 256 * 1024  # Google needs every piece but the last to be a multiple of this
DEFAULT_PIECE_BYTES = 8 * 1024 * 1024
BUSY_STATUSES = frozenset({500, 502, 503, 504})
DONE_STATUSES = frozenset({200, 201})
QUOTA_REASONS = frozenset({"quotaExceeded", "uploadLimitExceeded"})
CLIENT_NAMES = ("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET")
LONGEST_MESSAGE = 300
LOOK_IN_STUDIO = "look in YouTube Studio before running `reel export` again"
CHECK_TEXT = "check the video's text and settings"
CHECK_VERIFIED = "a channel must be verified at youtube.com/verify before it may set thumbnails"
PICTURE_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}


@dataclass(frozen=True)
class _Reply:
    """One answer: its status, its headers (names in lower case) and its body."""

    status: int
    headers: dict[str, str]
    body: bytes


class _DroppedError(Exception):
    """The connection was lost or timed out; only this module sees it."""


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


class YoutubeChannel:
    """Sends reels to the one YouTube channel of the login saved by `reel connect --youtube`."""

    def __init__(
        self,
        client_id: str | None,
        client_secret: str | None,
        refresh_token: str | None,
        settings: ExportSettings,
        language: str,
        addresses: GoogleAddresses = GOOGLE,
        upload_address: str = UPLOAD_START,
        piece_bytes: int = DEFAULT_PIECE_BYTES,
        timeout_seconds: float = 60,
        asks: int = 5,
        wait_seconds: float = 2,
        poll_seconds: float = 5,
        longest_processing_seconds: float = 600,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        """`language` is the page's language code: what the video speaks and its text is in.

        `sleep` is only for tests, so the waits between asks need not really happen.
        """
        if piece_bytes <= 0 or piece_bytes % PIECE_STEP:
            raise ValueError(f"a piece must be a multiple of {PIECE_STEP} bytes")
        self._client_id = client_id
        self._client_secret = client_secret
        self._refresh_token = refresh_token
        self._settings = settings
        self._language = language
        self._addresses = addresses
        self._upload_address = upload_address
        self._piece_bytes = piece_bytes
        self._timeout = timeout_seconds
        self._asks = asks
        self._wait_seconds = wait_seconds
        self._poll_seconds = poll_seconds
        self._longest_processing = longest_processing_seconds
        self._sleep = sleep

    def who_is_logged_in(self) -> Account:
        return who_is_logged_in(self._fresh_access_token(), self._addresses.channel, self._timeout)

    def send(self, video: Path, post: PostText, at: datetime | None) -> str:
        if at is not None and at.tzinfo is None:
            raise ValueError("the time to publish must be timezone-aware")
        if post.youtube is None:
            raise UnknownError("the post has no YouTube text")
        access_token = self._fresh_access_token()
        try:
            size = video.stat().st_size
        except OSError as error:
            raise UnknownError(f"the video file cannot be read ({type(error).__name__})") from None
        session = self._start_session(access_token, size, self._fields(post.youtube, at))
        video_id = self._upload_pieces(session, access_token, video, size)
        return STUDIO_LINK.format(id=video_id)

    def set_thumbnail(self, link: str, picture: Path) -> None:
        before, after = STUDIO_LINK.split("{id}")
        video_id = urllib.parse.quote(link.removeprefix(before).removesuffix(after), safe="")
        try:
            image = picture.read_bytes()
        except OSError as error:
            raise UnknownError(f"the picture cannot be read ({type(error).__name__})") from None
        access_token = self._fresh_access_token()
        self._wait_until_processed(access_token, video_id)
        request = urllib.request.Request(
            f"{self._addresses.thumbnail}&videoId={video_id}",
            data=image,
            method="POST",
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Type": PICTURE_TYPES.get(
                    picture.suffix.lower(), "application/octet-stream"
                ),
            },
        )
        try:
            reply = self._exchange(request)
        except _DroppedError:
            raise TemporaryError(
                "YouTube could not be reached (lost connection or time out)"
            ) from None
        if reply.status != 200:
            raise _youtube_refusal(reply, "the thumbnail", CHECK_VERIFIED)

    def _wait_until_processed(self, access_token: str, video_id: str) -> None:
        """Ask until YouTube has processed the video; a lost or busy answer counts as "not yet"."""
        waited = 0.0
        while True:
            status = self._processing_status(access_token, video_id)
            if status == "succeeded":
                return
            if status in {"failed", "terminated"}:
                raise UnknownError(f"YouTube could not process the video ({status})")
            if waited >= self._longest_processing:
                minutes = round(self._longest_processing / 60)
                raise TemporaryError(
                    f"YouTube was still processing the video after {minutes} minutes"
                )
            self._sleep(self._poll_seconds)
            waited += self._poll_seconds

    def _processing_status(self, access_token: str, video_id: str) -> str:
        """YouTube's own word for how far it is, or "" when it gave none this time."""
        request = urllib.request.Request(
            f"{self._addresses.processing}&id={video_id}",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        try:
            reply = self._exchange(request)
        except _DroppedError:
            return ""
        if reply.status in BUSY_STATUSES:
            return ""
        if reply.status != 200:
            raise _youtube_refusal(reply, "to say if the video is processed", LOGIN_AGAIN)
        return _processing_word(reply.body)

    def _fields(self, text: YoutubeText, at: datetime | None) -> dict[str, object]:
        """The video's fields; `private` is always sent because a missing one means public."""
        status: dict[str, object] = {
            "privacyStatus": "private",
            "selfDeclaredMadeForKids": self._settings.made_for_kids,
            "containsSyntheticMedia": self._settings.ai_label,
        }
        if at is not None:
            status["publishAt"] = at.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        return {
            "snippet": {
                "title": text.title,
                "description": text.description,
                "tags": list(text.tags),
                "categoryId": str(self._settings.youtube_category),
                "defaultLanguage": self._language,  # of the title and the description
                "defaultAudioLanguage": self._language,  # of the voice: Studio's "video language"
            },
            "status": status,
        }

    def _fresh_access_token(self) -> str:
        missing = [
            name
            for name, value in zip(
                CLIENT_NAMES, (self._client_id, self._client_secret), strict=True
            )
            if not value
        ]
        if missing:
            raise ToolNotReadyError(
                f"{' and '.join(missing)} not set",
                f"put {' and '.join(f'{name}=...' for name in missing)} in the project's .env",
            )
        if not self._refresh_token:
            raise ToolNotReadyError("no YouTube login", "run `reel connect --youtube`")
        form = {
            "grant_type": "refresh_token",
            "refresh_token": self._refresh_token,
            "client_id": self._client_id or "",
            "client_secret": self._client_secret or "",
        }
        request = urllib.request.Request(
            self._addresses.token, data=urllib.parse.urlencode(form).encode(), method="POST"
        )
        try:
            reply = self._exchange(request)
        except _DroppedError:
            raise TemporaryError(
                "Google could not be reached (lost connection or time out)"
            ) from None
        if reply.status != 200:
            raise _token_refusal(reply)
        token = _json_object(reply.body).get("access_token")
        if not isinstance(token, str) or not token:
            raise ToolNotReadyError("Google gave no access token", LOGIN_AGAIN)
        return token

    def _start_session(self, access_token: str, size: int, fields: dict[str, object]) -> str:
        request = urllib.request.Request(
            self._upload_address,
            data=json.dumps(fields, ensure_ascii=False).encode("utf-8"),
            method="POST",
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json; charset=UTF-8",
                "X-Upload-Content-Length": str(size),
                "X-Upload-Content-Type": "video/mp4",
            },
        )
        try:
            reply = self._exchange(request)
        except _DroppedError:
            raise TemporaryError(
                "YouTube could not be reached (lost connection or time out)"
            ) from None
        if reply.status != 200:
            raise _youtube_refusal(reply)
        session = reply.headers.get("location")
        if not session:
            raise ToolNotReadyError("YouTube gave no place to send the video to", "try again")
        return session

    def _upload_pieces(self, session: str, access_token: str, video: Path, size: int) -> str:
        """Send the file piece by piece and return the new video's id."""
        offset = 0
        trouble = 0
        with video.open("rb") as handle:
            while True:
                handle.seek(offset)
                piece = handle.read(self._piece_bytes)
                reply = self._try_put(session, access_token, piece, offset, size)
                asked = False
                while reply is None or reply.status in BUSY_STATUSES:
                    trouble = self._wait_or_give_up(trouble)
                    reply = self._try_put(session, access_token, b"", None, size)
                    asked = True
                if reply.status in DONE_STATUSES:
                    return _video_id(reply)
                received = self._received(reply, size)
                if received > offset:
                    trouble = 0
                elif not asked:
                    trouble = self._wait_or_give_up(trouble)
                offset = received

    def _wait_or_give_up(self, trouble: int) -> int:
        trouble += 1
        if trouble > self._asks:
            raise TemporaryError(
                f"YouTube could not be reached during the upload; {LOOK_IN_STUDIO}"
            )
        self._sleep(self._wait_seconds * 2 ** (trouble - 1))
        return trouble

    def _try_put(
        self, session: str, access_token: str, data: bytes, offset: int | None, size: int
    ) -> _Reply | None:
        """One piece, or with `offset` None the ask "how much arrived"; None when it dropped."""
        if offset is None:
            content_range = f"bytes */{size}"
        else:
            content_range = f"bytes {offset}-{offset + len(data) - 1}/{size}"
        request = urllib.request.Request(
            session,
            data=data,
            method="PUT",
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Length": str(len(data)),
                "Content-Range": content_range,
                "Content-Type": "video/mp4",
            },
        )
        try:
            return self._exchange(request)
        except _DroppedError:
            return None

    def _received(self, reply: _Reply, size: int) -> int:
        """Where to go on from, after a 308; any other answer ends the upload."""
        if reply.status == 404:
            raise ToolNotReadyError(
                "the upload stopped and its address expired", "run `reel export` again"
            )
        if reply.status != 308:
            raise _youtube_refusal(reply)
        held = reply.headers.get("range")
        if held is None:
            return 0
        last = held.removeprefix("bytes=").partition("-")[2]
        if not last.isdigit() or int(last) + 1 >= size:
            raise ToolNotReadyError(
                "YouTube's answer about the upload was not understood", LOOK_IN_STUDIO
            )
        return int(last) + 1

    def _exchange(self, request: urllib.request.Request) -> _Reply:
        """Send one request; a refusal is a reply, a lost connection `_DroppedError`."""
        try:
            with _OPENER.open(request, timeout=self._timeout) as response:
                return _Reply(response.status, _lower(response.headers), response.read())
        except urllib.error.HTTPError as error:
            return _Reply(error.code, _lower(error.headers), error.read())
        except http.client.HTTPException, OSError:
            # OSError covers URLError, time-outs and refused or dropped connections.
            raise _DroppedError from None


def _lower(headers: Message) -> dict[str, str]:
    return {name.lower(): value for name, value in headers.items()}


def _json_object(body: bytes) -> dict[str, object]:
    """A body that is not a JSON object gives {}: the callers then handle the missing field."""
    try:
        decoded = cast("object", json.loads(body))
    except ValueError:
        return {}
    return cast("dict[str, object]", decoded) if isinstance(decoded, dict) else {}


def _video_id(reply: _Reply) -> str:
    identifier = _json_object(reply.body).get("id")
    if not isinstance(identifier, str) or not identifier:
        raise UnknownError("YouTube said the video arrived but gave no id; look in YouTube Studio")
    return identifier


def _token_refusal(reply: _Reply) -> ToolNotReadyError | TemporaryError:
    detail = _json_object(reply.body)
    if detail.get("error") == "invalid_grant":
        return ToolNotReadyError("the YouTube login has ended", LOGIN_AGAIN)
    return error_of(
        reply.status,
        reply.body,
        "the YouTube login",
        f"check YOUTUBE_CLIENT_ID and YOUTUBE_CLIENT_SECRET in the project's .env, "
        f"then {LOGIN_AGAIN}",
    )


def _processing_word(body: bytes) -> str:
    """`items[0].processingDetails.processingStatus`, or "" when any part is not there."""
    items = _json_object(body).get("items")
    if not isinstance(items, list) or not items:
        return ""
    first = cast("object", items[0])
    if not isinstance(first, dict):
        return ""
    details = cast("dict[str, object]", first).get("processingDetails")
    if not isinstance(details, dict):
        return ""
    status = cast("dict[str, object]", details).get("processingStatus")
    return status if isinstance(status, str) else ""


def _youtube_refusal(
    reply: _Reply, what: str = "the upload", hint: str = CHECK_TEXT
) -> ToolNotReadyError | TemporaryError:
    """YouTube's refusal by its own words (they hold no secret); a busy YouTube is temporary."""
    if reply.status >= 500 or reply.status == 429:
        return TemporaryError(f"YouTube is busy (status {reply.status})")
    if reply.status == 401:
        return ToolNotReadyError("the YouTube login has ended", LOGIN_AGAIN)
    error = _json_object(reply.body).get("error")
    detail = cast("dict[str, object]", error) if isinstance(error, dict) else {}
    reason = _reason_of(detail)
    if reply.status == 403 and reason in QUOTA_REASONS:
        return ToolNotReadyError("YouTube's daily upload limit is reached", "try again tomorrow")
    message = detail.get("message")
    said = message[:LONGEST_MESSAGE] if isinstance(message, str) else f"status {reply.status}"
    if reason:
        said = f"{reason}: {said}"
    return ToolNotReadyError(f"YouTube refused {what} ({said})", hint)


def _reason_of(detail: dict[str, object]) -> str:
    problems = detail.get("errors")
    if isinstance(problems, list) and problems:
        first = cast("object", problems[0])
        if isinstance(first, dict):
            reason = cast("dict[str, object]", first).get("reason")
            if isinstance(reason, str):
                return reason
    return ""
