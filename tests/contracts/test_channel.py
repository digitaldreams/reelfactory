"""Contract tests for the channel port: the fake, and the YouTube and Facebook adapters.

Each real adapter runs against a pretend server on this machine; nothing real is called.
"""

from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest
from facebook_server import PAGE_TOKEN, PlayedFacebook
from google_server import CLIENT_ID, CLIENT_SECRET, REFRESH_TOKEN
from youtube_server import PlayedYoutube

from reelfactory.adapters.facebook import FacebookChannel
from reelfactory.adapters.facebook.graph import GraphAddresses
from reelfactory.adapters.fakes import FakeChannel
from reelfactory.adapters.youtube import YoutubeChannel
from reelfactory.adapters.youtube.login import GoogleAddresses
from reelfactory.domain.errors import ToolNotReadyError
from reelfactory.domain.export import Account
from reelfactory.domain.post import PostText, YoutubeText
from reelfactory.domain.profile import ExportSettings
from reelfactory.ports.channel import Channel

# Nothing listens here: a mistake can only fail on this Mac, never reach Google or Facebook.
DEAD_ADDRESS = "http://127.0.0.1:9"
ACCOUNT = Account(id="UC123", name="Coffee Beans")
POST = PostText(
    facebook="Text", youtube=YoutubeText(title="A title", description="Words", tags=("one",))
)


def video_in(folder: Path) -> Path:
    """A tiny file to send: a real adapter will open it."""
    video = folder / "a.mp4"
    video.write_bytes(b"video")
    return video


@pytest.fixture(params=["fake", "youtube", "facebook"])
def channel(request: pytest.FixtureRequest) -> Iterator[Channel]:
    if request.param == "fake":
        yield FakeChannel(ACCOUNT)
        return
    settings = ExportSettings(
        ai_label=True,
        made_for_kids=False,
        youtube_channel_id="UC1",
        youtube_category=27,
        facebook_page_id="1122",
    )
    if request.param == "facebook":
        played = PlayedFacebook()
        yield FacebookChannel(
            PAGE_TOKEN, settings, played.addresses, timeout_seconds=5, poll_seconds=0
        )
        played.stop()
        return
    server = PlayedYoutube()
    yield YoutubeChannel(
        CLIENT_ID,
        CLIENT_SECRET,
        REFRESH_TOKEN,
        settings,
        "en",
        server.addresses,
        server.upload_address,
        timeout_seconds=5,
    )
    server.stop()


def test_it_says_who_is_logged_in(channel: Channel) -> None:
    account = channel.who_is_logged_in()

    assert account.id
    assert account.name


def test_b129_a_draft_gives_back_the_video_id_and_a_link(channel: Channel, tmp_path: Path) -> None:
    arrival = channel.send(video_in(tmp_path), POST, None)

    assert arrival.video_id
    assert arrival.link


def test_b129_a_scheduled_send_gives_back_the_video_id_and_a_link(
    channel: Channel, tmp_path: Path
) -> None:
    moment = datetime(2027, 1, 5, 19, 0, tzinfo=UTC)

    arrival = channel.send(video_in(tmp_path), POST, moment)

    assert arrival.video_id
    assert arrival.link


def test_a_sent_video_can_be_given_a_thumbnail(channel: Channel, tmp_path: Path) -> None:
    picture = tmp_path / "scene.png"
    picture.write_bytes(b"picture")
    arrival = channel.send(video_in(tmp_path), POST, None)

    channel.set_thumbnail(arrival.video_id, picture)


def test_a_time_without_a_zone_is_refused(channel: Channel, tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        channel.send(video_in(tmp_path), POST, datetime(2027, 1, 5, 19, 0))


@pytest.fixture(params=["fake", "youtube", "facebook"])
def channel_without_login(request: pytest.FixtureRequest) -> Channel:
    """Each kind of channel built with no login: nothing is called to find that out."""
    if request.param == "fake":
        return FakeChannel(None)
    settings = ExportSettings(
        ai_label=True,
        made_for_kids=False,
        youtube_channel_id="UC1",
        youtube_category=27,
        facebook_page_id="1122",
    )
    if request.param == "facebook":
        return FacebookChannel(None, settings, GraphAddresses(base=DEAD_ADDRESS))
    return YoutubeChannel(
        CLIENT_ID,
        CLIENT_SECRET,
        None,
        settings,
        "en",
        GoogleAddresses(
            authorization=DEAD_ADDRESS,
            token=DEAD_ADDRESS,
            channel=DEAD_ADDRESS,
            processing=DEAD_ADDRESS,
            thumbnail=DEAD_ADDRESS,
        ),
        upload_address=DEAD_ADDRESS,
    )


def test_nobody_logged_in_is_not_ready_with_a_hint(channel_without_login: Channel) -> None:
    with pytest.raises(ToolNotReadyError) as raised:
        channel_without_login.who_is_logged_in()

    assert "reel connect" in raised.value.fix_hint


def test_a_thumbnail_without_a_login_is_not_ready_with_a_hint(
    channel_without_login: Channel, tmp_path: Path
) -> None:
    picture = tmp_path / "scene.png"
    picture.write_bytes(b"picture")

    with pytest.raises(ToolNotReadyError) as raised:
        channel_without_login.set_thumbnail("video-1", picture)

    assert "reel connect" in raised.value.fix_hint
