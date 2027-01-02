"""The YouTube insights against a played Google: states, numbers, refusals (B133). No network."""

from collections.abc import Iterator
from datetime import UTC, datetime

import pytest
from google_server import (
    ACCESS_TOKEN,
    CLIENT_ID,
    CLIENT_SECRET,
    REFRESH_TOKEN,
    Answer,
)
from youtube_insights_server import (
    ALL_COLUMNS,
    PlayedInsights,
    google_error,
    playlist_entry,
    video_item,
)

from reelfactory.adapters.fakes import FakeClock
from reelfactory.adapters.youtube import YoutubeInsights
from reelfactory.domain.errors import ReelfactoryError, TemporaryError, ToolNotReadyError
from reelfactory.domain.insights import VideoState

NOW = datetime(2027, 1, 10, 23, 30, tzinfo=UTC)
SECRETS = (CLIENT_ID, CLIENT_SECRET, REFRESH_TOKEN, ACCESS_TOKEN)


@pytest.fixture
def google() -> Iterator[PlayedInsights]:
    server = PlayedInsights()
    yield server
    server.stop()


def reader_for(
    server: PlayedInsights,
    client_id: str | None = CLIENT_ID,
    client_secret: str | None = CLIENT_SECRET,
    refresh_token: str | None = REFRESH_TOKEN,
) -> YoutubeInsights:
    return YoutubeInsights(
        client_id,
        client_secret,
        refresh_token,
        FakeClock(NOW),
        server.addresses,
        timeout_seconds=5,
    )


def failure_of(reader: YoutubeInsights, ids: list[str]) -> ReelfactoryError:
    with pytest.raises(ReelfactoryError) as raised:
        reader.read_numbers(ids)
    return raised.value


def hint_of(error: ReelfactoryError) -> str:
    return error.fix_hint if isinstance(error, ToolNotReadyError) else ""


def assert_no_secret(error: ReelfactoryError) -> None:
    text = f"{error} {hint_of(error)} {error!r}"
    for secret in SECRETS:
        assert secret not in text
    assert "127.0.0.1" not in text


def test_b133_a_public_video_gives_its_counts_and_the_reports_numbers(
    google: PlayedInsights,
) -> None:
    google.items["a"] = video_item("a", views="1234", likes="56", comments="7")
    google.rows["a"] = {
        "views": 999,
        "shares": 3,
        "subscribersGained": 4,
        "averageViewDuration": 12.5,
    }

    answer = reader_for(google).read_numbers(["a"])["a"]

    assert answer.state is VideoState.PUBLIC
    assert answer.numbers.views == 1234  # the Data API's count, not the report's 999
    assert (answer.numbers.likes, answer.numbers.comments) == (56, 7)
    assert (answer.numbers.shares, answer.numbers.new_followers) == (3, 4)
    assert answer.numbers.average_watch_seconds == 12.5


def test_b133_an_unlisted_video_counts_as_public(google: PlayedInsights) -> None:
    google.items["a"] = video_item("a", privacy="unlisted")

    assert reader_for(google).read_numbers(["a"])["a"].state is VideoState.PUBLIC


def test_b133_a_private_video_without_a_time_is_a_draft(google: PlayedInsights) -> None:
    google.items["a"] = video_item("a", privacy="private")

    assert reader_for(google).read_numbers(["a"])["a"].state is VideoState.DRAFT


def test_b133_a_private_video_with_a_time_ahead_is_scheduled(google: PlayedInsights) -> None:
    google.items["a"] = video_item("a", privacy="private", publish_at="2027-01-11T09:00:00Z")

    assert reader_for(google).read_numbers(["a"])["a"].state is VideoState.SCHEDULED


def test_b133_a_private_video_with_a_time_already_past_is_a_draft(google: PlayedInsights) -> None:
    google.items["a"] = video_item("a", privacy="private", publish_at="2027-01-09T09:00:00Z")

    assert reader_for(google).read_numbers(["a"])["a"].state is VideoState.DRAFT


def test_b133_a_video_missing_from_the_list_is_deleted_and_gets_no_report_request(
    google: PlayedInsights,
) -> None:
    google.items["a"] = video_item("a")

    answers = reader_for(google).read_numbers(["a", "gone"])

    assert answers["gone"].state is VideoState.DELETED
    assert answers["gone"].numbers.views is None
    assert "gone" not in google.asked("/reports")[0].query["filters"]


def test_b133_only_deleted_videos_ask_no_report_at_all(google: PlayedInsights) -> None:
    answers = reader_for(google).read_numbers(["gone"])

    assert answers["gone"].state is VideoState.DELETED
    assert google.asked("/reports") == []


def test_b133_a_video_without_a_report_row_has_the_three_numbers_missing_not_zero(
    google: PlayedInsights,
) -> None:
    """The newest days are not ready in the report: no row for the video."""
    google.items["a"] = video_item("a", privacy="private")

    numbers = reader_for(google).read_numbers(["a"])["a"].numbers

    assert numbers.views == 10
    assert numbers.shares is None
    assert numbers.new_followers is None
    assert numbers.average_watch_seconds is None


def test_b133_a_count_the_list_does_not_give_is_missing_not_zero(google: PlayedInsights) -> None:
    google.items["a"] = video_item("a", likes=None, comments=None)

    numbers = reader_for(google).read_numbers(["a"])["a"].numbers

    assert numbers.views == 10
    assert numbers.likes is None
    assert numbers.comments is None


def test_b133_a_real_zero_is_kept_as_zero(google: PlayedInsights) -> None:
    google.items["a"] = video_item("a", views="0")
    google.rows["a"] = {"views": 0, "shares": 0, "subscribersGained": 0, "averageViewDuration": 0}

    numbers = reader_for(google).read_numbers(["a"])["a"].numbers

    assert (numbers.views, numbers.shares, numbers.new_followers) == (0, 0, 0)
    assert numbers.average_watch_seconds == 0


def test_b133_the_report_columns_are_read_by_name_not_by_place(google: PlayedInsights) -> None:
    google.items["a"] = video_item("a")
    google.rows["a"] = {"views": 1, "shares": 3, "subscribersGained": 4, "averageViewDuration": 9}
    google.columns = tuple(reversed(ALL_COLUMNS))

    numbers = reader_for(google).read_numbers(["a"])["a"].numbers

    assert (numbers.shares, numbers.new_followers, numbers.average_watch_seconds) == (3, 4, 9)


def test_b133_the_requests_ask_what_the_pages_say(google: PlayedInsights) -> None:
    google.items["a"] = video_item("a")

    reader_for(google).read_numbers(["a", "b"])

    listing = google.asked("/videos")[0]
    assert listing.query["part"] == "status,statistics,snippet"
    assert listing.query["id"] == "a,b"
    assert listing.headers["authorization"] == f"Bearer {ACCESS_TOKEN}"
    report = google.asked("/reports")[0]
    assert report.query["ids"] == "channel==MINE"
    assert report.query["startDate"] == "2026-12-01"
    assert report.query["endDate"] == "2027-01-10"
    assert report.query["metrics"] == "views,shares,subscribersGained,averageViewDuration"
    assert report.query["dimensions"] == "video"
    assert report.query["sort"] == "-views"
    assert report.query["maxResults"] == "200"
    assert report.query["filters"] == "video==a"
    assert report.headers["authorization"] == f"Bearer {ACCESS_TOKEN}"


def test_b133_the_end_day_is_todays_date_in_utc(google: PlayedInsights) -> None:
    google.items["a"] = video_item("a")
    late = datetime.fromisoformat("2027-01-10T23:30:00-05:00")  # already the 11th in UTC
    reader = YoutubeInsights(
        CLIENT_ID, CLIENT_SECRET, REFRESH_TOKEN, FakeClock(late), google.addresses, 5
    )

    reader.read_numbers(["a"])

    assert google.asked("/reports")[0].query["endDate"] == "2027-01-11"


def test_b133_many_ids_are_split_into_requests_of_50_and_200(google: PlayedInsights) -> None:
    ids = [f"v{number:03d}" for number in range(430)]
    for video_id in ids:
        google.items[video_id] = video_item(video_id)

    answers = reader_for(google).read_numbers(ids)

    assert set(answers) == set(ids)
    assert [len(seen.query["id"].split(",")) for seen in google.asked("/videos")] == [50] * 8 + [30]
    sizes = [len(seen.query["filters"].split(",")) for seen in google.asked("/reports")]
    assert sizes == [200, 200, 30]


def test_b133_no_ids_asks_nothing(google: PlayedInsights) -> None:
    assert reader_for(google).read_numbers([]) == {}
    assert google.requests == []


def test_b133_the_login_is_the_channels_and_says_who(google: PlayedInsights) -> None:
    account = reader_for(google).who_is_logged_in()

    assert (account.id, account.name) == ("UC-made-up", "Café Kolkata")


def test_b133_an_old_login_without_the_permission_says_to_connect_again(
    google: PlayedInsights,
) -> None:
    google.items["a"] = video_item("a")
    google.report_answer = google_error(403, "insufficientPermissions", "Insufficient Permission")

    error = failure_of(reader_for(google), ["a"])

    assert isinstance(error, ToolNotReadyError)
    assert "from before `reel insights`" in str(error)
    assert "reel connect --youtube" in error.fix_hint
    assert_no_secret(error)


def test_b133_the_newer_form_of_the_missing_permission_is_known_too(
    google: PlayedInsights,
) -> None:
    google.items["a"] = video_item("a")
    google.report_answer = google_error(
        403, "ACCESS_TOKEN_SCOPE_INSUFFICIENT", "Request had insufficient scopes", in_details=True
    )

    error = failure_of(reader_for(google), ["a"])

    assert isinstance(error, ToolNotReadyError)
    assert "from before `reel insights`" in str(error)


def test_b133_an_ended_login_says_to_connect_again(google: PlayedInsights) -> None:
    google.token_answer = Answer(400, {"error": "invalid_grant"})

    error = failure_of(reader_for(google), ["a"])

    assert isinstance(error, ToolNotReadyError)
    assert "has ended" in str(error)
    assert "reel connect --youtube" in error.fix_hint
    assert_no_secret(error)


def test_b133_a_login_that_google_stops_later_is_an_ended_login(google: PlayedInsights) -> None:
    google.videos_answer = Answer(401, {"error": {"code": 401, "message": "Invalid Credentials"}})

    error = failure_of(reader_for(google), ["a"])

    assert isinstance(error, ToolNotReadyError)
    assert "has ended" in str(error)


@pytest.mark.parametrize(
    ("reason", "in_details"),
    [("accessNotConfigured", False), ("SERVICE_DISABLED", True)],
)
def test_b133_the_analytics_api_not_switched_on_names_it_and_the_fix(
    google: PlayedInsights, reason: str, in_details: bool
) -> None:
    google.items["a"] = video_item("a")
    google.report_answer = google_error(
        403, reason, "API has not been used in project 123 before", in_details=in_details
    )

    error = failure_of(reader_for(google), ["a"])

    assert isinstance(error, ToolNotReadyError)
    assert "YouTube Analytics API" in str(error)
    assert "switch on the YouTube Analytics API" in error.fix_hint
    assert_no_secret(error)


def test_b133_the_data_api_not_switched_on_names_the_data_api(google: PlayedInsights) -> None:
    google.videos_answer = google_error(403, "accessNotConfigured", "not used before")

    error = failure_of(reader_for(google), ["a"])

    assert isinstance(error, ToolNotReadyError)
    assert "YouTube Data API" in str(error)


def test_b133_another_refusal_is_told_in_youtubes_own_words(google: PlayedInsights) -> None:
    google.items["a"] = video_item("a")
    google.report_answer = google_error(400, "invalidFilters", "The filter is not valid.")

    error = failure_of(reader_for(google), ["a"])

    assert isinstance(error, ToolNotReadyError)
    assert "invalidFilters: The filter is not valid." in str(error)
    assert_no_secret(error)


def test_b133_a_refusal_that_echoes_a_secret_is_shown_without_it(google: PlayedInsights) -> None:
    google.videos_answer = google_error(
        400, "badRequest", f"bad token {ACCESS_TOKEN} {REFRESH_TOKEN} {CLIENT_SECRET}"
    )
    reader = reader_for(google)

    error = failure_of(reader, ["a"])

    assert_no_secret(error)
    assert "***" in str(error)


@pytest.mark.parametrize("status", [500, 503, 429])
def test_b133_a_busy_youtube_is_a_temporary_error(google: PlayedInsights, status: int) -> None:
    google.videos_answer = Answer(status, {"error": {"code": status, "message": "busy"}})

    assert isinstance(failure_of(reader_for(google), ["a"]), TemporaryError)


def test_b133_a_lost_connection_is_a_temporary_error_without_an_address(
    google: PlayedInsights,
) -> None:
    google.drop_the_list = True

    error = failure_of(reader_for(google), ["a"])

    assert isinstance(error, TemporaryError)
    assert_no_secret(error)


def test_b133_an_answer_that_is_not_understood_never_makes_a_video_deleted(
    google: PlayedInsights,
) -> None:
    google.videos_answer = Answer(200, {"surprise": []})

    error = failure_of(reader_for(google), ["a"])

    assert isinstance(error, ToolNotReadyError)
    assert "not understood" in str(error)


def test_b133_a_state_that_is_not_understood_is_an_error(google: PlayedInsights) -> None:
    google.items["a"] = video_item("a", privacy="surprise")

    assert isinstance(failure_of(reader_for(google), ["a"]), ToolNotReadyError)


@pytest.mark.parametrize(
    ("client_id", "client_secret", "refresh_token", "named"),
    [
        (None, CLIENT_SECRET, REFRESH_TOKEN, "YOUTUBE_CLIENT_ID"),
        (CLIENT_ID, None, REFRESH_TOKEN, "YOUTUBE_CLIENT_SECRET"),
        (CLIENT_ID, CLIENT_SECRET, None, "no YouTube login"),
    ],
)
def test_b133_a_missing_secret_is_named_before_anything_is_called(
    google: PlayedInsights,
    client_id: str | None,
    client_secret: str | None,
    refresh_token: str | None,
    named: str,
) -> None:
    error = failure_of(reader_for(google, client_id, client_secret, refresh_token), ["a"])

    assert isinstance(error, ToolNotReadyError)
    assert named in str(error)
    assert google.requests == []


# --- the playlist and the published date (B145, T25.2) ---


def test_b144_two_pages_are_followed_and_every_entry_is_listed(google: PlayedInsights) -> None:
    google.playlists["PL1"] = [
        [playlist_entry("a", "First"), playlist_entry("b", "Second")],
        [playlist_entry("c", "Third")],
    ]

    listed = reader_for(google).list_videos("PL1")

    assert [(video.video_id, video.text) for video in listed] == [
        ("a", "First"),
        ("b", "Second"),
        ("c", "Third"),
    ]
    assert listed[0].link == "https://studio.youtube.com/video/a/edit"
    first, second = google.asked("/playlistItems")
    assert first.query["part"] == "snippet,contentDetails"
    assert first.query["maxResults"] == "50"
    assert first.query["playlistId"] == "PL1"
    assert "pageToken" not in first.query
    assert second.query["pageToken"] == "page1"
    assert first.headers["authorization"] == f"Bearer {ACCESS_TOKEN}"


def test_b144_an_empty_playlist_is_an_empty_list(google: PlayedInsights) -> None:
    google.playlists["PL1"] = [[]]

    assert reader_for(google).list_videos("PL1") == []


def test_b144_a_playlist_that_does_not_exist_names_the_setting_to_check(
    google: PlayedInsights,
) -> None:
    with pytest.raises(ToolNotReadyError) as raised:
        reader_for(google).list_videos("PLgone")

    assert "PLgone" in str(raised.value)
    assert "was not found" in str(raised.value)
    assert "youtube_playlist_id" in raised.value.fix_hint
    assert_no_secret(raised.value)


def test_b144_private_and_deleted_entries_are_listed_like_any_other(
    google: PlayedInsights,
) -> None:
    google.playlists["PL1"] = [
        [playlist_entry("p", "Private video"), playlist_entry("d", "Deleted video")]
    ]

    listed = reader_for(google).list_videos("PL1")

    assert [(video.video_id, video.text) for video in listed] == [
        ("p", "Private video"),
        ("d", "Deleted video"),
    ]


def test_b144_an_entry_without_a_video_id_is_not_understood(google: PlayedInsights) -> None:
    google.playlists["PL1"] = [[playlist_entry(None)]]

    with pytest.raises(ToolNotReadyError, match="not understood"):
        reader_for(google).list_videos("PL1")


def test_b144_an_answer_without_items_is_not_understood(google: PlayedInsights) -> None:
    google.playlist_answer = Answer(200, {"surprise": []})

    with pytest.raises(ToolNotReadyError, match="not understood"):
        reader_for(google).list_videos("PL1")


def test_b144_a_page_token_that_repeats_is_not_understood_and_does_not_loop(
    google: PlayedInsights,
) -> None:
    google.playlists["PL1"] = [[playlist_entry("a")]]
    google.next_token_override = "same"

    with pytest.raises(ToolNotReadyError, match="not understood"):
        reader_for(google).list_videos("PL1")

    assert len(google.asked("/playlistItems")) == 2


def test_b144_a_cycle_of_page_tokens_is_not_understood_and_does_not_loop(
    google: PlayedInsights,
) -> None:
    google.playlists["PL1"] = [[playlist_entry("a")], [playlist_entry("b")], [playlist_entry("c")]]
    google.token_cycle = ["page1", "page0"]

    with pytest.raises(ToolNotReadyError, match="not understood"):
        reader_for(google).list_videos("PL1")

    assert len(google.asked("/playlistItems")) == 3


def test_b144_the_asked_query_is_the_real_one(google: PlayedInsights) -> None:
    """The pretend server's addresses come from the real defaults (B145)."""
    assert google.addresses.playlist_items.endswith("?part=snippet,contentDetails&maxResults=50")
    assert google.addresses.videos.endswith("?part=status,statistics,snippet")


def test_b144_an_ended_login_on_the_playlist_says_to_connect_again(
    google: PlayedInsights,
) -> None:
    google.playlist_answer = google_error(401, "authError", "Invalid Credentials")

    with pytest.raises(ToolNotReadyError) as raised:
        reader_for(google).list_videos("PL1")

    assert "login has ended" in str(raised.value)
    assert "reel connect --youtube" in raised.value.fix_hint
    assert_no_secret(raised.value)


def test_b144_a_busy_playlist_is_a_temporary_error(google: PlayedInsights) -> None:
    google.playlist_answer = google_error(503, "backendError", "Busy")

    with pytest.raises(TemporaryError):
        reader_for(google).list_videos("PL1")


def test_b145_a_public_video_gives_its_published_date(google: PlayedInsights) -> None:
    google.items["a"] = video_item("a", published_at="2026-12-20T10:30:00Z")

    answer = reader_for(google).read_numbers(["a"])["a"]

    assert answer.published_at == datetime(2026, 12, 20, 10, 30, tzinfo=UTC)


def test_b145_a_video_that_is_not_public_has_no_published_date(google: PlayedInsights) -> None:
    google.items["a"] = video_item("a", privacy="private", published_at="2026-12-20T10:30:00Z")

    assert reader_for(google).read_numbers(["a"])["a"].published_at is None


def test_b145_a_public_video_without_a_date_has_none(google: PlayedInsights) -> None:
    google.items["a"] = video_item("a")

    assert reader_for(google).read_numbers(["a"])["a"].published_at is None


@pytest.mark.parametrize(
    "bad",
    [
        "yesterday",
        "2026-12-20T10:30:00",
        "20",
        "0001-01-01T10:00:00Z",
        "0001-01-01T00:00:00+05:00",
        "9999-12-31T23:00:00-05:00",
    ],
)
def test_b145_a_date_that_is_not_a_time_with_a_zone_is_not_understood(
    google: PlayedInsights, bad: str
) -> None:
    google.items["a"] = video_item("a", published_at=bad)

    assert isinstance(failure_of(reader_for(google), ["a"]), ToolNotReadyError)


def test_b145_the_report_starts_a_day_before_the_oldest_date_of_any_video(
    google: PlayedInsights,
) -> None:
    google.items["old"] = video_item("old", published_at="2026-06-01T00:10:00Z")
    google.items["new"] = video_item("new", published_at="2026-12-20T10:30:00Z")
    google.items["draft"] = video_item(
        "draft", privacy="private", published_at="2020-01-01T00:00:00Z"
    )

    reader_for(google).read_numbers(["new", "old", "draft", "gone"])

    assert google.asked("/reports")[0].query["startDate"] == "2019-12-31"


def test_b145_the_report_keeps_the_first_day_when_no_video_gives_a_date(
    google: PlayedInsights,
) -> None:
    google.items["a"] = video_item("a")

    reader_for(google).read_numbers(["a"])

    assert google.asked("/reports")[0].query["startDate"] == "2026-12-01"
