"""The Facebook channel: uploads a reel as a draft, or scheduled for a time (B124, B125).

Facebook's Reels upload has three steps: start (gives a video id and an upload address), send
(the bytes, read from the disk so a long reel is never held whole in memory) and finish (the
text, the AI label and the state). After a lost connection during the send, the adapter asks
how many bytes arrived and goes on from there. Finish is sent once and never repeated: it
makes the video, so an answer that got lost may hide a video that exists. Facebook then
processes the video; the adapter asks until it is done, within a time limit. The cover picture
is a call of its own, made after that (README 154).

Nothing here reads files or the environment: the wiring hands in the token. No message holds the
token or the upload address (it holds the video id and may hold more); Facebook's own words have
both removed.
"""

import time
import urllib.request
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import cast

from reelfactory.adapters.facebook.graph import (
    GRAPH,
    LOGIN_AGAIN,
    NOT_ALLOWED_CODES,
    GraphAddresses,
    GraphRefusalError,
    UnreadableAnswerError,
    get,
    page_of_token,
    phase_of,
    post_form,
    post_picture,
    send_request,
    without_secrets,
)
from reelfactory.domain.errors import (
    ReelfactoryError,
    TemporaryError,
    ToolNotReadyError,
    UnknownError,
)
from reelfactory.domain.export import Account, Arrival
from reelfactory.domain.post import Destination, PostText
from reelfactory.domain.profile import ExportSettings

REEL_LINK = "https://www.facebook.com/reel/{id}"
LOOK_IN_SUITE = "look in Meta Business Suite before trying again"
CONNECT = "run `reel connect --facebook`"
# Meta's guide writes both: "completed" in its table, "complete" in an example.
PHASE_DONE = frozenset({"complete", "completed"})
CHECK_THUMBNAIL = "the reel itself arrived and is not sent again"
CHECK_VIDEO = "check the video and the text against Facebook's limits, then run `reel export` again"


class FacebookChannel:
    """Sends reels to the one Facebook Page of the token saved by `reel connect --facebook`."""

    def __init__(
        self,
        page_token: str | None,
        settings: ExportSettings,
        addresses: GraphAddresses = GRAPH,
        timeout_seconds: float = 60,
        asks: int = 5,
        wait_seconds: float = 2,
        processing_limit_seconds: float = 600,
        poll_seconds: float = 5,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        """`sleep` and `clock` are only for tests, so waits need not really happen."""
        self._token = page_token
        self._settings = settings
        self._addresses = addresses
        self._timeout = timeout_seconds
        self._asks = asks
        self._wait_seconds = wait_seconds
        self._processing_limit = processing_limit_seconds
        self._poll_seconds = poll_seconds
        self._sleep = sleep
        self._clock = clock

    def who_is_logged_in(self) -> Account:
        """A Page token's `/me` is the Page itself."""
        token = self._ready_token()
        return page_of_token(token, self._addresses.base, self._timeout)

    def send(self, video: Path, post: PostText, at: datetime | None) -> Arrival:
        if at is not None and at.tzinfo is None:
            raise ValueError("the time to publish must be timezone-aware")
        if post.facebook is None:
            raise UnknownError("the post has no Facebook text")
        token = self._ready_token()
        try:
            size = video.stat().st_size
        except OSError as error:
            raise UnknownError(f"the video file cannot be read ({type(error).__name__})") from None
        video_id, upload_url = self._start(token)
        secrets = [token, upload_url]
        self._upload(video, size, video_id, upload_url, token, secrets)
        self._finish(video_id, post.facebook, at, token, secrets)
        self._wait_until_processed(video_id, token, secrets)
        return Arrival(video_id=video_id, link=REEL_LINK.format(id=video_id))

    def set_thumbnail(self, video_id: str, picture: Path) -> None:
        """Make `picture` the reel's cover, the preferred one (README 154).

        Not proven against the real Facebook for a draft or scheduled reel (gate 22). The
        picture goes in one request; a refusal or a lost connection is told, never repeated.
        """
        token = self._ready_token()
        try:
            data = picture.read_bytes()
        except OSError as error:
            raise UnknownError(
                f"the thumbnail file {picture.name} cannot be read ({type(error).__name__})"
            ) from None
        try:
            reply = post_picture(
                f"{self._addresses.base}/{video_id}/thumbnails",
                {"is_preferred": "true"},
                "source",
                picture.name,
                data,
                token,
                [token],
                self._timeout,
                "the thumbnail",
                CHECK_THUMBNAIL,
            )
        except GraphRefusalError as error:
            if error.code in NOT_ALLOWED_CODES:
                raise _missing_thumbnail_permission(error) from None
            raise
        if reply.get("success") is not True:
            raise ToolNotReadyError("Facebook did not accept the thumbnail", CHECK_THUMBNAIL)

    def _ready_token(self) -> str:
        if not self._token:
            raise ToolNotReadyError("no Facebook login", CONNECT)
        return self._token

    def _reels_address(self) -> str:
        page_id = self._settings.channel_id_for(Destination.FACEBOOK)
        return f"{self._addresses.base}/{page_id}/video_reels"

    def _start(self, token: str) -> tuple[str, str]:
        reply = post_form(
            self._reels_address(),
            {"upload_phase": "start"},
            token,
            [token],
            self._timeout,
            "the upload",
            CHECK_VIDEO,
        )
        video_id = reply.get("video_id")
        upload_url = reply.get("upload_url")
        if not (
            isinstance(video_id, str) and video_id and isinstance(upload_url, str) and upload_url
        ):
            raise ToolNotReadyError(
                "Facebook gave no place to send the video to", "run `reel export` again"
            )
        return video_id, upload_url

    def _upload(
        self,
        video: Path,
        size: int,
        video_id: str,
        upload_url: str,
        token: str,
        secrets: list[str],
    ) -> None:
        """Send the bytes; after a drop ask where Facebook stopped and go on from there."""
        offset = 0
        trouble = 0
        while offset < size:
            try:
                self._send_from(video, size, offset, upload_url, token, secrets)
                return
            except TemporaryError:
                pass  # the connection dropped or Facebook was busy: ask where to go on
            arrived, trouble = self._where_to_go_on(video_id, size, offset, trouble, token, secrets)
            offset = arrived

    def _send_from(
        self,
        video: Path,
        size: int,
        offset: int,
        upload_url: str,
        token: str,
        secrets: list[str],
    ) -> None:
        with video.open("rb") as handle:
            handle.seek(offset)
            request = urllib.request.Request(
                upload_url,
                data=handle,
                method="POST",
                headers={
                    "Authorization": f"OAuth {token}",
                    "offset": str(offset),
                    "file_size": str(size),
                    "Content-Length": str(size - offset),
                    "Content-Type": "application/octet-stream",
                },
            )
            reply = send_request(request, secrets, self._timeout, "the video", CHECK_VIDEO)
        if reply.get("success") is not True:
            raise ToolNotReadyError("Facebook did not accept the video", "run `reel export` again")

    def _where_to_go_on(
        self,
        video_id: str,
        size: int,
        offset: int,
        trouble: int,
        token: str,
        secrets: list[str],
    ) -> tuple[int, int]:
        """Wait, ask how many bytes arrived, and give up after too many asks that got nowhere."""
        while True:
            trouble += 1
            if trouble > self._asks:
                raise TemporaryError("Facebook could not be reached during the upload")
            self._sleep(self._wait_seconds * 2 ** (trouble - 1))
            try:
                status = self._status(video_id, token, secrets)
            except TemporaryError:
                continue
            arrived = min(_bytes_transferred(status), size)
            return arrived, 0 if arrived > offset else trouble

    def _finish(
        self, video_id: str, text: str, at: datetime | None, token: str, secrets: list[str]
    ) -> None:
        """Send finish once; an answer that is lost is settled by the status, never by a repeat.

        An answer that cannot be read, or that does not say `success`, is treated like a lost
        one: finish may have gone through, and a second finish could make a second reel.
        """
        form = {
            "upload_phase": "finish",
            "video_id": video_id,
            "video_state": "DRAFT" if at is None else "SCHEDULED",
            "description": text,
            "is_ai_generated": "true" if self._settings.ai_label else "false",
        }
        if at is not None:
            form["scheduled_publish_time"] = str(int(at.timestamp()))
        try:
            reply = post_form(
                self._reels_address(),
                form,
                token,
                secrets,
                self._timeout,
                "the upload",
                CHECK_VIDEO,
            )
        except TemporaryError, UnreadableAnswerError:
            self._settle_lost_finish(video_id, token, secrets)
            return
        if reply.get("success") is not True:
            self._settle_lost_finish(video_id, token, secrets)

    def _settle_lost_finish(self, video_id: str, token: str, secrets: list[str]) -> None:
        """Ask once whether the finish went through; if not settled, the owner must look."""
        try:
            went_through = _finish_went_through(self._status(video_id, token, secrets))
        except ReelfactoryError:
            went_through = False
        if not went_through:
            raise ToolNotReadyError("the finish of the upload got no answer", LOOK_IN_SUITE)

    def _wait_until_processed(self, video_id: str, token: str, secrets: list[str]) -> None:
        """Ask the status until Facebook has processed the video, within the time limit.

        The video exists from here on, so every stop tells the owner to look, never to retry.
        """
        deadline = self._clock() + self._processing_limit
        while True:
            try:
                reply = self._status(video_id, token, secrets)
            except TemporaryError:
                reply = {}  # a busy answer is not news: ask again until the limit
            except ToolNotReadyError as error:
                raise ToolNotReadyError(str(error), LOOK_IN_SUITE) from None
            phase = phase_of(reply, "processing_phase")
            if _processing_failed(reply, phase):
                raise ToolNotReadyError(
                    f"Facebook could not process the video ({_processing_words(phase, secrets)})",
                    LOOK_IN_SUITE,
                )
            if phase.get("status") in PHASE_DONE:
                return
            if self._clock() >= deadline:
                raise ToolNotReadyError("Facebook is still processing the video", LOOK_IN_SUITE)
            self._sleep(self._poll_seconds)

    def _status(self, video_id: str, token: str, secrets: list[str]) -> dict[str, object]:
        return get(
            f"{self._addresses.base}/{video_id}",
            {"fields": "status"},
            token,
            secrets,
            self._timeout,
            "the status of the upload",
            LOGIN_AGAIN,
        )


def _missing_thumbnail_permission(error: GraphRefusalError) -> GraphRefusalError:
    """The generic missing-permission words, plus the one permission the thumbnail may need.

    Meta's page for thumbnails lists `pages_read_user_content`; our login does not check it.
    """
    return GraphRefusalError(
        f"{error}; for the thumbnail Meta lists the permission pages_read_user_content",
        "tick pages_read_user_content as well in Graph API Explorer, copy a new token, "
        f"then {LOGIN_AGAIN}",
        error.code,
        error.subcode,
    )


def _bytes_transferred(reply: dict[str, object]) -> int:
    """Facebook's own spelling, `bytes_transfered`; 0 when it says nothing arrived."""
    count = phase_of(reply, "uploading_phase").get("bytes_transfered")
    return count if isinstance(count, int) and count > 0 else 0


def _finish_went_through(reply: dict[str, object]) -> bool:
    """The finish counts as received once the publishing phase has left `not_started`.

    Not proven against the real Facebook (gate 20): a draft may keep another word there.
    """
    publishing = phase_of(reply, "publishing_phase").get("status")
    return isinstance(publishing, str) and publishing != "not_started"


def _processing_failed(reply: dict[str, object], phase: dict[str, object]) -> bool:
    """True when Facebook refused the video.

    Meta's own example of a refused video keeps the phase at `not_started` and only adds an
    `error`, so the status word alone is not enough.
    """
    status = reply.get("status")
    whole = (
        cast("dict[str, object]", status).get("video_status") if isinstance(status, dict) else ""
    )
    return phase.get("status") == "error" or whole == "error" or bool(_messages_of(phase))


def _processing_words(phase: dict[str, object], secrets: list[str]) -> str:
    """Facebook's own words about a failed processing, with every secret removed."""
    return without_secrets("; ".join(_messages_of(phase)), secrets) or "no reason given"


def _messages_of(phase: dict[str, object]) -> list[str]:
    """The messages of a phase: under `error` as one object, or under `errors` as a list."""
    several = phase.get("errors")
    problems = [
        phase.get("error"),
        *(cast("list[object]", several) if isinstance(several, list) else []),
    ]
    messages: list[str] = []
    for problem in problems:
        if isinstance(problem, dict):
            message = cast("dict[str, object]", problem).get("message")
            if isinstance(message, str) and message:
                messages.append(message)
    return messages
