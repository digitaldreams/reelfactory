"""The Facebook insights: how the exported reels do, from the Graph API (B134).

The list of the Page's reels is `GET <page>/video_reels` (the Reels guide), read by cursor: while
the answer has a `next` link, ask again with its `after` cursor. The `next` address itself is never
followed, because it holds a token and a host we do not check.

Two questions per video. `?fields=status,created_time` gives where the reel stands (the Reels
guide: the publishing phase is `draft`, `scheduled` or `published`) and, for a public reel, the
published date (`created_time`); only Facebook's "this object does not
exist" (code 100, subcode 33) makes a reel deleted. Then one `video_insights` request gives the
numbers, each read by its metric name. A metric that is not in the answer, or whose value is not
of the form we know, is missing, never 0.

Meta removes Page metrics from time to time. When Facebook refuses the whole request with code
100, the five metrics are asked one by one, so one refused metric is missing while the others
still answer.

The login is the Page token `reel connect --facebook` saved, shared with the channel. No message
holds the token: Facebook's own words have it removed.
"""

from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from typing import cast

from reelfactory.adapters.facebook.graph import (
    GRAPH,
    LOGIN_AGAIN,
    NOT_ALLOWED_CODES,
    GraphAddresses,
    GraphRefusalError,
    get,
    page_of_token,
    phase_of,
)
from reelfactory.domain.errors import ReelfactoryError, TemporaryError, ToolNotReadyError
from reelfactory.domain.export import Account
from reelfactory.domain.insights import ListedVideo, VideoNumbers, VideoReading, VideoState

REFUSED_REQUEST_CODE = 100  # Facebook's code for a request that has something it does not accept
GONE_SUBCODE = 33  # with code 100: the object does not exist (or is not visible to this token)
VIEWS = "fb_reels_total_plays"
AVERAGE_WATCH = "post_video_avg_time_watched"
REACTIONS = "post_video_likes_by_reaction_type"
SOCIAL_ACTIONS = "post_video_social_actions"
FOLLOWERS = "post_video_followers"
METRICS = (VIEWS, AVERAGE_WATCH, REACTIONS, SOCIAL_ACTIONS, FOLLOWERS)
# Facebook's "too many calls" codes: a wait fixes them.
BUSY_CODES = frozenset({4, 17, 32, 613, 80001})
STATES = {
    "draft": VideoState.DRAFT,
    "scheduled": VideoState.SCHEDULED,
    "published": VideoState.PUBLIC,
}
REEL_LINK = "https://www.facebook.com/reel/{id}"
NOT_UNDERSTOOD = "Facebook's answer was not understood"
TRY_AGAIN = "try again"
CHECK_SUITE = f"check Meta Business Suite, or {LOGIN_AGAIN}"


class FacebookInsights:
    """Reads the numbers of reels sent to the one Page of the saved login."""

    def __init__(
        self,
        page_token: str | None,
        addresses: GraphAddresses = GRAPH,
        timeout_seconds: float = 60,
    ) -> None:
        self._token = page_token
        self._addresses = addresses
        self._timeout = timeout_seconds

    def who_is_logged_in(self) -> Account:
        return page_of_token(self._ready_token(), self._addresses.base, self._timeout)

    def list_videos(self, listing_id: str) -> Sequence[ListedVideo]:
        """Every reel of the Page, page by page; a reel without a description has an empty text."""
        token = self._ready_token()
        listed: list[ListedVideo] = []
        query: dict[str, str] = {}
        asked_cursors: set[str] = set()  # a cursor that comes back, even later, is a cycle
        while True:
            try:
                reply = self._get(f"{listing_id}/video_reels", query, token, "the Page's reels")
            except GraphRefusalError as error:
                raise _told_for_list(error) from None
            entries = reply.get("data")
            if not isinstance(entries, list):
                raise ToolNotReadyError(NOT_UNDERSTOOD, TRY_AGAIN)
            listed.extend(_listed_of(entry) for entry in cast("list[object]", entries))
            cursor = _next_cursor(reply)
            if cursor is None:
                return listed
            if cursor in asked_cursors:
                raise ToolNotReadyError(NOT_UNDERSTOOD, TRY_AGAIN)
            asked_cursors.add(cursor)
            query = {"after": cursor}

    def read_numbers(self, video_ids: Sequence[str]) -> Mapping[str, VideoReading]:
        asked = list(dict.fromkeys(video_ids))
        if not asked:
            return {}
        token = self._ready_token()
        return {video_id: self._read_one(video_id, token) for video_id in asked}

    def _ready_token(self) -> str:
        if not self._token:
            raise ToolNotReadyError("no Facebook login", "run `reel connect --facebook`")
        return self._token

    def _read_one(self, video_id: str, token: str) -> VideoReading:
        state, published_at = self._read_state(video_id, token)
        if state is VideoState.DELETED:
            return VideoReading(state=state)
        return VideoReading(
            state=state,
            numbers=self._read_numbers(video_id, token),
            published_at=published_at,
        )

    def _read_state(self, video_id: str, token: str) -> tuple[VideoState, datetime | None]:
        """The state, and the published date when the reel is public."""
        try:
            reply = self._get(video_id, {"fields": "status,created_time"}, token)
        except GraphRefusalError as error:
            if error.code == REFUSED_REQUEST_CODE and error.subcode == GONE_SUBCODE:
                return VideoState.DELETED, None
            raise _told_for_insights(error) from None
        state = _state_of(reply)
        created = _created_time(reply)
        return state, created if state is VideoState.PUBLIC else None

    def _read_numbers(self, video_id: str, token: str) -> VideoNumbers:
        try:
            values = self._ask_metrics(video_id, METRICS, token)
        except GraphRefusalError as error:
            if error.code != REFUSED_REQUEST_CODE:
                raise _told_for_insights(error) from None
            values = self._ask_metrics_one_by_one(video_id, token)
        return _numbers_of(values)

    def _ask_metrics_one_by_one(self, video_id: str, token: str) -> dict[str, object]:
        """One refused metric (code 100) is missing; any other refusal, or all five, is an error."""
        values: dict[str, object] = {}
        refusals: list[GraphRefusalError] = []
        for metric in METRICS:
            try:
                values.update(self._ask_metrics(video_id, (metric,), token))
            except GraphRefusalError as error:
                if error.code != REFUSED_REQUEST_CODE:
                    raise _told_for_insights(error) from None
                refusals.append(error)
        if len(refusals) == len(METRICS):
            # Code 100 is also "invalid parameter": a broken request is not five removed metrics.
            raise refusals[-1]
        return values

    def _ask_metrics(self, video_id: str, metrics: Sequence[str], token: str) -> dict[str, object]:
        """The last value of each metric the answer holds, by metric name."""
        reply = self._get(
            f"{video_id}/video_insights",
            {"metric": ",".join(metrics), "period": "lifetime"},
            token,
        )
        rows = reply.get("data")
        if not isinstance(rows, list):
            raise ToolNotReadyError(NOT_UNDERSTOOD, TRY_AGAIN)
        values: dict[str, object] = {}
        for row in cast("list[object]", rows):
            name, value = _metric_of(row)
            if name is not None and value is not None:
                values[name] = value
        return values

    def _get(
        self, path: str, query: dict[str, str], token: str, what: str = "the numbers"
    ) -> dict[str, object]:
        return get(
            f"{self._addresses.base}/{path}",
            query,
            token,
            [token],
            self._timeout,
            what,
            CHECK_SUITE,
        )


def _told_for_insights(error: GraphRefusalError) -> ReelfactoryError:
    """A busy code is temporary; a missing permission means a login from before `reel insights`.

    Any other refusal stays as Facebook told it.
    """
    if error.code in BUSY_CODES:
        return TemporaryError(f"Facebook is busy (code {error.code})")
    if error.code in NOT_ALLOWED_CODES:
        return ToolNotReadyError(
            f"the Facebook login is from before `reel insights` [{error}]", LOGIN_AGAIN
        )
    return error


def _told_for_list(error: GraphRefusalError) -> ReelfactoryError:
    """A busy code is temporary; a missing permission says which one the login lacks."""
    if error.code in BUSY_CODES:
        return TemporaryError(f"Facebook is busy (code {error.code})")
    if error.code in NOT_ALLOWED_CODES:
        return ToolNotReadyError(
            f"the Facebook login lacks the permission to read the Page's reels [{error}]",
            LOGIN_AGAIN,
        )
    return error


def _next_cursor(reply: dict[str, object]) -> str | None:
    """The `after` cursor while Facebook says there is a next page; None on the last page."""
    paging = reply.get("paging")
    if not isinstance(paging, dict):
        return None
    fields = cast("dict[str, object]", paging)
    if fields.get("next") is None:
        return None
    cursors = fields.get("cursors")
    after = cast("dict[str, object]", cursors).get("after") if isinstance(cursors, dict) else None
    if not isinstance(after, str) or not after:
        raise ToolNotReadyError(NOT_UNDERSTOOD, TRY_AGAIN)
    return after


def _listed_of(entry: object) -> ListedVideo:
    """One reel of the list; `description` is there only when the reel has one."""
    if not isinstance(entry, dict):
        raise ToolNotReadyError(NOT_UNDERSTOOD, TRY_AGAIN)
    fields = cast("dict[str, object]", entry)
    video_id = fields.get("id")
    description = fields.get("description", "")
    if not isinstance(video_id, str) or not video_id or not isinstance(description, str):
        raise ToolNotReadyError(NOT_UNDERSTOOD, TRY_AGAIN)
    return ListedVideo(video_id=video_id, text=description, link=REEL_LINK.format(id=video_id))


def _created_time(reply: dict[str, object]) -> datetime | None:
    """`created_time` (like `2026-12-30T06:18:05+0000`) in UTC; missing is None, odd is refused."""
    value = reply.get("created_time")
    if value is None:
        return None
    if not isinstance(value, str):
        raise ToolNotReadyError(NOT_UNDERSTOOD, TRY_AGAIN)
    try:
        moment = datetime.fromisoformat(value)
        if moment.tzinfo is None:
            raise ToolNotReadyError(NOT_UNDERSTOOD, TRY_AGAIN)
        return moment.astimezone(UTC)
    except ValueError, OverflowError:
        raise ToolNotReadyError(NOT_UNDERSTOOD, TRY_AGAIN) from None


def _state_of(reply: dict[str, object]) -> VideoState:
    word = phase_of(reply, "publishing_phase").get("publish_status")
    if isinstance(word, str) and word in STATES:
        return STATES[word]
    raise ToolNotReadyError(NOT_UNDERSTOOD, TRY_AGAIN)


def _metric_of(row: object) -> tuple[str | None, object | None]:
    """One entry of `data`: the metric's name and the last of its values."""
    if not isinstance(row, dict):
        return None, None
    fields = cast("dict[str, object]", row)
    name = fields.get("name")
    values = fields.get("values")
    if not isinstance(name, str) or not isinstance(values, list) or not values:
        return None, None
    last = cast("object", values[-1])
    if not isinstance(last, dict):
        return None, None
    return name, cast("dict[str, object]", last).get("value")


def _numbers_of(values: dict[str, object]) -> VideoNumbers:
    actions = _social_actions(values.get(SOCIAL_ACTIONS))
    watched = _number(values.get(AVERAGE_WATCH))
    return VideoNumbers(
        views=_count(values.get(VIEWS)),
        average_watch_seconds=None if watched is None else watched / 1000,
        likes=_reactions(values.get(REACTIONS)),
        comments=actions.get("comment"),
        shares=actions.get("share"),
        new_followers=_count(values.get(FOLLOWERS)),
    )


def _number(value: object) -> float | None:
    """A number that is not negative; text, truth values and the like are missing."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return float(value) if value >= 0 else None


def _count(value: object) -> int | None:
    """A whole number that is not negative; anything else is missing."""
    number = _number(value)
    return int(number) if number is not None and number.is_integer() else None


def _map_of_counts(value: object) -> dict[str, int] | None:
    """A map whose every value is a count; anything else is None."""
    if not isinstance(value, dict):
        return None
    counts: dict[str, int] = {}
    for key, item in cast("dict[str, object]", value).items():
        count = _count(item)
        if count is None:
            return None
        counts[key] = count
    return counts


def _reactions(value: object) -> int | None:
    """All reactions summed; an empty map is missing, never 0 (B130)."""
    counts = _map_of_counts(value)
    return sum(counts.values()) if counts else None


def _social_actions(value: object) -> dict[str, int]:
    """The map's keys in lower case, so `COMMENT` and `comment` are the same."""
    counts = _map_of_counts(value) or {}
    return {key.lower(): count for key, count in counts.items()}
