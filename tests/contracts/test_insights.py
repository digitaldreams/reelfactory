"""Contract tests for the insights port: the fake, the YouTube adapter and the Facebook adapter.

The adapters run against pretend servers on this machine; nothing real is called.
"""

from collections.abc import Iterator
from datetime import UTC, datetime

import pytest
from facebook_insights_server import PlayedInsights as PlayedFacebook
from facebook_server import PAGE_TOKEN
from google_server import CLIENT_ID, CLIENT_SECRET, REFRESH_TOKEN
from youtube_insights_server import PlayedInsights, video_item

from reelfactory.adapters.facebook import FacebookInsights, GraphAddresses
from reelfactory.adapters.fakes import FakeClock, FakeInsights
from reelfactory.adapters.youtube import YoutubeInsights
from reelfactory.adapters.youtube.login import GoogleAddresses
from reelfactory.domain.errors import ToolNotReadyError
from reelfactory.domain.export import Account
from reelfactory.domain.insights import VideoNumbers, VideoReading, VideoState
from reelfactory.ports.insights import Insights

ACCOUNT = Account(id="UC123", name="Coffee Beans")
PUBLIC = VideoReading(state=VideoState.PUBLIC, numbers=VideoNumbers(views=7))


# Nothing listens here: a mistake can only fail on this Mac, never reach Google.
DEAD_ADDRESS = "http://127.0.0.1:9"


@pytest.fixture(params=["fake", "youtube", "facebook"])
def insights(request: pytest.FixtureRequest) -> Iterator[Insights]:
    if request.param == "fake":
        yield FakeInsights(ACCOUNT, {"known": PUBLIC})
        return
    if request.param == "facebook":
        played = PlayedFacebook()
        played.states["known"] = "published"
        played.values["known"] = {"fb_reels_total_plays": 7}
        yield FacebookInsights(PAGE_TOKEN, played.addresses, timeout_seconds=5)
        played.stop()
        return
    server = PlayedInsights()
    server.items["known"] = video_item("known", views="7", likes=None, comments=None)
    yield YoutubeInsights(
        CLIENT_ID,
        CLIENT_SECRET,
        REFRESH_TOKEN,
        FakeClock(datetime(2027, 1, 10, tzinfo=UTC)),
        server.addresses,
        timeout_seconds=5,
    )
    server.stop()


@pytest.fixture(params=["fake", "youtube", "facebook"])
def insights_without_login(request: pytest.FixtureRequest) -> Insights:
    if request.param == "fake":
        return FakeInsights(None)
    if request.param == "facebook":
        return FacebookInsights(None, GraphAddresses(base=DEAD_ADDRESS))
    dead = GoogleAddresses(
        authorization=DEAD_ADDRESS,
        token=DEAD_ADDRESS,
        channel=DEAD_ADDRESS,
        processing=DEAD_ADDRESS,
        thumbnail=DEAD_ADDRESS,
        videos=DEAD_ADDRESS,
        reports=DEAD_ADDRESS,
    )
    return YoutubeInsights(
        CLIENT_ID, CLIENT_SECRET, None, FakeClock(datetime(2027, 1, 10, tzinfo=UTC)), dead
    )


def test_it_says_who_is_logged_in(insights: Insights) -> None:
    account = insights.who_is_logged_in()

    assert account.id
    assert account.name


def test_nobody_logged_in_is_not_ready_with_a_hint(insights_without_login: Insights) -> None:
    with pytest.raises(ToolNotReadyError) as raised:
        insights_without_login.who_is_logged_in()

    assert "reel connect" in raised.value.fix_hint


def test_b130_every_id_asked_is_answered_and_no_other(insights: Insights) -> None:
    answers = insights.read_numbers(["known", "gone"])

    assert set(answers) == {"known", "gone"}


def test_b130_a_known_video_gives_its_state_and_numbers(insights: Insights) -> None:
    answer = insights.read_numbers(["known"])["known"]

    assert answer.state is VideoState.PUBLIC
    assert answer.numbers.views == 7


def test_b130_a_number_not_given_is_none_not_zero(insights: Insights) -> None:
    answer = insights.read_numbers(["known"])["known"]

    assert answer.numbers.likes is None


def test_b131_a_video_the_place_does_not_know_is_deleted(insights: Insights) -> None:
    assert insights.read_numbers(["gone"])["gone"].state is VideoState.DELETED
