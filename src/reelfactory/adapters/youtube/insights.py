"""The YouTube insights: how the exported reels do, from two Google APIs (B133).

The Data API's `videos` list gives the state and the current counts (views, likes, comments);
an id it leaves out is a deleted video. The Analytics API's report gives what only it knows:
shares, new followers and the average watch time. Its answer ends at the last day for which
every number is ready, so a new video can be missing there: those three are then missing,
never 0. Columns are read by name, never by position.

The login is the one `reel connect --youtube` saved, shared with the channel. No message holds
a secret or an address.
"""

import urllib.parse
import urllib.request
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from typing import cast

from reelfactory.adapters.youtube.login import (
    GOOGLE,
    LOGIN_AGAIN,
    GoogleAddresses,
    who_is_logged_in,
)
from reelfactory.adapters.youtube.web import (
    DroppedError,
    Reply,
    exchange,
    fresh_access_token,
    json_object,
    reason_of,
)
from reelfactory.domain.errors import TemporaryError, ToolNotReadyError
from reelfactory.domain.export import Account
from reelfactory.domain.insights import VideoNumbers, VideoReading, VideoState
from reelfactory.ports.clock import Clock

DATA_PAGE = 50  # videos.list takes up to 50 ids a request
REPORT_PAGE = 200  # the report is sorted and cut at 200 rows, so no more ids than that
# `reel export` was built in December 2026, so no exported reel is older than this day.
FIRST_DAY = "2026-12-01"
METRICS = "views,shares,subscribersGained,averageViewDuration"
LONGEST_MESSAGE = 300
SCOPE_REASONS = frozenset({"insufficientPermissions", "ACCESS_TOKEN_SCOPE_INSUFFICIENT"})
NOT_SWITCHED_ON_REASONS = frozenset({"accessNotConfigured", "SERVICE_DISABLED"})
DATA_API = "YouTube Data API"
ANALYTICS_API = "YouTube Analytics API"
NOT_UNDERSTOOD = "YouTube's answer was not understood"


class YoutubeInsights:
    """Reads the numbers of reels sent to the one channel of the saved login."""

    def __init__(
        self,
        client_id: str | None,
        client_secret: str | None,
        refresh_token: str | None,
        clock: Clock,
        addresses: GoogleAddresses = GOOGLE,
        timeout_seconds: float = 60,
    ) -> None:
        self._client_id = client_id
        self._client_secret = client_secret
        self._refresh_token = refresh_token
        self._clock = clock
        self._addresses = addresses
        self._timeout = timeout_seconds

    def who_is_logged_in(self) -> Account:
        return who_is_logged_in(self._fresh_access_token(), self._addresses.channel, self._timeout)

    def read_numbers(self, video_ids: Sequence[str]) -> Mapping[str, VideoReading]:
        asked = list(dict.fromkeys(video_ids))
        if not asked:
            return {}
        access_token = self._fresh_access_token()
        now = self._clock.now()
        found = self._read_current(access_token, asked, now)
        alive = [video_id for video_id in asked if video_id in found]
        reports = self._read_reports(access_token, alive, now)
        answers: dict[str, VideoReading] = {}
        for video_id in asked:
            if video_id not in found:
                answers[video_id] = VideoReading(state=VideoState.DELETED)
                continue
            state, current = found[video_id]
            answers[video_id] = VideoReading(
                state=state, numbers=_joined(current, reports.get(video_id))
            )
        return answers

    def _fresh_access_token(self) -> str:
        return fresh_access_token(
            self._client_id,
            self._client_secret,
            self._refresh_token,
            self._addresses.token,
            self._timeout,
        )

    def _read_current(
        self, access_token: str, asked: list[str], now: datetime
    ) -> dict[str, tuple[VideoState, VideoNumbers]]:
        """The state and the current counts of every video the Data API still has."""
        found: dict[str, tuple[VideoState, VideoNumbers]] = {}
        for start in range(0, len(asked), DATA_PAGE):
            ids = ",".join(
                urllib.parse.quote(item, safe="") for item in asked[start : start + DATA_PAGE]
            )
            address = f"{self._addresses.videos}&id={ids}"
            body = self._get(address, access_token, DATA_API)
            items = body.get("items")
            if not isinstance(items, list):
                raise ToolNotReadyError(NOT_UNDERSTOOD, "try again")
            for item in cast("list[object]", items):
                video_id, state, numbers = _current_of(item, now)
                found[video_id] = (state, numbers)
        return found

    def _read_reports(
        self, access_token: str, alive: list[str], now: datetime
    ) -> dict[str, dict[str, float]]:
        """Shares, new followers and the average watch time of the videos the report has."""
        today = now.astimezone(UTC).date().isoformat()
        rows: dict[str, dict[str, float]] = {}
        for start in range(0, len(alive), REPORT_PAGE):
            query = urllib.parse.urlencode(
                {
                    "ids": "channel==MINE",
                    "startDate": FIRST_DAY,
                    "endDate": today,
                    "metrics": METRICS,
                    "dimensions": "video",
                    "filters": "video==" + ",".join(alive[start : start + REPORT_PAGE]),
                    "sort": "-views",
                    "maxResults": REPORT_PAGE,
                }
            )
            body = self._get(f"{self._addresses.reports}?{query}", access_token, ANALYTICS_API)
            rows.update(_report_rows(body))
        return rows

    def _get(self, address: str, access_token: str, api_name: str) -> dict[str, object]:
        request = urllib.request.Request(
            address, headers={"Authorization": f"Bearer {access_token}"}
        )
        try:
            reply = exchange(request, self._timeout)
        except DroppedError:
            raise TemporaryError(
                "YouTube could not be reached (lost connection or time out)"
            ) from None
        if reply.status != 200:
            raise self._refusal(reply, api_name, access_token)
        return json_object(reply.body)

    def _refusal(
        self, reply: Reply, api_name: str, access_token: str
    ) -> ToolNotReadyError | TemporaryError:
        """Google's refusal: the two known 403s get a fix, any other is told in its own words."""
        if reply.status >= 500 or reply.status == 429:
            return TemporaryError(f"YouTube is busy (status {reply.status})")
        if reply.status == 401:
            return ToolNotReadyError("the YouTube login has ended", LOGIN_AGAIN)
        error = json_object(reply.body).get("error")
        detail = cast("dict[str, object]", error) if isinstance(error, dict) else {}
        reasons = _reasons_of(detail)
        if reply.status == 403 and reasons & SCOPE_REASONS:
            return ToolNotReadyError(
                "the YouTube login is from before `reel insights`", LOGIN_AGAIN
            )
        if reply.status == 403 and reasons & NOT_SWITCHED_ON_REASONS:
            return ToolNotReadyError(
                f"the {api_name} is not switched on in your Google Cloud project",
                f"switch on the {api_name} in your Google Cloud project, then run again",
            )
        message = detail.get("message")
        said = message if isinstance(message, str) else f"status {reply.status}"
        # The first reason only, for the words; `_reasons_of` above reads every reason to decide.
        reason = reason_of(detail)
        if reason:
            said = f"{reason}: {said}"
        # Secrets come out first, then the cut, so a secret never crosses the cut half-shown.
        said = self._without_secrets(said, access_token)[:LONGEST_MESSAGE]
        return ToolNotReadyError(
            f"YouTube refused to give the numbers ({said})",
            f"check YouTube Studio, or {LOGIN_AGAIN}",
        )

    def _without_secrets(self, text: str, access_token: str) -> str:
        """Google's own words should hold none of ours; make sure of it."""
        secrets = (self._client_id, self._client_secret, self._refresh_token, access_token)
        for secret in secrets:
            if secret:
                text = text.replace(secret, "***")
        return text


def _reasons_of(detail: dict[str, object]) -> set[str]:
    """Every reason word of a Google error, from `errors` and from `details`."""
    reasons: set[str] = set()
    for key in ("errors", "details"):
        entries = detail.get(key)
        if not isinstance(entries, list):
            continue
        for entry in cast("list[object]", entries):
            if isinstance(entry, dict):
                reason = cast("dict[str, object]", entry).get("reason")
                if isinstance(reason, str):
                    reasons.add(reason)
    return reasons


def _current_of(item: object, now: datetime) -> tuple[str, VideoState, VideoNumbers]:
    """One `items` entry of the Data API: its id, its state and its current counts."""
    if not isinstance(item, dict):
        raise ToolNotReadyError(NOT_UNDERSTOOD, "try again")
    fields = cast("dict[str, object]", item)
    video_id = fields.get("id")
    status = _table(fields.get("status"))
    statistics = _table(fields.get("statistics"))
    if not isinstance(video_id, str) or not video_id:
        raise ToolNotReadyError(NOT_UNDERSTOOD, "try again")
    state = _state_of(status, now)
    numbers = VideoNumbers(
        views=_count(statistics.get("viewCount")),
        likes=_count(statistics.get("likeCount")),
        comments=_count(statistics.get("commentCount")),
    )
    return video_id, state, numbers


def _state_of(status: dict[str, object], now: datetime) -> VideoState:
    """public and unlisted are public; private is scheduled while its time is still ahead."""
    privacy = status.get("privacyStatus")
    if privacy in {"public", "unlisted"}:
        return VideoState.PUBLIC
    if privacy != "private":
        raise ToolNotReadyError(NOT_UNDERSTOOD, "try again")
    publish_at = status.get("publishAt")
    if publish_at is None:
        return VideoState.DRAFT
    if not isinstance(publish_at, str):
        raise ToolNotReadyError(NOT_UNDERSTOOD, "try again")
    try:
        moment = datetime.fromisoformat(publish_at)
    except ValueError:
        raise ToolNotReadyError(NOT_UNDERSTOOD, "try again") from None
    if moment.tzinfo is None:
        raise ToolNotReadyError(NOT_UNDERSTOOD, "try again")
    return VideoState.SCHEDULED if moment > now else VideoState.DRAFT


def _report_rows(body: dict[str, object]) -> dict[str, dict[str, float]]:
    """From a report: for each video, its metrics by column name. No `rows` gives {}."""
    rows = body.get("rows")
    if rows is None:
        return {}
    headers = body.get("columnHeaders")
    if not isinstance(rows, list) or not isinstance(headers, list):
        raise ToolNotReadyError(NOT_UNDERSTOOD, "try again")
    names = [_table(header).get("name") for header in cast("list[object]", headers)]
    if "video" not in names:
        raise ToolNotReadyError(NOT_UNDERSTOOD, "try again")
    result: dict[str, dict[str, float]] = {}
    for row in cast("list[object]", rows):
        if not isinstance(row, list):
            raise ToolNotReadyError(NOT_UNDERSTOOD, "try again")
        cells = dict(zip(names, cast("list[object]", row), strict=False))
        video_id = cells.get("video")
        if isinstance(video_id, str):
            result[video_id] = {
                name: float(value)
                for name, value in cells.items()
                if isinstance(name, str)
                and isinstance(value, int | float)
                and not isinstance(value, bool)
            }
    return result


def _joined(current: VideoNumbers, report: dict[str, float] | None) -> VideoNumbers:
    """The Data API's counts, with the report's three numbers when the report has the video."""
    if report is None:
        return current
    shares = report.get("shares")
    followers = report.get("subscribersGained")
    return current.model_copy(
        update={
            "average_watch_seconds": report.get("averageViewDuration"),
            "shares": None if shares is None else int(shares),
            "new_followers": None if followers is None else int(followers),
        }
    )


def _table(value: object) -> dict[str, object]:
    return cast("dict[str, object]", value) if isinstance(value, dict) else {}


def _count(value: object) -> int | None:
    """A count sent as text ("42"); anything else, or nothing, is missing and never 0."""
    if isinstance(value, str) and value.isdecimal():
        return int(value)
    return None
