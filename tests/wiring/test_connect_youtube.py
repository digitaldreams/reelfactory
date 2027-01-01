"""`reel connect --youtube` through the wiring: a played Google, a made-up project (B123, B125)."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from google_server import (
    ACCESS_TOKEN,
    CLIENT_ID,
    CLIENT_SECRET,
    CODE,
    REFRESH_TOKEN,
    Answer,
    PlayedGoogle,
)
from pretend_browser import PretendBrowser

from reelfactory.application.outcome import RunOutcome
from reelfactory.domain.exit_codes import ExitCode
from reelfactory.wiring import connect_login
from reelfactory.wiring.connecting import connect_youtube
from reelfactory.wiring.secrets import read_secrets

ENV = f"# mine\nYOUTUBE_CLIENT_ID={CLIENT_ID}\nYOUTUBE_CLIENT_SECRET={CLIENT_SECRET}\nOTHER=keep\n"


@pytest.fixture
def google() -> Iterator[PlayedGoogle]:
    server = PlayedGoogle()
    yield server
    server.stop()


def connect(
    project: Path, google: PlayedGoogle, browser: PretendBrowser, wait_seconds: float = 5
) -> RunOutcome:
    return connect_youtube(project, browser, google.addresses, wait_seconds, {})


def assert_no_secret(text: str) -> None:
    for secret in (CLIENT_ID, CLIENT_SECRET, CODE, ACCESS_TOKEN, REFRESH_TOKEN):
        assert secret not in text


def test_b123_a_whole_login_saves_the_token_and_prints_the_channel(
    tmp_path: Path, google: PlayedGoogle
) -> None:
    (tmp_path / ".env").write_text(ENV, encoding="utf-8")
    (tmp_path / ".env").chmod(0o644)

    outcome = connect(tmp_path, google, PretendBrowser())

    assert outcome.exit_code is ExitCode.BUILT_CLEAN
    assert "Café Kolkata" in outcome.message
    assert "UC-made-up" in outcome.message
    assert "youtube_channel_id" in outcome.message
    assert_no_secret(outcome.message)
    env = tmp_path / ".env"
    assert env.read_text(encoding="utf-8") == ENV + f"YOUTUBE_REFRESH_TOKEN={REFRESH_TOKEN}\n"
    assert env.stat().st_mode & 0o777 == 0o600


def test_b123_a_new_login_replaces_the_old_token_and_keeps_the_rest(
    tmp_path: Path, google: PlayedGoogle
) -> None:
    (tmp_path / ".env").write_text(ENV + "YOUTUBE_REFRESH_TOKEN=old\nLAST=1\n", encoding="utf-8")

    connect(tmp_path, google, PretendBrowser())

    saved = read_secrets(tmp_path, ["YOUTUBE_REFRESH_TOKEN", "OTHER", "LAST"], {})
    assert saved == {"YOUTUBE_REFRESH_TOKEN": REFRESH_TOKEN, "OTHER": "keep", "LAST": "1"}


@pytest.mark.parametrize("how", ["wrong_state", "denied", "no_code", "never"])
def test_b123_a_failed_login_stops_with_exit_3_and_leaves_the_env_as_it_was(
    tmp_path: Path, google: PlayedGoogle, how: str
) -> None:
    (tmp_path / ".env").write_text(ENV, encoding="utf-8")

    outcome = connect(tmp_path, google, PretendBrowser(how), wait_seconds=0.3)

    assert outcome.exit_code is ExitCode.STOPPED_BY_ERROR
    if how == "never":
        assert "no answer came from the browser in time" in outcome.message
    assert "reel connect --youtube" in outcome.message
    assert_no_secret(outcome.message)
    assert (tmp_path / ".env").read_text(encoding="utf-8") == ENV


def test_b123_a_google_error_leaves_the_env_as_it_was(tmp_path: Path, google: PlayedGoogle) -> None:
    (tmp_path / ".env").write_text(ENV, encoding="utf-8")
    google.token_answer = Answer(400, {"error": "invalid_grant"})

    outcome = connect(tmp_path, google, PretendBrowser())

    assert outcome.exit_code is ExitCode.STOPPED_BY_ERROR
    assert "invalid_grant" in outcome.message
    assert_no_secret(outcome.message)
    assert (tmp_path / ".env").read_text(encoding="utf-8") == ENV


def test_b133_an_unticked_permission_stops_and_saves_nothing(
    tmp_path: Path, google: PlayedGoogle
) -> None:
    (tmp_path / ".env").write_text(ENV, encoding="utf-8")
    google.token_answer = Answer(
        200,
        {
            "access_token": ACCESS_TOKEN,
            "refresh_token": REFRESH_TOKEN,
            "scope": "https://www.googleapis.com/auth/youtube.upload "
            "https://www.googleapis.com/auth/youtube.readonly",
        },
    )

    outcome = connect(tmp_path, google, PretendBrowser())

    assert outcome.exit_code is ExitCode.STOPPED_BY_ERROR
    assert "yt-analytics.readonly" in outcome.message
    assert "tick" in outcome.message
    assert_no_secret(outcome.message)
    assert (tmp_path / ".env").read_text(encoding="utf-8") == ENV


@pytest.mark.parametrize(
    ("env", "named", "not_named"),
    [
        (f"YOUTUBE_CLIENT_SECRET={CLIENT_SECRET}\n", "YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET"),
        (f"YOUTUBE_CLIENT_ID={CLIENT_ID}\n", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_CLIENT_ID"),
        ("", "YOUTUBE_CLIENT_ID and YOUTUBE_CLIENT_SECRET", "zzz"),
    ],
)
def test_b123_a_missing_client_id_or_secret_stops_at_once_naming_the_name(
    tmp_path: Path, google: PlayedGoogle, env: str, named: str, not_named: str
) -> None:
    (tmp_path / ".env").write_text(env, encoding="utf-8")
    browser = PretendBrowser()

    outcome = connect(tmp_path, google, browser)

    assert outcome.exit_code is ExitCode.BRIEF_WRONG
    assert named in outcome.message
    assert not_named not in outcome.message
    assert ".env" in outcome.message
    assert_no_secret(outcome.message)
    assert browser.address == ""  # the browser was never opened
    assert google.requests == []


def test_b125_a_broken_env_file_stops_without_showing_values(
    tmp_path: Path, google: PlayedGoogle
) -> None:
    (tmp_path / ".env").write_bytes(b"\xff\xfe\x00bad")

    outcome = connect(tmp_path, google, PretendBrowser())

    assert outcome.exit_code is ExitCode.BRIEF_WRONG
    assert ".env" in outcome.message


def test_b123_without_a_place_named_it_says_to_add_youtube(tmp_path: Path) -> None:
    outcome = connect_login(tmp_path, youtube=False)

    assert outcome.exit_code is ExitCode.BRIEF_WRONG
    assert "--youtube" in outcome.message


def test_b123_a_write_error_after_a_good_login_is_told_without_a_secret(
    tmp_path: Path, google: PlayedGoogle
) -> None:
    (tmp_path / ".env").write_text(ENV, encoding="utf-8")
    tmp_path.chmod(0o500)  # the folder cannot take the new file
    try:
        outcome = connect(tmp_path, google, PretendBrowser())
    finally:
        tmp_path.chmod(0o700)

    assert outcome.exit_code is ExitCode.STOPPED_BY_ERROR
    assert str(tmp_path / ".env") in outcome.message
    assert_no_secret(outcome.message)
    assert (tmp_path / ".env").read_text(encoding="utf-8") == ENV
