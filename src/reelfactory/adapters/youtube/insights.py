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
from datetime import UTC, datetime, timedelta
from typing import NamedTuple, cast

from reelfactory.adapters.youtube.channel import STUDIO_LINK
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
from reelfactory.domain.insights import ListedVideo, VideoNumbers, VideoReading, VideoState
from reelfactory.ports.clock import Clock

DATA_PAGE = 50  # videos.list takes up to 50 ids a request
REPORT_PAGE = 200  # the report is sorted and cut at 200 rows, so no more ids than that
# The report's start when no video gives a published date (`reel export` began in December 2026).
FIRST_DAY = "2026-12-01"
METRICS = "views,shares,subscribersGained,averageViewDuration"
LONGEST_MESSAGE = 300
SCOPE_REASONS = frozenset({"insufficientPermissions", "ACCESS_TOKEN_SCOPE_INSUFFICIENT"})
NOT_SWITCHED_ON_REASONS = frozenset({"accessNotConfigured", "SERVICE_DISABLED"})
DATA_API = "YouTube Data API"
ANALYTICS_API = "YouTube Analytics API"
NOT_UNDERSTOOD = "YouTube's answer was not understood"


class _Current(NamedTuple):
    """What the Data API says of one video. `created_at` is kept for every state: the report
    must start before the oldest video, public or not; only a public one shows it."""

    state: VideoState
    numbers: VideoNumbers
    created_at: datetime | None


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

    def list_videos(self, listing_id: str) -> Sequence[ListedVideo]:
        """Every entry of the playlist, page by page; private and deleted ones are listed too."""
        access_token = self._fresh_access_token()
        listed: list[ListedVideo] = []
        page_token: str | None = None
        asked_tokens: set[str] = set()  # a token that comes back, even later, is a cycle
        while True:
            address = f"{self._addresses.playlist_items}&playlistId={_quoted(listing_id)}"
            if page_token is not None:
                address += f"&pageToken={_quoted(page_token)}"
            body = self._get(address, access_token, DATA_API, playlist_id=listing_id)
            items = body.get("items")
            if not isinstance(items, list):
                raise ToolNotReadyError(NOT_UNDERSTOOD, "try again")
            listed.extend(_listed_of(item) for item in cast("list[object]", items))
            next_token = body.get("nextPageToken")
            if next_token is None:
                return listed
            if not isinstance(next_token, str) or not next_token or next_token in asked_tokens:
                raise ToolNotReadyError(NOT_UNDERSTOOD, "try again")
            asked_tokens.add(next_token)
            page_token = next_token

    def read_numbers(self, video_ids: Sequence[str]) -> Mapping[str, VideoReading]:
        asked = list(dict.fromkeys(video_ids))
        if not asked:
            return {}
        access_token = self._fresh_access_token()
        now = self._clock.now()
        found = self._read_current(access_token, asked, now)
        alive = [video_id for video_id in asked if video_id in found]
        first_day = _first_day_of([found[video_id].created_at for video_id in alive])
        reports = self._read_reports(access_token, alive, now, first_day)
        answers: dict[str, VideoReading] = {}
        for video_id in asked:
            if video_id not in found:
                answers[video_id] = VideoReading(state=VideoState.DELETED)
                continue
            known = found[video_id]
            answers[video_id] = VideoReading(
                state=known.state,
                numbers=_joined(known.numbers, reports.get(video_id)),
                published_at=known.created_at if known.state is VideoState.PUBLIC else None,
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
    ) -> dict[str, _Current]:
        """State, current counts and published date of every video the Data API still has."""
        found: dict[str, _Current] = {}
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
                video_id, current = _current_of(item, now)
                found[video_id] = current
        return found

    def _read_reports(
        self, access_token: str, alive: list[str], now: datetime, first_day: str
    ) -> dict[str, dict[str, float]]:
        """Shares, new followers and the average watch time of the videos the report has."""
        today = now.astimezone(UTC).date().isoformat()
        rows: dict[str, dict[str, float]] = {}
        for start in range(0, len(alive), REPORT_PAGE):
            query = urllib.parse.urlencode(
                {
                    "ids": "channel==MINE",
                    "startDate": first_day,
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

    def _get(
        self, address: str, access_token: str, api_name: str, playlist_id: str | None = None
    ) -> dict[str, object]:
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
            raise self._refusal(reply, api_name, access_token, playlist_id)
        return json_object(reply.body)

    def _refusal(
        self, reply: Reply, api_name: str, access_token: str, playlist_id: str | None = None
    ) -> ToolNotReadyError | TemporaryError:
        """Google's refusal: the two known 403s get a fix, any other is told in its own words."""
        if reply.status >= 500 or reply.status == 429:
            return TemporaryError(f"YouTube is busy (status {reply.status})")
        if reply.status == 401:
            return ToolNotReadyError("the YouTube login has ended", LOGIN_AGAIN)
        error = json_object(reply.body).get("error")
        detail = cast("dict[str, object]", error) if isinstance(error, dict) else {}
        reasons = _reasons_of(detail)
        if reply.status == 404 and playlist_id is not None and "playlistNotFound" in reasons:
            return ToolNotReadyError(
                f"the YouTube playlist {self._without_secrets(playlist_id, access_token)} "
                "was not found",
                "check youtube_playlist_id in the page's [export]",
            )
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


def _quoted(value: str) -> str:
    return urllib.parse.quote(value, safe="")


def _listed_of(item: object) -> ListedVideo:
    """One playlist entry: the video's id, its title as YouTube gives it, and its Studio link."""
    fields = _table(item)
    video_id = _table(fields.get("contentDetails")).get("videoId")
    title = _table(fields.get("snippet")).get("title")
    if not isinstance(video_id, str) or not video_id or not isinstance(title, str):
        raise ToolNotReadyError(NOT_UNDERSTOOD, "try again")
    return ListedVideo(video_id=video_id, text=title, link=STUDIO_LINK.format(id=video_id))


def _first_day_of(published: list[datetime | None]) -> str:
    """The report starts a day before the oldest published date, for the time zones."""
    moments = [moment for moment in published if moment is not None]
    if not moments:
        return FIRST_DAY
    return (min(moments) - timedelta(days=1)).date().isoformat()


def _current_of(item: object, now: datetime) -> tuple[str, _Current]:
    """One `items` entry of the Data API: its id, its state, its counts and its date."""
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
    created_at = _published_at(_table(fields.get("snippet")))
    return video_id, _Current(state, numbers, created_at)


def _published_at(snippet: dict[str, object]) -> datetime | None:
    """`snippet.publishedAt` as a UTC moment; a value that is no such time is refused.

    A year 1 or 9999 date is valid text but cannot be moved to UTC or a day back: refused too.
    """
    value = snippet.get("publishedAt")
    if value is None:
        return None
    if not isinstance(value, str):
        raise ToolNotReadyError(NOT_UNDERSTOOD, "try again")
    try:
        moment = datetime.fromisoformat(value)
        if moment.tzinfo is None:
            raise ToolNotReadyError(NOT_UNDERSTOOD, "try again")
        in_utc = moment.astimezone(UTC)
        _ = in_utc - timedelta(days=1)  # the report's start day must exist too
    except ValueError, OverflowError:
        raise ToolNotReadyError(NOT_UNDERSTOOD, "try again") from None
    return in_utc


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
