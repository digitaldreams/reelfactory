"""Contract tests for the insights port: the fake, the YouTube adapter and the Facebook adapter.

The adapters run against pretend servers on this machine; nothing real is called.
"""

from collections.abc import Iterator
from datetime import UTC, datetime

import pytest
from facebook_insights_server import PlayedInsights as PlayedFacebook
from facebook_server import PAGE_TOKEN
from google_server import CLIENT_ID, CLIENT_SECRET, REFRESH_TOKEN
from youtube_insights_server import PlayedInsights, playlist_entry, video_item

from reelfactory.adapters.facebook import FacebookInsights, GraphAddresses
from reelfactory.adapters.fakes import FakeClock, FakeInsights
from reelfactory.adapters.youtube import YoutubeInsights
from reelfactory.adapters.youtube.login import GoogleAddresses
from reelfactory.domain.errors import TemporaryError, ToolNotReadyError
from reelfactory.domain.export import Account
from reelfactory.domain.insights import ListedVideo, VideoNumbers, VideoReading, VideoState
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


# --- the list of a place (B145): the fake, YouTube and Facebook ---

LISTED = ListedVideo(video_id="yt1", text="Coffee 1", link="https://example.com/yt1")


@pytest.fixture(params=["fake", "youtube", "facebook"])
def lister(request: pytest.FixtureRequest) -> Iterator[Insights]:
    """An insights reader whose playlist `PL1` holds the one video `LISTED`."""
    if request.param == "fake":
        fake = FakeInsights(ACCOUNT)
        fake.listed["PL1"] = [LISTED]
        yield fake
        return
    if request.param == "facebook":
        played = PlayedFacebook()
        played.reel_pages[""] = {"data": [{"id": "yt1", "description": "Coffee 1"}]}
        yield FacebookInsights(PAGE_TOKEN, played.addresses, timeout_seconds=5)
        played.stop()
        return
    server = PlayedInsights()
    server.playlists["PL1"] = [[playlist_entry("yt1", "Coffee 1")]]
    yield YoutubeInsights(
        CLIENT_ID,
        CLIENT_SECRET,
        REFRESH_TOKEN,
        FakeClock(datetime(2027, 1, 10, tzinfo=UTC)),
        server.addresses,
        timeout_seconds=5,
    )
    server.stop()


def test_b144_a_list_gives_the_id_and_the_text_of_each_video(lister: Insights) -> None:
    listed = lister.list_videos("PL1")

    assert [(video.video_id, video.text) for video in listed] == [("yt1", "Coffee 1")]
    assert listed[0].link


def test_b144_the_fake_lists_the_videos_of_the_list_asked_and_remembers_it() -> None:
    fake = FakeInsights(ACCOUNT)
    fake.listed["PL1"] = [LISTED]

    assert fake.list_videos("PL1") == (LISTED,)
    assert fake.list_videos("other") == ()
    assert fake.asked_lists == ["PL1", "other"]


def test_b144_the_fake_list_can_fail_on_demand() -> None:
    fake = FakeInsights(ACCOUNT)
    fake.list_fails_with = TemporaryError("the place is busy")

    with pytest.raises(TemporaryError):
        fake.list_videos("PL1")


def test_b145_a_reading_may_carry_the_published_date_and_a_listed_text_may_be_empty() -> None:
    moment = datetime(2027, 1, 1, 8, tzinfo=UTC)
    fake = FakeInsights(
        ACCOUNT, {"known": VideoReading(state=VideoState.PUBLIC, published_at=moment)}
    )

    assert fake.read_numbers(["known"])["known"].published_at == moment
    assert ListedVideo(video_id="a", text="", link="l").text == ""
    assert fake.read_numbers(["gone"])["gone"].published_at is None
