"""The YouTube channel against a played YouTube: whole uploads, drops, refusals (B123, B125)."""

import urllib.parse
from collections.abc import Iterator
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from google_server import (
    ACCESS_TOKEN,
    CLIENT_ID,
    CLIENT_SECRET,
    REFRESH_TOKEN,
    Answer,
)
from youtube_server import VIDEO_ID, PlayedYoutube, processing

from reelfactory.adapters.youtube import YoutubeChannel
from reelfactory.domain.errors import ReelfactoryError, TemporaryError, ToolNotReadyError
from reelfactory.domain.post import PostText, YoutubeText
from reelfactory.domain.profile import ExportSettings

PIECE = 256 * 1024
FILE_SIZE = 2 * PIECE + 100_000  # three pieces, the last one short
SETTINGS = ExportSettings(
    ai_label=True, made_for_kids=False, youtube_channel_id="UC-made-up", youtube_category=27
)
TEXT = YoutubeText(
    title="একটি কফির গল্প",
    description="কফি কোথা থেকে আসে?\nদ্বিতীয় লাইন",
    tags=("কফি", "bean", "২০২৮"),
)
POST = PostText(youtube=TEXT)
SECRETS = (CLIENT_ID, CLIENT_SECRET, REFRESH_TOKEN, ACCESS_TOKEN)


@pytest.fixture
def youtube() -> Iterator[PlayedYoutube]:
    server = PlayedYoutube()
    yield server
    server.stop()


@pytest.fixture
def video(tmp_path: Path) -> Path:
    path = tmp_path / "reel.mp4"
    path.write_bytes(bytes(index % 251 for index in range(FILE_SIZE)))
    return path


def channel_for(
    server: PlayedYoutube,
    client_id: str | None = CLIENT_ID,
    client_secret: str | None = CLIENT_SECRET,
    refresh_token: str | None = REFRESH_TOKEN,
    waits: list[float] | None = None,
    asks: int = 5,
) -> YoutubeChannel:
    waited = [] if waits is None else waits
    return YoutubeChannel(
        client_id,
        client_secret,
        refresh_token,
        SETTINGS,
        "bn",
        server.addresses,
        server.upload_address,
        piece_bytes=PIECE,
        timeout_seconds=5,
        asks=asks,
        wait_seconds=1,
        poll_seconds=5,
        longest_processing_seconds=20,
        sleep=waited.append,
    )


def failure_of(
    channel: YoutubeChannel, video: Path, at: datetime | None = None
) -> ReelfactoryError:
    with pytest.raises(ReelfactoryError) as raised:
        channel.send(video, POST, at)
    return raised.value


def everything_said(error: ReelfactoryError) -> str:
    hint = error.fix_hint if isinstance(error, ToolNotReadyError) else ""
    return f"{error} {hint} {error!r}"


def assert_no_secret(text: str, server: PlayedYoutube) -> None:
    for secret in (*SECRETS, f"{server.base}/session", "/session/"):
        assert secret not in text


def test_b123_a_whole_upload_sends_every_field_and_all_bytes_in_order(
    youtube: PlayedYoutube, video: Path
) -> None:
    arrival = channel_for(youtube).send(video, POST, None)

    assert arrival.link == f"https://studio.youtube.com/video/{VIDEO_ID}/edit"
    assert arrival.video_id == VIDEO_ID  # B129
    (session,) = youtube.sessions
    assert session.fields == {
        "snippet": {
            "title": "একটি কফির গল্প",
            "description": "কফি কোথা থেকে আসে?\nদ্বিতীয় লাইন",
            "tags": ["কফি", "bean", "২০২৮"],
            "categoryId": "27",
            "defaultLanguage": "bn",
            "defaultAudioLanguage": "bn",
        },
        "status": {
            "privacyStatus": "private",
            "selfDeclaredMadeForKids": False,
            "containsSyntheticMedia": True,
        },
    }
    assert bytes(session.data) == video.read_bytes()
    assert session.headers["x-upload-content-length"] == str(FILE_SIZE)
    assert session.headers["x-upload-content-type"] == "video/mp4"
    assert session.headers["content-type"] == "application/json; charset=UTF-8"
    assert session.headers["authorization"] == f"Bearer {ACCESS_TOKEN}"


def test_b133_an_old_login_with_two_permissions_still_sends(
    youtube: PlayedYoutube, video: Path
) -> None:
    """A login from before `reel insights` has only the two old permissions; export still works."""
    youtube.token_answer = Answer(
        200,
        {
            "access_token": ACCESS_TOKEN,
            "scope": "https://www.googleapis.com/auth/youtube.upload "
            "https://www.googleapis.com/auth/youtube.readonly",
        },
    )

    arrival = channel_for(youtube).send(video, POST, None)

    assert arrival.video_id == VIDEO_ID
    assert bytes(youtube.sessions[0].data) == video.read_bytes()


def test_b123_the_token_request_is_a_refresh_grant_for_each_call(
    youtube: PlayedYoutube, video: Path
) -> None:
    channel = channel_for(youtube)
    channel.who_is_logged_in()
    channel.send(video, POST, None)

    forms = [seen.form for seen in youtube.requests if seen.path.startswith("/token")]
    assert (
        forms
        == [
            {
                "grant_type": "refresh_token",
                "refresh_token": REFRESH_TOKEN,
                "client_id": CLIENT_ID,
                "client_secret": CLIENT_SECRET,
            }
        ]
        * 2
    )


def test_b123_the_pieces_go_in_order_with_their_byte_ranges(
    youtube: PlayedYoutube, video: Path
) -> None:
    channel_for(youtube).send(video, POST, None)

    assert youtube.piece_log == [
        (f"bytes 0-{PIECE - 1}/{FILE_SIZE}", PIECE),
        (f"bytes {PIECE}-{2 * PIECE - 1}/{FILE_SIZE}", PIECE),
        (f"bytes {2 * PIECE}-{FILE_SIZE - 1}/{FILE_SIZE}", 100_000),
    ]


def test_b123_a_scheduled_video_is_private_with_its_time_in_utc(
    youtube: PlayedYoutube, video: Path
) -> None:
    moment = datetime(2027, 1, 5, 19, 0, tzinfo=timezone(timedelta(hours=6)))

    channel_for(youtube).send(video, POST, moment)

    (session,) = youtube.sessions
    status = session.fields["status"]
    assert isinstance(status, dict)
    assert status["privacyStatus"] == "private"
    assert status["publishAt"] == "2027-01-05T13:00:00Z"


def test_b123_a_draft_has_no_publish_time(youtube: PlayedYoutube, video: Path) -> None:
    channel_for(youtube).send(video, POST, None)

    status = youtube.sessions[0].fields["status"]
    assert isinstance(status, dict)
    assert "publishAt" not in status


def test_b123_a_time_without_a_zone_is_refused(youtube: PlayedYoutube, video: Path) -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        channel_for(youtube).send(video, POST, datetime(2027, 1, 5, 19, 0))
    assert youtube.sessions == []


def test_b123_a_drop_halfway_through_a_piece_goes_on_where_it_stopped(
    youtube: PlayedYoutube, video: Path
) -> None:
    waits: list[float] = []
    youtube.drop_after_bytes = PIECE // 2

    arrival = channel_for(youtube, waits=waits).send(video, POST, None)

    assert arrival.link.endswith(f"{VIDEO_ID}/edit")
    (session,) = youtube.sessions
    assert bytes(session.data) == video.read_bytes()
    # No byte was sent twice: the retry began exactly where the server's Range said.
    assert youtube.piece_bytes_read == FILE_SIZE
    assert f"bytes {PIECE // 2}-{PIECE // 2 + PIECE - 1}/{FILE_SIZE}" in [
        entry[0] for entry in youtube.piece_log
    ]
    assert waits == [1]


def test_b123_a_busy_answer_is_asked_about_and_the_piece_sent_again(
    youtube: PlayedYoutube, video: Path
) -> None:
    waits: list[float] = []
    youtube.busy_pieces = 1

    channel_for(youtube, waits=waits).send(video, POST, None)

    assert bytes(youtube.sessions[0].data) == video.read_bytes()
    assert len(youtube.sessions) == 1
    assert waits == [1]


def test_b123_a_drop_after_the_last_byte_makes_no_second_video(
    youtube: PlayedYoutube, video: Path
) -> None:
    youtube.drop_after_last_byte = True

    arrival = channel_for(youtube).send(video, POST, None)

    assert arrival.link.endswith(f"{VIDEO_ID}/edit")
    assert len(youtube.sessions) == 1
    assert bytes(youtube.sessions[0].data) == video.read_bytes()
    starts = [seen for seen in youtube.requests if seen.method == "POST" and "/upload" in seen.path]
    assert len(starts) == 1


def test_b123_an_expired_session_stops_and_says_to_export_again(
    youtube: PlayedYoutube, video: Path
) -> None:
    youtube.drop_after_bytes = 10
    youtube.ask_answer = Answer(404, {})

    error = failure_of(channel_for(youtube), video)

    assert isinstance(error, ToolNotReadyError)
    assert "expired" in str(error)
    assert "reel export" in error.fix_hint
    assert len(youtube.sessions) == 1
    assert_no_secret(everything_said(error), youtube)


def test_b123_giving_up_after_the_asks_is_a_temporary_error(
    youtube: PlayedYoutube, video: Path
) -> None:
    youtube.busy_pieces = 100
    waits: list[float] = []

    error = failure_of(channel_for(youtube, waits=waits, asks=3), video)

    assert isinstance(error, TemporaryError)
    assert waits == [1, 2, 4]
    assert len(youtube.sessions) == 1


def test_b123_the_start_answering_without_an_address_is_an_error(
    youtube: PlayedYoutube, video: Path
) -> None:
    youtube.no_location = True

    error = failure_of(channel_for(youtube), video)

    assert isinstance(error, ToolNotReadyError)


def test_b125_an_ended_login_says_to_connect_again(youtube: PlayedYoutube, video: Path) -> None:
    youtube.token_answer = Answer(
        400, {"error": "invalid_grant", "error_description": "Token has been expired or revoked."}
    )

    error = failure_of(channel_for(youtube), video)

    assert isinstance(error, ToolNotReadyError)
    assert "ended" in str(error)
    assert error.fix_hint == "run `reel connect --youtube` again"
    assert_no_secret(everything_said(error), youtube)
    assert youtube.sessions == []


def test_b125_an_ended_login_also_stops_who_is_logged_in(youtube: PlayedYoutube) -> None:
    youtube.token_answer = Answer(400, {"error": "invalid_grant"})

    with pytest.raises(ToolNotReadyError) as raised:
        channel_for(youtube).who_is_logged_in()

    assert "reel connect --youtube" in raised.value.fix_hint


def test_b125_a_401_while_uploading_says_to_connect_again(
    youtube: PlayedYoutube, video: Path
) -> None:
    youtube.start_answer = Answer(401, {"error": {"code": 401, "message": "Invalid Credentials"}})

    error = failure_of(channel_for(youtube), video)

    assert isinstance(error, ToolNotReadyError)
    assert "reel connect --youtube" in error.fix_hint


def test_b123_the_daily_limit_is_told_plainly(youtube: PlayedYoutube, video: Path) -> None:
    youtube.start_answer = Answer(
        403,
        {"error": {"code": 403, "message": "quota", "errors": [{"reason": "quotaExceeded"}]}},
    )

    error = failure_of(channel_for(youtube), video)

    assert isinstance(error, ToolNotReadyError)
    assert "daily upload limit" in str(error)
    assert "tomorrow" in error.fix_hint


def test_b123_the_upload_limit_during_a_piece_is_told_plainly(
    youtube: PlayedYoutube, video: Path
) -> None:
    youtube.piece_answer = Answer(
        403,
        {"error": {"code": 403, "message": "x", "errors": [{"reason": "uploadLimitExceeded"}]}},
    )

    error = failure_of(channel_for(youtube), video)

    assert "daily upload limit" in str(error)


def test_b123_another_refusal_gives_youtubes_own_words(youtube: PlayedYoutube, video: Path) -> None:
    youtube.start_answer = Answer(
        400,
        {
            "error": {
                "code": 400,
                "message": "The request metadata specifies an invalid video title.",
                "errors": [{"reason": "invalidTitle"}],
            }
        },
    )

    error = failure_of(channel_for(youtube), video)

    assert isinstance(error, ToolNotReadyError)
    assert "invalidTitle: The request metadata specifies an invalid video title." in str(error)
    assert_no_secret(everything_said(error), youtube)


def test_b123_a_busy_start_is_temporary(youtube: PlayedYoutube, video: Path) -> None:
    youtube.start_answer = Answer(503, {})

    assert isinstance(failure_of(channel_for(youtube), video), TemporaryError)


def test_b123_who_is_logged_in_gives_the_channel(youtube: PlayedYoutube) -> None:
    account = channel_for(youtube).who_is_logged_in()

    assert (account.id, account.name) == ("UC-made-up", "Café Kolkata")


def test_b125_missing_keys_name_what_to_put_in_env(youtube: PlayedYoutube, video: Path) -> None:
    error = failure_of(channel_for(youtube, client_id=None, client_secret=None), video)

    assert isinstance(error, ToolNotReadyError)
    assert "YOUTUBE_CLIENT_ID and YOUTUBE_CLIENT_SECRET not set" in str(error)
    assert ".env" in error.fix_hint
    assert youtube.requests == []


def test_b125_a_missing_refresh_token_says_to_connect(youtube: PlayedYoutube, video: Path) -> None:
    error = failure_of(channel_for(youtube, refresh_token=None), video)

    assert isinstance(error, ToolNotReadyError)
    assert error.fix_hint == "run `reel connect --youtube`"
    assert youtube.requests == []


def test_b125_no_message_holds_a_secret_or_the_session_address(
    youtube: PlayedYoutube, video: Path
) -> None:
    youtube.piece_answer = Answer(400, {"error": {"code": 400, "message": "bad piece"}})

    error = failure_of(channel_for(youtube), video)

    assert_no_secret(everything_said(error), youtube)
    assert urllib.parse.urlsplit(youtube.base).netloc not in everything_said(error)


def test_a_piece_size_that_is_not_a_multiple_of_256_kib_is_refused(
    youtube: PlayedYoutube,
) -> None:
    with pytest.raises(ValueError, match="multiple"):
        YoutubeChannel("a", "b", "c", SETTINGS, "bn", piece_bytes=1000)


def test_a_lost_connection_to_googles_token_call_is_temporary(video: Path) -> None:
    server = PlayedYoutube()
    channel = channel_for(server)
    server.stop()

    with pytest.raises(TemporaryError):
        channel.send(video, POST, None)


def test_b123_a_lost_connection_at_the_start_is_temporary_and_sends_nothing(
    youtube: PlayedYoutube, video: Path
) -> None:
    youtube.drop_the_start = True

    error = failure_of(channel_for(youtube), video)

    assert isinstance(error, TemporaryError)
    assert [seen.path.split("?")[0] for seen in youtube.requests] == [
        "/token",
        "/upload/youtube/v3/videos",
    ]
    assert youtube.sessions == []
    assert youtube.piece_log == []


def test_b123_a_308_that_kept_nothing_waits_and_sends_the_same_range_again(
    youtube: PlayedYoutube, video: Path
) -> None:
    waits: list[float] = []
    youtube.forgetful_pieces = 1

    channel_for(youtube, waits=waits).send(video, POST, None)

    first = f"bytes 0-{PIECE - 1}/{FILE_SIZE}"
    assert [entry[0] for entry in youtube.piece_log[:2]] == [first, first]
    assert waits == [1]
    assert len(youtube.sessions) == 1
    assert bytes(youtube.sessions[0].data) == video.read_bytes()
    assert youtube.piece_bytes_read == FILE_SIZE + PIECE  # the forgotten piece was read once


def test_b123_giving_up_says_to_look_in_studio_first(youtube: PlayedYoutube, video: Path) -> None:
    youtube.busy_pieces = 100

    error = failure_of(channel_for(youtube, asks=1), video)

    assert isinstance(error, TemporaryError)
    assert "look in YouTube Studio before running `reel export` again" in str(error)
    assert "try again" not in str(error)


def test_b123_a_range_covering_the_whole_file_says_to_look_in_studio_first(
    youtube: PlayedYoutube, video: Path
) -> None:
    youtube.busy_pieces = 1
    youtube.ask_answer = Answer(308, {})
    youtube.ask_headers = {"Range": f"bytes=0-{FILE_SIZE - 1}"}

    error = failure_of(channel_for(youtube), video)

    assert isinstance(error, ToolNotReadyError)
    assert error.fix_hint == "look in YouTube Studio before running `reel export` again"


# --- the thumbnail (B126) ---


@pytest.fixture
def picture(tmp_path: Path) -> Path:
    path = tmp_path / "scene-1-1.png"
    path.write_bytes(b"a picture")
    return path


def thumbnail_failure_of(channel: YoutubeChannel, picture: Path) -> ReelfactoryError:
    with pytest.raises(ReelfactoryError) as raised:
        channel.set_thumbnail(VIDEO_ID, picture)
    return raised.value


def test_b126_the_thumbnail_goes_only_after_youtube_has_processed_the_video(
    youtube: PlayedYoutube, picture: Path
) -> None:
    youtube.processing_answers = [
        Answer(200, {"items": []}),
        processing("processing"),
        Answer(503, {}),
    ]
    waits: list[float] = []

    channel_for(youtube, waits=waits).set_thumbnail(VIDEO_ID, picture)

    assert waits == [5, 5, 5]
    assert youtube.thumbnails == [
        (f"/thumbnails/set?uploadType=media&videoId={VIDEO_ID}", "image/png", b"a picture")
    ]
    asked = [seen.path for seen in youtube.requests if seen.path.startswith("/videos")]
    assert asked == [f"/videos?part=processingDetails&id={VIDEO_ID}"] * 4
    assert youtube.requests[-1].headers["authorization"] == f"Bearer {ACCESS_TOKEN}"


def test_b126_a_jpg_is_sent_as_a_jpeg(youtube: PlayedYoutube, tmp_path: Path) -> None:
    picture = tmp_path / "own.JPG"
    picture.write_bytes(b"jpeg")

    channel_for(youtube).set_thumbnail(VIDEO_ID, picture)

    assert youtube.thumbnails[0][1] == "image/jpeg"


def test_b126_processing_that_never_ends_stops_at_the_time_limit(
    youtube: PlayedYoutube, picture: Path
) -> None:
    youtube.processing_answers = [processing("processing")] * 50
    waits: list[float] = []

    error = thumbnail_failure_of(channel_for(youtube, waits=waits), picture)

    assert "still processing" in str(error)
    assert sum(waits) == 20
    assert youtube.thumbnails == []


@pytest.mark.parametrize("status", ["failed", "terminated"])
def test_b126_a_video_youtube_cannot_process_gets_no_thumbnail(
    youtube: PlayedYoutube, picture: Path, status: str
) -> None:
    youtube.processing_answers = [processing(status)]

    error = thumbnail_failure_of(channel_for(youtube), picture)

    assert "could not process the video" in str(error)
    assert youtube.thumbnails == []


def test_b126_b125_a_channel_that_may_not_set_thumbnails_is_told_to_verify(
    youtube: PlayedYoutube, picture: Path
) -> None:
    youtube.thumbnail_answer = Answer(
        403, {"error": {"message": "No permission", "errors": [{"reason": "forbidden"}]}}
    )

    error = thumbnail_failure_of(channel_for(youtube), picture)

    assert "YouTube refused the thumbnail (forbidden: No permission)" in str(error)
    assert "youtube.com/verify" in everything_said(error)
    assert_no_secret(everything_said(error), youtube)


def test_b126_a_refused_question_about_the_processing_stops(
    youtube: PlayedYoutube, picture: Path
) -> None:
    youtube.processing_answers = [Answer(403, {"error": {"message": "No scope"}})]

    error = thumbnail_failure_of(channel_for(youtube), picture)

    assert "YouTube refused to say if the video is processed (No scope)" in str(error)


def test_b126_a_lost_connection_on_the_thumbnail_is_a_temporary_error(
    youtube: PlayedYoutube, picture: Path
) -> None:
    youtube.drop_the_thumbnail = True

    error = thumbnail_failure_of(channel_for(youtube), picture)

    assert isinstance(error, TemporaryError)


def test_b126_a_picture_that_is_gone_is_said_before_anything_is_asked(
    youtube: PlayedYoutube, tmp_path: Path
) -> None:
    error = thumbnail_failure_of(channel_for(youtube), tmp_path / "gone.png")

    assert "the picture cannot be read" in str(error)
    assert youtube.requests == []


@pytest.mark.parametrize(
    "body",
    [
        {"items": ["odd"]},
        {"items": [{"processingDetails": None}]},
        {"items": [{"processingDetails": {"processingStatus": 1}}]},
    ],
)
def test_b126_an_odd_answer_about_the_processing_counts_as_not_yet(
    youtube: PlayedYoutube, picture: Path, body: dict[str, object]
) -> None:
    youtube.processing_answers = [Answer(200, body)]

    channel_for(youtube).set_thumbnail(VIDEO_ID, picture)

    assert len(youtube.thumbnails) == 1
