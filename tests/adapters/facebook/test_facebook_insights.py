"""The Facebook insights against a played Facebook: states, numbers, refusals (B134). No network."""

from collections.abc import Iterator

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
