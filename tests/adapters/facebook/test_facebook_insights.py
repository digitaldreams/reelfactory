"""The Facebook insights against a played Facebook: states, numbers, refusals (B134). No network."""

from collections.abc import Iterator
from datetime import UTC, datetime

import pytest
from facebook_insights_server import PlayedInsights, graph_error
from facebook_server import ALL_SECRETS, PAGE_TOKEN, Answer

from reelfactory.adapters.facebook import FacebookInsights
from reelfactory.adapters.facebook.insights import (
    AVERAGE_WATCH,
    FOLLOWERS,
    METRICS,
    REACTIONS,
    SOCIAL_ACTIONS,
    VIEWS,
)
from reelfactory.domain.errors import ReelfactoryError, TemporaryError, ToolNotReadyError
from reelfactory.domain.insights import VideoState

FULL: dict[str, object] = {
    VIEWS: 1500,
    AVERAGE_WATCH: 12500,
    REACTIONS: {"like": 10, "love": 3, "wow": 1},
    SOCIAL_ACTIONS: {"COMMENT": 4, "SHARE": 2},
    FOLLOWERS: 6,
}


@pytest.fixture
def facebook() -> Iterator[PlayedInsights]:
    server = PlayedInsights()
    yield server
    server.stop()


def reader_for(server: PlayedInsights, token: str | None = PAGE_TOKEN) -> FacebookInsights:
    return FacebookInsights(token, server.addresses, timeout_seconds=5)


def failure_of(reader: FacebookInsights, ids: list[str]) -> ReelfactoryError:
    with pytest.raises(ReelfactoryError) as raised:
        reader.read_numbers(ids)
    return raised.value


def hint_of(error: ReelfactoryError) -> str:
    return error.fix_hint if isinstance(error, ToolNotReadyError) else ""


def assert_no_secret(error: ReelfactoryError) -> None:
    text = f"{error} {hint_of(error)} {error!r}"
    for secret in ALL_SECRETS:
        assert secret not in text
    assert "127.0.0.1" not in text


def sent(
    server: PlayedInsights, video_id: str = "a", values: dict[str, object] | None = None
) -> None:
    """A public video with numbers."""
    server.states[video_id] = "published"
    server.values[video_id] = FULL if values is None else values


def test_b134_who_is_logged_in_is_the_page_of_the_token(facebook: PlayedInsights) -> None:
    account = reader_for(facebook).who_is_logged_in()

    assert (account.id, account.name) == ("1122", "কফি পেজ")
    assert facebook.requests[0].query == {"fields": "id,name"}


@pytest.mark.parametrize(
    ("word", "state"),
    [
        ("draft", VideoState.DRAFT),
        ("scheduled", VideoState.SCHEDULED),
        ("published", VideoState.PUBLIC),
    ],
)
def test_b134_the_publishing_phase_gives_the_state(
    facebook: PlayedInsights, word: str, state: VideoState
) -> None:
    facebook.states["a"] = word

    assert reader_for(facebook).read_numbers(["a"])["a"].state is state


@pytest.mark.parametrize("word", ["not_started", "", 7, None])
def test_b134_a_state_not_understood_is_an_error_never_deleted(
    facebook: PlayedInsights, word: object
) -> None:
    facebook.states["a"] = word

    error = failure_of(reader_for(facebook), ["a"])

    assert isinstance(error, ToolNotReadyError)
    assert "not understood" in str(error)
    assert facebook.asked("/video_insights") == []


def test_b134_a_missing_status_is_an_error_never_deleted(facebook: PlayedInsights) -> None:
    facebook.state_answer = Answer(200, {"id": "a"})

    error = failure_of(reader_for(facebook), ["a"])

    assert "not understood" in str(error)


def test_b134_code_100_subcode_33_is_deleted_and_no_numbers_are_asked(
    facebook: PlayedInsights,
) -> None:
    facebook.gone.add("a")

    answer = reader_for(facebook).read_numbers(["a"])["a"]

    assert answer.state is VideoState.DELETED
    assert answer.numbers.views is None
    assert facebook.asked("/video_insights") == []


def test_b134_another_code_100_on_the_state_is_an_error_not_deleted(
    facebook: PlayedInsights,
) -> None:
    facebook.state_answer = graph_error(100, "Unsupported get request")

    error = failure_of(reader_for(facebook), ["a"])

    assert isinstance(error, ToolNotReadyError)
    assert "Unsupported get request" in str(error)
    assert facebook.asked("/video_insights") == []


def test_b134_every_number_is_read_and_mapped(facebook: PlayedInsights) -> None:
    sent(facebook)

    numbers = reader_for(facebook).read_numbers(["a"])["a"].numbers

    assert numbers.views == 1500
    assert numbers.average_watch_seconds == 12.5  # milliseconds made seconds
    assert numbers.likes == 14  # every reaction summed
    assert numbers.comments == 4  # keys read without regard to case
    assert numbers.shares == 2
    assert numbers.new_followers == 6


def test_b134_one_numbers_request_with_the_five_metrics_and_the_token_in_the_header(
    facebook: PlayedInsights,
) -> None:
    sent(facebook)

    reader_for(facebook).read_numbers(["a"])

    requests = facebook.asked("/a/video_insights")
    assert len(requests) == 1
    assert requests[0].query == {"metric": ",".join(METRICS), "period": "lifetime"}
    assert requests[0].headers["authorization"] == f"OAuth {PAGE_TOKEN}"
    assert PAGE_TOKEN not in requests[0].query.values()


def test_b134_a_metric_not_in_the_answer_is_missing_not_zero(facebook: PlayedInsights) -> None:
    sent(facebook, values={VIEWS: 5})

    numbers = reader_for(facebook).read_numbers(["a"])["a"].numbers

    assert numbers.views == 5
    assert numbers.average_watch_seconds is None
    assert numbers.likes is None
    assert numbers.comments is None
    assert numbers.shares is None
    assert numbers.new_followers is None


def test_b134_a_key_not_in_the_social_map_is_missing(facebook: PlayedInsights) -> None:
    sent(facebook, values={**FULL, SOCIAL_ACTIONS: {"share": 3}})

    numbers = reader_for(facebook).read_numbers(["a"])["a"].numbers

    assert numbers.shares == 3
    assert numbers.comments is None


@pytest.mark.parametrize("value", ["many", [], {"like": "3"}, {"like": 2, "love": None}, True, -4])
def test_b134_a_value_not_understood_is_missing_not_zero(
    facebook: PlayedInsights, value: object
) -> None:
    sent(
        facebook,
        values={
            VIEWS: value,
            REACTIONS: value,
            SOCIAL_ACTIONS: value,
            FOLLOWERS: value,
            AVERAGE_WATCH: value,
        },
    )

    numbers = reader_for(facebook).read_numbers(["a"])["a"].numbers

    assert numbers.likes is None
    assert numbers.comments is None
    assert numbers.shares is None
    assert numbers.new_followers is None
    assert numbers.views is None
    assert numbers.average_watch_seconds is None


def test_b134_a_half_is_a_time_but_never_a_count(facebook: PlayedInsights) -> None:
    sent(facebook, values={VIEWS: 1.5, AVERAGE_WATCH: 1.5, FOLLOWERS: 1.5})

    numbers = reader_for(facebook).read_numbers(["a"])["a"].numbers

    assert numbers.views is None
    assert numbers.new_followers is None
    assert numbers.average_watch_seconds == 0.0015


def test_b134_an_empty_reactions_map_is_missing_not_zero(facebook: PlayedInsights) -> None:
    sent(facebook, values={**FULL, REACTIONS: {}, SOCIAL_ACTIONS: {}})

    numbers = reader_for(facebook).read_numbers(["a"])["a"].numbers

    assert numbers.likes is None
    assert numbers.comments is None
    assert numbers.shares is None


def test_b134_a_real_zero_stays_zero(facebook: PlayedInsights) -> None:
    sent(
        facebook,
        values={
            VIEWS: 0,
            AVERAGE_WATCH: 0,
            REACTIONS: {"like": 0},
            SOCIAL_ACTIONS: {"comment": 0, "share": 0},
            FOLLOWERS: 0,
        },
    )

    numbers = reader_for(facebook).read_numbers(["a"])["a"].numbers

    assert numbers.model_dump() == dict.fromkeys(numbers.model_dump(), 0)


def test_b134_several_videos_are_asked_one_by_one_and_each_is_answered(
    facebook: PlayedInsights,
) -> None:
    sent(facebook, "a")
    facebook.gone.add("b")

    answers = reader_for(facebook).read_numbers(["a", "b", "a"])

    assert set(answers) == {"a", "b"}
    assert answers["a"].state is VideoState.PUBLIC
    assert answers["b"].state is VideoState.DELETED
    assert len(facebook.asked("/a/video_insights")) == 1


def test_b134_no_ids_ask_nothing(facebook: PlayedInsights) -> None:
    assert reader_for(facebook).read_numbers([]) == {}
    assert facebook.requests == []


def test_b134_one_metric_refused_is_missing_while_the_others_answer(
    facebook: PlayedInsights,
) -> None:
    sent(facebook)
    facebook.refused.add(FOLLOWERS)

    numbers = reader_for(facebook).read_numbers(["a"])["a"].numbers

    assert numbers.new_followers is None
    assert (numbers.views, numbers.likes, numbers.comments, numbers.shares) == (1500, 14, 4, 2)
    assert numbers.average_watch_seconds == 12.5
    asked = [seen.query["metric"] for seen in facebook.asked("/a/video_insights")]
    assert asked == [",".join(METRICS), *METRICS]


def test_b134_all_five_metrics_refused_alone_is_an_error_not_five_missing_numbers(
    facebook: PlayedInsights,
) -> None:
    sent(facebook)
    facebook.refused.update(METRICS)

    error = failure_of(reader_for(facebook), ["a"])

    assert isinstance(error, ToolNotReadyError)
    assert "Facebook refused the numbers" in str(error)
    assert_no_secret(error)


def test_b134_a_refusal_with_another_code_is_an_error_and_metrics_are_not_asked_alone(
    facebook: PlayedInsights,
) -> None:
    sent(facebook)
    facebook.insights_answer = graph_error(1, "An unknown error occurred", status=400)

    error = failure_of(reader_for(facebook), ["a"])

    assert isinstance(error, ToolNotReadyError)
    assert "An unknown error occurred" in str(error)


@pytest.mark.parametrize("code", [10, 200, 299])
def test_b134_a_missing_permission_says_the_login_is_from_before_insights(
    facebook: PlayedInsights, code: int
) -> None:
    sent(facebook)
    facebook.insights_answer = graph_error(code, "(#200) needs read_insights", status=403)

    error = failure_of(reader_for(facebook), ["a"])

    assert isinstance(error, ToolNotReadyError)
    assert "from before `reel insights`" in str(error)
    assert "reel connect --facebook" in error.fix_hint
    assert_no_secret(error)


def test_b134_a_missing_permission_on_the_state_says_the_same(facebook: PlayedInsights) -> None:
    facebook.state_answer = graph_error(200, "needs pages_read_engagement", status=403)

    error = failure_of(reader_for(facebook), ["a"])

    assert "from before `reel insights`" in str(error)


def test_b134_a_cancelled_token_says_to_connect_again(facebook: PlayedInsights) -> None:
    facebook.state_answer = graph_error(190, "Error validating access token", status=401)

    error = failure_of(reader_for(facebook), ["a"])

    assert isinstance(error, ToolNotReadyError)
    assert "reel connect --facebook" in error.fix_hint
    assert "token" in str(error)
    assert_no_secret(error)


@pytest.mark.parametrize("code", [4, 17, 32, 613, 80001])
def test_b134_a_busy_code_is_temporary(facebook: PlayedInsights, code: int) -> None:
    facebook.state_answer = graph_error(code, "Too many calls")

    assert isinstance(failure_of(reader_for(facebook), ["a"]), TemporaryError)


def test_b134_a_busy_code_on_the_numbers_is_temporary(facebook: PlayedInsights) -> None:
    sent(facebook)
    facebook.insights_answer = graph_error(4, "Too many calls")

    assert isinstance(failure_of(reader_for(facebook), ["a"]), TemporaryError)


@pytest.mark.parametrize("status", [500, 503, 429])
def test_b134_a_busy_facebook_is_temporary(facebook: PlayedInsights, status: int) -> None:
    facebook.state_answer = Answer(status, {})

    assert isinstance(failure_of(reader_for(facebook), ["a"]), TemporaryError)


def test_b134_a_lost_connection_is_temporary_and_shows_no_address(
    facebook: PlayedInsights,
) -> None:
    sent(facebook)
    facebook.drop_insights = True

    error = failure_of(reader_for(facebook), ["a"])

    assert isinstance(error, TemporaryError)
    assert_no_secret(error)


def test_b134_another_refusal_is_told_in_facebooks_words_without_the_token(
    facebook: PlayedInsights,
) -> None:
    facebook.state_answer = graph_error(2500, f"Cannot read {PAGE_TOKEN} here", status=400)

    error = failure_of(reader_for(facebook), ["a"])

    assert isinstance(error, ToolNotReadyError)
    assert "Cannot read" in str(error)
    assert "Meta Business Suite" in error.fix_hint
    assert_no_secret(error)


def test_b134_a_refusal_that_echoes_the_token_on_the_numbers_shows_none(
    facebook: PlayedInsights,
) -> None:
    sent(facebook)
    facebook.insights_answer = graph_error(2500, f"bad {PAGE_TOKEN} here")

    error = failure_of(reader_for(facebook), ["a"])

    assert PAGE_TOKEN not in f"{error} {error!r}"
    assert_no_secret(error)


def test_b134_a_missing_page_token_is_named_before_anything_is_called(
    facebook: PlayedInsights,
) -> None:
    reader = reader_for(facebook, token=None)

    for call in (reader.who_is_logged_in, lambda: reader.read_numbers(["a"])):
        with pytest.raises(ToolNotReadyError) as raised:
            call()
        assert "no Facebook login" in str(raised.value)
        assert "reel connect --facebook" in raised.value.fix_hint
    assert facebook.requests == []


def test_b134_numbers_that_are_not_a_list_are_not_understood(facebook: PlayedInsights) -> None:
    sent(facebook)
    facebook.insights_answer = Answer(200, {"data": "nothing"})

    assert "not understood" in str(failure_of(reader_for(facebook), ["a"]))


# --- the list of the Page's reels (B145) ---


def page(ids: list[str], after: str | None = None, **entry: object) -> dict[str, object]:
    """One answer of `video_reels`: its reels, and a `next` link when `after` is the cursor."""
    body: dict[str, object] = {"data": [{"id": video_id, **entry} for video_id in ids]}
    if after is not None:
        body["paging"] = {
            "cursors": {"after": after, "before": "b"},
            "next": f"https://graph.example/next?access_token={PAGE_TOKEN}",
        }
    return body


def list_failure_of(reader: FacebookInsights) -> ReelfactoryError:
    with pytest.raises(ReelfactoryError) as raised:
        reader.list_videos("PG1")
    return raised.value


def test_b144_the_list_asks_the_reels_edge_with_no_fields_and_the_token_in_the_header(
    facebook: PlayedInsights,
) -> None:
    facebook.reel_pages[""] = page(["r1"], description="Coffee 1")

    listed = reader_for(facebook).list_videos("PG1")

    assert [(v.video_id, v.text, v.link) for v in listed] == [
        ("r1", "Coffee 1", "https://www.facebook.com/reel/r1")
    ]
    asked = facebook.requests
    assert [(seen.path, seen.query) for seen in asked] == [("/v27.0/PG1/video_reels", {})]
    assert asked[0].headers["authorization"] == f"OAuth {PAGE_TOKEN}"


def test_b144_several_pages_are_read_by_the_after_cursor_not_the_next_address(
    facebook: PlayedInsights,
) -> None:
    facebook.reel_pages[""] = page(["r1", "r2"], after="c1", description="d")
    facebook.reel_pages["c1"] = page(["r3"], after="c2", description="d")
    facebook.reel_pages["c2"] = page(["r4"], description="d")

    listed = reader_for(facebook).list_videos("PG1")

    assert [video.video_id for video in listed] == ["r1", "r2", "r3", "r4"]
    assert [seen.query for seen in facebook.requests] == [{}, {"after": "c1"}, {"after": "c2"}]
    assert {seen.path for seen in facebook.requests} == {"/v27.0/PG1/video_reels"}


def test_b144_a_page_without_reels_is_an_empty_list(facebook: PlayedInsights) -> None:
    facebook.reel_pages[""] = {"data": []}

    assert reader_for(facebook).list_videos("PG1") == []


def test_b144_an_empty_page_with_a_next_link_goes_on(facebook: PlayedInsights) -> None:
    facebook.reel_pages[""] = page([], after="c1")
    facebook.reel_pages["c1"] = page(["r1"], description="d")

    assert [v.video_id for v in reader_for(facebook).list_videos("PG1")] == ["r1"]


def test_b144_a_reel_without_a_description_has_an_empty_text(facebook: PlayedInsights) -> None:
    facebook.reel_pages[""] = page(["r1"])

    listed = reader_for(facebook).list_videos("PG1")

    assert listed[0].text == ""


@pytest.mark.parametrize(
    "body",
    [
        {"nothing": 1},
        {"data": "no"},
        {"data": [{"description": "no id"}]},
        {"data": [{"id": 7}]},
        {"data": ["r1"]},
        {"data": [{"id": "r1", "description": 5}]},
        {"data": [], "paging": {"next": "x"}},
        {"data": [], "paging": {"next": "x", "cursors": {"after": 3}}},
    ],
)
def test_b144_an_answer_not_understood_is_an_error_never_a_guess(
    facebook: PlayedInsights, body: dict[str, object]
) -> None:
    facebook.reel_pages[""] = body

    error = list_failure_of(reader_for(facebook))

    assert isinstance(error, ToolNotReadyError)
    assert "not understood" in str(error)


def test_b144_a_cursor_that_comes_back_is_a_loop_and_an_error(facebook: PlayedInsights) -> None:
    facebook.reel_pages[""] = page(["r1"], after="c1")
    facebook.reel_pages["c1"] = page(["r2"], after="c1")

    error = list_failure_of(reader_for(facebook))

    assert "not understood" in str(error)
    assert len(facebook.requests) == 2


@pytest.mark.parametrize("code", [10, 200, 299])
def test_b144_a_missing_permission_says_which_and_how_to_fix(
    facebook: PlayedInsights, code: int
) -> None:
    facebook.reels_answer = graph_error(code, "(#200) needs pages_read_engagement", status=403)

    error = list_failure_of(reader_for(facebook))

    assert isinstance(error, ToolNotReadyError)
    assert "lacks the permission to read the Page's reels" in str(error)
    assert "reel connect --facebook" in error.fix_hint
    assert_no_secret(error)


def test_b144_a_cancelled_token_says_to_connect_again(facebook: PlayedInsights) -> None:
    facebook.reels_answer = graph_error(190, "Error validating access token", status=401)

    error = list_failure_of(reader_for(facebook))

    assert isinstance(error, ToolNotReadyError)
    assert "reel connect --facebook" in error.fix_hint
    assert_no_secret(error)


@pytest.mark.parametrize("code", [4, 17, 32, 613, 80001])
def test_b144_a_busy_code_on_the_list_is_temporary(facebook: PlayedInsights, code: int) -> None:
    facebook.reels_answer = graph_error(code, "Too many calls")

    assert isinstance(list_failure_of(reader_for(facebook)), TemporaryError)


def test_b144_another_refusal_is_told_in_facebooks_words_without_the_token(
    facebook: PlayedInsights,
) -> None:
    facebook.reels_answer = graph_error(2500, f"Cannot list {PAGE_TOKEN} here")

    error = list_failure_of(reader_for(facebook))

    assert isinstance(error, ToolNotReadyError)
    assert "Cannot list" in str(error)
    assert_no_secret(error)


def test_b144_a_missing_login_is_named_before_anything_is_called(
    facebook: PlayedInsights,
) -> None:
    error = list_failure_of(reader_for(facebook, token=None))

    assert "no Facebook login" in str(error)
    assert facebook.requests == []


def test_b145_the_status_asks_created_time_and_a_public_reel_has_its_published_date(
    facebook: PlayedInsights,
) -> None:
    sent(facebook)
    facebook.created["a"] = "2026-12-30T06:18:05+0000"

    reading = reader_for(facebook).read_numbers(["a"])["a"]

    assert reading.published_at == datetime(2026, 12, 30, 6, 18, 5, tzinfo=UTC)
    assert facebook.asked("/a")[0].query == {"fields": "status,created_time"}


@pytest.mark.parametrize("word", ["draft", "scheduled"])
def test_b145_a_reel_that_is_not_public_has_no_published_date(
    facebook: PlayedInsights, word: str
) -> None:
    facebook.states["a"] = word
    facebook.created["a"] = "2026-12-30T06:18:05+0000"

    assert reader_for(facebook).read_numbers(["a"])["a"].published_at is None


def test_b145_a_public_reel_without_created_time_has_no_date(facebook: PlayedInsights) -> None:
    sent(facebook)

    assert reader_for(facebook).read_numbers(["a"])["a"].published_at is None


@pytest.mark.parametrize(
    "value", ["yesterday", "2026-12-30T06:18:05", "0001-01-01T00:00:00+0500", 5]
)
def test_b145_a_created_time_not_understood_is_an_error(
    facebook: PlayedInsights, value: object
) -> None:
    sent(facebook)
    facebook.created["a"] = value

    error = failure_of(reader_for(facebook), ["a"])

    assert "not understood" in str(error)
