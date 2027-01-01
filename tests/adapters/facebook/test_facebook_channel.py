"""The Facebook channel against a played Facebook: whole uploads, drops, refusals (B124, B125)."""

import calendar
from collections.abc import Iterator
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from facebook_server import (
    ALL_SECRETS,
    PAGE_TOKEN,
    UPLOAD_SECRET,
    VIDEO_ID,
    Answer,
    PlayedFacebook,
    facebook_error,
    granted,
)

from reelfactory.adapters.facebook import FacebookChannel
from reelfactory.domain.errors import (
    ReelfactoryError,
    TemporaryError,
    ToolNotReadyError,
    UnknownError,
)
from reelfactory.domain.export import Account
from reelfactory.domain.post import PostText
from reelfactory.domain.profile import ExportSettings

FILE_SIZE = 200_000
LOOK = "look in Meta Business Suite before trying again"
TEXT = "কফি কোথা থেকে আসে?\nদ্বিতীয় লাইন #কফি ২০২৮"
POST = PostText(facebook=TEXT)
SETTINGS = ExportSettings(
    ai_label=True,
    made_for_kids=False,
    youtube_channel_id="UC1",
    youtube_category=27,
    facebook_page_id="1122",
)
DHAKA = timezone(timedelta(hours=6))


class Waits:
    """A made-up clock: sleeping moves the time on and is remembered, nobody really waits."""

    def __init__(self) -> None:
        self.now = 1000.0
        self.slept: list[float] = []

    def sleep(self, seconds: float) -> None:
        self.slept.append(seconds)
        self.now += seconds

    def clock(self) -> float:
        return self.now


@pytest.fixture
def facebook() -> Iterator[PlayedFacebook]:
    server = PlayedFacebook()
    yield server
    server.stop()


@pytest.fixture
def video(tmp_path: Path) -> Path:
    path = tmp_path / "reel.mp4"
    path.write_bytes(bytes(index % 251 for index in range(FILE_SIZE)))
    return path


@pytest.fixture
def waits() -> Waits:
    return Waits()


def channel_for(
    server: PlayedFacebook,
    waits: Waits,
    token: str | None = PAGE_TOKEN,
    settings: ExportSettings = SETTINGS,
    asks: int = 3,
) -> FacebookChannel:
    return FacebookChannel(
        token,
        settings,
        server.addresses,
        timeout_seconds=5,
        asks=asks,
        wait_seconds=1,
        processing_limit_seconds=30,
        poll_seconds=5,
        sleep=waits.sleep,
        clock=waits.clock,
    )


def failure_of(
    channel: FacebookChannel, video: Path, at: datetime | None = None
) -> ToolNotReadyError | TemporaryError:
    with pytest.raises(ReelfactoryError) as raised:
        channel.send(video, POST, at)
    error = raised.value
    assert isinstance(error, ToolNotReadyError | TemporaryError)
    assert_no_secret(error)
    return error


def assert_no_secret(error: ReelfactoryError) -> None:
    """B125: neither the message, the hint, the repr nor the address of the upload shows one."""
    texts = [str(error), repr(error)]
    if isinstance(error, ToolNotReadyError):
        texts.append(error.fix_hint)
    for text in texts:
        for secret in ALL_SECRETS:
            assert secret not in text
        assert "127.0.0.1" not in text
        assert "rupload" not in text


def test_b124_who_is_logged_in_is_the_page_and_the_token_goes_in_a_header(
    facebook: PlayedFacebook, waits: Waits
) -> None:
    account = channel_for(facebook, waits).who_is_logged_in()

    assert account == Account(id="1122", name="কফি পেজ")
    (seen,) = facebook.requests
    assert seen.headers["authorization"] == f"OAuth {PAGE_TOKEN}"
    assert PAGE_TOKEN not in seen.path
    assert seen.query == {"fields": "id,name"}


def test_b125_no_saved_login_says_to_connect(facebook: PlayedFacebook, waits: Waits) -> None:
    channel = channel_for(facebook, waits, token=None)

    with pytest.raises(ToolNotReadyError) as raised:
        channel.who_is_logged_in()

    assert "no Facebook login" in str(raised.value)
    assert raised.value.fix_hint == "run `reel connect --facebook`"
    assert facebook.requests == []


def test_b125_a_cancelled_token_says_to_connect_again(
    facebook: PlayedFacebook, waits: Waits
) -> None:
    facebook.me_answer = facebook_error(190, f"Error validating access token {PAGE_TOKEN}")

    with pytest.raises(ToolNotReadyError) as raised:
        channel_for(facebook, waits).who_is_logged_in()

    assert "run `reel connect --facebook` again" in raised.value.fix_hint
    assert_no_secret(raised.value)


def test_b134_an_old_login_with_three_permissions_still_sends(
    facebook: PlayedFacebook, waits: Waits, video: Path
) -> None:
    """The channel never asks which permissions the token has, so an older login still exports."""
    facebook.permissions_answer = granted(
        "pages_show_list", "pages_read_engagement", "pages_manage_posts"
    )

    arrival = channel_for(facebook, waits).send(video, POST, None)

    assert arrival.video_id == VIDEO_ID
    assert bytes(facebook.received) == video.read_bytes()
    assert not [seen for seen in facebook.requests if seen.path.endswith("/permissions")]


def test_b124_a_draft_sends_every_field_and_the_whole_file(
    facebook: PlayedFacebook, waits: Waits, video: Path
) -> None:
    arrival = channel_for(facebook, waits).send(video, POST, None)

    assert arrival.link == f"https://www.facebook.com/reel/{VIDEO_ID}"
    assert arrival.video_id == VIDEO_ID  # B129
    start, finish = facebook.forms
    assert start == {"upload_phase": "start"}
    assert finish == {
        "upload_phase": "finish",
        "video_id": VIDEO_ID,
        "video_state": "DRAFT",
        "description": TEXT,
        "is_ai_generated": "true",
    }
    assert bytes(facebook.received) == video.read_bytes()
    (headers,) = facebook.send_headers
    assert headers["authorization"] == f"OAuth {PAGE_TOKEN}"
    assert headers["offset"] == "0"
    assert headers["file_size"] == str(FILE_SIZE)
    assert headers["content-length"] == str(FILE_SIZE)
    assert waits.slept == []


def test_b124_a_scheduled_send_gives_the_unix_time_of_a_zoned_time(
    facebook: PlayedFacebook, waits: Waits, video: Path
) -> None:
    moment = datetime(2027, 1, 5, 19, 0, tzinfo=DHAKA)  # 13:00 UTC

    channel_for(facebook, waits).send(video, POST, moment)

    (finish,) = facebook.finishes()
    assert finish["video_state"] == "SCHEDULED"
    assert finish["scheduled_publish_time"] == str(calendar.timegm((2027, 1, 5, 13, 0, 0)))
    assert finish["description"] == TEXT


def test_b124_the_ai_label_off_is_sent_as_false(
    facebook: PlayedFacebook, waits: Waits, video: Path
) -> None:
    settings = SETTINGS.model_copy(update={"ai_label": False})

    channel_for(facebook, waits, settings=settings).send(video, POST, None)

    assert facebook.finishes()[0]["is_ai_generated"] == "false"


def test_b124_a_time_without_a_zone_is_refused(
    facebook: PlayedFacebook, waits: Waits, video: Path
) -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        channel_for(facebook, waits).send(video, POST, datetime(2027, 1, 5, 19, 0))

    assert facebook.requests == []


def test_b124_a_drop_halfway_goes_on_from_the_bytes_facebook_has(
    facebook: PlayedFacebook, waits: Waits, video: Path
) -> None:
    facebook.drop_after_bytes = 70_000

    channel_for(facebook, waits).send(video, POST, None)

    assert facebook.upload_offsets == [0, 70_000]
    assert bytes(facebook.received) == video.read_bytes()  # every byte once, in order
    assert waits.slept == [1]
    assert len(facebook.finishes()) == 1


def test_b124_a_busy_send_is_asked_about_and_sent_again_from_where_it_stopped(
    facebook: PlayedFacebook, waits: Waits, video: Path
) -> None:
    facebook.busy_sends = 1

    channel_for(facebook, waits).send(video, POST, None)

    assert facebook.upload_offsets == [0, 0]
    assert bytes(facebook.received) == video.read_bytes()


def test_b124_a_drop_after_the_last_byte_sends_nothing_again(
    facebook: PlayedFacebook, waits: Waits, video: Path
) -> None:
    facebook.drop_after_bytes = FILE_SIZE

    channel_for(facebook, waits).send(video, POST, None)

    assert facebook.upload_offsets == [0]
    assert len(facebook.finishes()) == 1


def test_b124_a_send_that_never_works_gives_up_before_finish(
    facebook: PlayedFacebook, waits: Waits, video: Path
) -> None:
    facebook.busy_sends = 100

    error = failure_of(channel_for(facebook, waits, asks=3), video)

    assert isinstance(error, TemporaryError)
    assert waits.slept == [1, 2, 4]
    assert facebook.finishes() == []


def test_b124_a_video_facebook_refuses_gives_facebooks_own_words(
    facebook: PlayedFacebook, waits: Waits, video: Path
) -> None:
    facebook.start_answer = facebook_error(100, "The video is longer than 90 seconds")

    error = failure_of(channel_for(facebook, waits), video)

    assert isinstance(error, ToolNotReadyError)
    assert "The video is longer than 90 seconds" in str(error)
    assert facebook.upload_offsets == []


def test_b124_the_limit_of_a_day_is_told_in_facebooks_words(
    facebook: PlayedFacebook, waits: Waits, video: Path
) -> None:
    facebook.finish_answer = facebook_error(32, "Page request limit reached: 30 Reels a day")

    error = failure_of(channel_for(facebook, waits), video)

    assert "30 Reels a day" in str(error)
    assert len(facebook.finishes()) == 1


def test_b125_words_that_echo_the_token_and_the_address_show_neither(
    facebook: PlayedFacebook, waits: Waits, video: Path
) -> None:
    facebook.upload_answer = facebook_error(
        100, f"bad video at {facebook.upload_url} for {PAGE_TOKEN}"
    )

    error = failure_of(channel_for(facebook, waits), video)

    assert "bad video" in str(error)
    assert UPLOAD_SECRET not in str(error)


def test_b124_a_missing_permission_is_named_with_a_hint_to_connect_again(
    facebook: PlayedFacebook, waits: Waits, video: Path
) -> None:
    facebook.start_answer = facebook_error(200, "Requires pages_manage_posts permission")

    error = failure_of(channel_for(facebook, waits), video)

    assert isinstance(error, ToolNotReadyError)
    assert "a permission is missing" in str(error)
    assert "run `reel connect --facebook` again" in error.fix_hint


def test_b125_a_cancelled_token_during_the_upload_says_to_connect_again(
    facebook: PlayedFacebook, waits: Waits, video: Path
) -> None:
    facebook.start_answer = facebook_error(190, f"token {PAGE_TOKEN} was cancelled")

    error = failure_of(channel_for(facebook, waits), video)

    assert isinstance(error, ToolNotReadyError)
    assert "run `reel connect --facebook` again" in error.fix_hint


def test_b124_processing_that_fails_gives_facebooks_own_words_and_says_to_look(
    facebook: PlayedFacebook, waits: Waits, video: Path
) -> None:
    facebook.processing = "error"
    facebook.processing_errors = ["The video's aspect ratio is not supported", f"at {PAGE_TOKEN}"]

    error = failure_of(channel_for(facebook, waits), video)

    assert isinstance(error, ToolNotReadyError)
    assert "The video's aspect ratio is not supported" in str(error)
    assert error.fix_hint == LOOK


def test_b124_both_of_metas_words_for_a_finished_phase_end_the_wait(
    facebook: PlayedFacebook, waits: Waits, video: Path
) -> None:
    facebook.processing = "completed"  # the word in the table of Meta's guide

    arrival = channel_for(facebook, waits).send(video, POST, None)

    assert arrival.link.endswith(VIDEO_ID)
    assert waits.slept == []


def test_b124_a_refused_video_as_metas_guide_shows_it_stops_at_once_with_the_reason(
    facebook: PlayedFacebook, waits: Waits, video: Path
) -> None:
    refused = {"status": "not_started", "error": {"message": "Resolution too low."}}
    facebook.status_answer = Answer(
        200, {"status": {"video_status": "processing", "processing_phase": refused}}
    )

    error = failure_of(channel_for(facebook, waits), video)

    assert "Resolution too low." in str(error)
    assert isinstance(error, ToolNotReadyError)
    assert error.fix_hint == LOOK
    assert waits.slept == []


def test_b124_a_video_whose_whole_status_is_error_stops_at_once(
    facebook: PlayedFacebook, waits: Waits, video: Path
) -> None:
    facebook.status_answer = Answer(200, {"status": {"video_status": "error"}})

    error = failure_of(channel_for(facebook, waits), video)

    assert "no reason given" in str(error)
    assert waits.slept == []


def test_b124_processing_that_takes_a_while_is_asked_about_until_it_is_done(
    facebook: PlayedFacebook, waits: Waits, video: Path
) -> None:
    facebook.processing_polls_before_done = 2

    arrival = channel_for(facebook, waits).send(video, POST, None)

    assert arrival.link.endswith(VIDEO_ID)
    assert waits.slept == [5, 5]


def test_b124_processing_that_never_ends_stops_at_the_limit_and_says_to_look(
    facebook: PlayedFacebook, waits: Waits, video: Path
) -> None:
    facebook.processing = "in_progress"

    error = failure_of(channel_for(facebook, waits), video)

    assert "still processing" in str(error)
    assert isinstance(error, ToolNotReadyError)
    assert error.fix_hint == LOOK
    assert waits.now - 1000 >= 30
    assert len(facebook.finishes()) == 1


def test_b124_a_lost_finish_that_went_through_goes_on_without_sending_finish_again(
    facebook: PlayedFacebook, waits: Waits, video: Path
) -> None:
    facebook.drop_finish = "after"

    arrival = channel_for(facebook, waits).send(video, POST, None)

    assert arrival.link.endswith(VIDEO_ID)
    assert len(facebook.finishes()) == 1


def test_b124_a_lost_finish_that_is_not_settled_says_to_look_and_is_not_repeated(
    facebook: PlayedFacebook, waits: Waits, video: Path
) -> None:
    facebook.drop_finish = "before"

    error = failure_of(channel_for(facebook, waits), video)

    assert isinstance(error, ToolNotReadyError)
    assert "got no answer" in str(error)
    assert error.fix_hint == LOOK
    assert len(facebook.finishes()) == 1


def test_b124_a_lost_finish_whose_status_also_fails_says_to_look(
    facebook: PlayedFacebook, waits: Waits, video: Path
) -> None:
    facebook.drop_finish = "after"
    facebook.status_answer = Answer(503, {})

    error = failure_of(channel_for(facebook, waits), video)

    assert isinstance(error, ToolNotReadyError)
    assert error.fix_hint == LOOK
    assert len(facebook.finishes()) == 1


def test_b124_a_finish_answered_with_something_unreadable_that_went_through_goes_on(
    facebook: PlayedFacebook, waits: Waits, video: Path
) -> None:
    facebook.finish_unreadable = True

    arrival = channel_for(facebook, waits).send(video, POST, None)

    assert arrival.link.endswith(VIDEO_ID)
    assert len(facebook.finishes()) == 1


def test_b124_an_unreadable_finish_answer_whose_status_also_fails_says_to_look_not_to_log_in(
    facebook: PlayedFacebook, waits: Waits, video: Path
) -> None:
    facebook.finish_unreadable = True
    facebook.status_answer = Answer(503, {})

    error = failure_of(channel_for(facebook, waits), video)

    assert isinstance(error, ToolNotReadyError)
    assert error.fix_hint == LOOK
    assert len(facebook.finishes()) == 1


def test_b124_a_finish_that_does_not_say_success_is_settled_by_the_status_not_repeated(
    facebook: PlayedFacebook, waits: Waits, video: Path
) -> None:
    facebook.finish_answer = Answer(200, {"success": False})

    error = failure_of(channel_for(facebook, waits), video)

    assert isinstance(error, ToolNotReadyError)
    assert "got no answer" in str(error)
    assert error.fix_hint == LOOK
    assert len(facebook.finishes()) == 1


def test_b124_a_post_without_facebook_text_is_a_programming_mistake(
    facebook: PlayedFacebook, waits: Waits, video: Path
) -> None:
    with pytest.raises(ReelfactoryError, match="no Facebook text"):
        channel_for(facebook, waits).send(video, PostText(), None)


def test_b125_the_channel_shows_no_token_in_its_repr(
    facebook: PlayedFacebook, waits: Waits
) -> None:
    assert PAGE_TOKEN not in repr(channel_for(facebook, waits))


# --- the thumbnail (B136, B137) ---

# Every byte value, so a boundary that appears in the picture would break a careless body.
PICTURE_BYTES = bytes(range(256)) * 40 + b"\r\n--boundary--\r\n"


def picture_in(folder: Path, name: str = "14-thumbnail.png") -> Path:
    path = folder / name
    path.write_bytes(PICTURE_BYTES)
    return path


def test_b136_the_thumbnail_is_one_multipart_request_with_the_picture_and_is_preferred(
    facebook: PlayedFacebook, waits: Waits, tmp_path: Path
) -> None:
    picture = picture_in(tmp_path)

    channel_for(facebook, waits).set_thumbnail(VIDEO_ID, picture)

    (seen,) = facebook.thumbnails
    assert seen.path == f"/v27.0/{VIDEO_ID}/thumbnails"
    assert seen.fields == {"is_preferred": "true"}
    assert seen.file_field == "source"
    assert seen.file_name == "14-thumbnail.png"
    assert seen.picture == PICTURE_BYTES


@pytest.mark.parametrize(
    ("name", "kind"),
    [
        ("scene.png", b"image/png"),
        ("scene.JPG", b"image/jpeg"),
        ("scene.jpeg", b"image/jpeg"),
        ("scene.unknown", b"application/octet-stream"),
    ],
)
def test_b136_the_picture_is_sent_as_the_kind_its_name_says(
    facebook: PlayedFacebook, waits: Waits, tmp_path: Path, name: str, kind: bytes
) -> None:
    """A page without the number sends the scene's own picture, which may be a JPEG."""
    channel_for(facebook, waits).set_thumbnail(VIDEO_ID, picture_in(tmp_path, name))

    (seen,) = facebook.thumbnails
    assert b"Content-Type: " + kind + b"\r\n" in seen.raw


def test_b136_the_token_is_only_in_the_header_never_in_the_address_or_the_body(
    facebook: PlayedFacebook, waits: Waits, tmp_path: Path
) -> None:
    channel_for(facebook, waits).set_thumbnail(VIDEO_ID, picture_in(tmp_path))

    (seen,) = facebook.thumbnails
    assert seen.headers["authorization"] == f"OAuth {PAGE_TOKEN}"
    assert PAGE_TOKEN not in seen.path
    assert PAGE_TOKEN.encode() not in seen.raw


def test_b136_a_file_name_with_a_quote_or_a_line_break_cannot_break_the_body(
    facebook: PlayedFacebook, waits: Waits, tmp_path: Path
) -> None:
    picture = picture_in(tmp_path, 'odd"name\r\nX-Evil: 1.png')

    channel_for(facebook, waits).set_thumbnail(VIDEO_ID, picture)

    (seen,) = facebook.thumbnails
    assert seen.picture == PICTURE_BYTES
    assert seen.fields == {"is_preferred": "true"}
    assert b"\r\nX-Evil" not in seen.raw


def test_b136_the_boundary_is_never_one_the_picture_holds(
    facebook: PlayedFacebook, waits: Waits, tmp_path: Path
) -> None:
    channel = channel_for(facebook, waits)
    picture = picture_in(tmp_path)

    channel.set_thumbnail(VIDEO_ID, picture)
    channel.set_thumbnail(VIDEO_ID, picture)

    boundaries = {seen.headers["content-type"] for seen in facebook.thumbnails}
    assert len(boundaries) == 2  # a new one each time, and each body was read whole


def test_b137_a_thumbnail_facebook_refuses_gives_its_own_words_and_no_secret(
    facebook: PlayedFacebook, waits: Waits, tmp_path: Path
) -> None:
    facebook.thumbnail_answer = facebook_error(100, f"The image is too big {PAGE_TOKEN}")

    with pytest.raises(ToolNotReadyError) as raised:
        channel_for(facebook, waits).set_thumbnail(VIDEO_ID, picture_in(tmp_path))

    assert "Facebook refused the thumbnail" in str(raised.value)
    assert "The image is too big" in str(raised.value)
    assert_no_secret(raised.value)


def test_b137_a_missing_permission_names_pages_read_user_content_for_the_thumbnail(
    facebook: PlayedFacebook, waits: Waits, tmp_path: Path
) -> None:
    facebook.thumbnail_answer = facebook_error(200, "Requires a permission")

    with pytest.raises(ToolNotReadyError) as raised:
        channel_for(facebook, waits).set_thumbnail(VIDEO_ID, picture_in(tmp_path))

    assert "a permission is missing" in str(raised.value)
    assert "pages_read_user_content" in str(raised.value)
    assert "pages_read_user_content" in raised.value.fix_hint
    assert "run `reel connect --facebook` again" in raised.value.fix_hint


def test_b137_the_missing_permission_words_of_the_other_calls_stay_as_they_were(
    facebook: PlayedFacebook, waits: Waits, video: Path
) -> None:
    facebook.start_answer = facebook_error(200, "Requires pages_manage_posts permission")

    error = failure_of(channel_for(facebook, waits), video)

    assert "pages_read_user_content" not in str(error)
    assert isinstance(error, ToolNotReadyError)
    assert "pages_read_user_content" not in error.fix_hint


def test_b137_a_lost_connection_is_temporary_and_not_repeated(
    facebook: PlayedFacebook, waits: Waits, tmp_path: Path
) -> None:
    facebook.drop_thumbnail = True

    with pytest.raises(TemporaryError) as raised:
        channel_for(facebook, waits).set_thumbnail(VIDEO_ID, picture_in(tmp_path))

    assert_no_secret(raised.value)
    assert len(facebook.thumbnails) == 1


def test_b137_an_answer_without_success_is_not_taken_as_set(
    facebook: PlayedFacebook, waits: Waits, tmp_path: Path
) -> None:
    facebook.thumbnail_answer = Answer(200, {"success": False})

    with pytest.raises(ToolNotReadyError, match="did not accept the thumbnail"):
        channel_for(facebook, waits).set_thumbnail(VIDEO_ID, picture_in(tmp_path))


def test_b137_a_picture_that_cannot_be_read_is_an_unknown_error_without_a_call(
    facebook: PlayedFacebook, waits: Waits, tmp_path: Path
) -> None:
    with pytest.raises(UnknownError, match="cannot be read"):
        channel_for(facebook, waits).set_thumbnail(VIDEO_ID, tmp_path / "gone.png")

    assert facebook.thumbnails == []


def test_b137_no_saved_login_says_to_connect_before_any_call(
    facebook: PlayedFacebook, waits: Waits, tmp_path: Path
) -> None:
    with pytest.raises(ToolNotReadyError) as raised:
        channel_for(facebook, waits, token=None).set_thumbnail(VIDEO_ID, picture_in(tmp_path))

    assert "reel connect" in raised.value.fix_hint
    assert facebook.thumbnails == []
