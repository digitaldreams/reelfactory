"""The YouTube login against a played Google and a pretend browser (B123, B125). No real network."""

import base64
import hashlib
import urllib.parse
from collections.abc import Iterator

import pytest
from google_server import (
    ACCESS_TOKEN,
    CLIENT_ID,
    CLIENT_SECRET,
    CODE,
    GRANTED_SCOPES,
    REFRESH_TOKEN,
    Answer,
    PlayedGoogle,
)
from pretend_browser import PretendBrowser

from reelfactory.adapters.youtube import log_in
from reelfactory.domain.errors import ReelfactoryError, TemporaryError, ToolNotReadyError

SECRETS = (CLIENT_ID, CLIENT_SECRET, CODE, ACCESS_TOKEN, REFRESH_TOKEN)


@pytest.fixture
def google() -> Iterator[PlayedGoogle]:
    server = PlayedGoogle()
    yield server
    server.stop()


def log_in_with(
    google: PlayedGoogle, browser: PretendBrowser, wait_seconds: float = 5
) -> ReelfactoryError | None:
    try:
        log_in(CLIENT_ID, CLIENT_SECRET, browser, google.addresses, wait_seconds)
    except ReelfactoryError as error:
        return error
    return None


def failure_text(error: ReelfactoryError) -> str:
    hint = error.fix_hint if isinstance(error, ToolNotReadyError) else ""
    return f"{error} {hint} {error!r}"


def assert_no_secret(text: str) -> None:
    for secret in SECRETS:
        assert secret not in text


def test_b123_a_whole_login_gives_the_refresh_token_and_the_channel(
    google: PlayedGoogle,
) -> None:
    browser = PretendBrowser()

    login = log_in(CLIENT_ID, CLIENT_SECRET, browser, google.addresses, 5)

    assert login.refresh_token == REFRESH_TOKEN
    assert (login.account.id, login.account.name) == ("UC-made-up", "Café Kolkata")
    channel_request = google.requests[-1]
    assert channel_request.headers["authorization"] == f"Bearer {ACCESS_TOKEN}"


def test_b123_the_browser_is_sent_the_scopes_pkce_and_offline_consent(
    google: PlayedGoogle,
) -> None:
    browser = PretendBrowser()
    log_in(CLIENT_ID, CLIENT_SECRET, browser, google.addresses, 5)

    asked = browser.query()

    assert asked["client_id"] == CLIENT_ID
    assert asked["response_type"] == "code"
    assert asked["scope"].split() == [
        "https://www.googleapis.com/auth/youtube.upload",
        "https://www.googleapis.com/auth/youtube.readonly",
        "https://www.googleapis.com/auth/yt-analytics.readonly",
    ]
    assert asked["access_type"] == "offline"
    assert asked["prompt"] == "consent"
    assert asked["code_challenge_method"] == "S256"
    assert asked["redirect_uri"].startswith("http://127.0.0.1:")
    assert len(asked["state"]) >= 20


def test_b123_the_token_request_carries_the_verifier_of_the_challenge(
    google: PlayedGoogle,
) -> None:
    browser = PretendBrowser()
    log_in(CLIENT_ID, CLIENT_SECRET, browser, google.addresses, 5)
    asked = browser.query()

    exchange = next(seen for seen in google.requests if seen.path == "/token")

    verifier = exchange.form["code_verifier"]
    assert 43 <= len(verifier) <= 128
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    assert base64.urlsafe_b64encode(digest).decode().rstrip("=") == asked["code_challenge"]
    assert exchange.form["grant_type"] == "authorization_code"
    assert exchange.form["code"] == CODE
    assert exchange.form["client_id"] == CLIENT_ID
    assert exchange.form["client_secret"] == CLIENT_SECRET
    assert exchange.form["redirect_uri"] == asked["redirect_uri"]


def test_b123_a_wrong_state_is_refused_and_the_code_is_never_exchanged(
    google: PlayedGoogle,
) -> None:
    error = log_in_with(google, PretendBrowser("wrong_state"))

    assert isinstance(error, ToolNotReadyError)
    assert "state" in str(error)
    assert google.requests == []
    assert_no_secret(failure_text(error))


def test_b123_the_owner_refusing_in_the_browser_stops_the_login(google: PlayedGoogle) -> None:
    error = log_in_with(google, PretendBrowser("denied"))

    assert isinstance(error, ToolNotReadyError)
    assert "refused in the browser" in str(error)
    assert "reel connect --youtube" in error.fix_hint
    assert google.requests == []


def test_b123_no_answer_in_time_is_a_clear_temporary_error(google: PlayedGoogle) -> None:
    error = log_in_with(google, PretendBrowser("never"), wait_seconds=0.3)

    assert isinstance(error, TemporaryError)
    assert "no answer" in str(error)


def test_b123_a_browser_that_will_not_open_stops_with_a_message(google: PlayedGoogle) -> None:
    error = log_in_with(google, PretendBrowser(opens=False))

    assert isinstance(error, ToolNotReadyError)
    assert "browser" in str(error)
    assert_no_secret(failure_text(error))
    assert "accounts" not in failure_text(error)
    assert "/auth" not in failure_text(error)


def test_b123_an_answer_without_a_code_is_refused(google: PlayedGoogle) -> None:
    error = log_in_with(google, PretendBrowser("no_code"))

    assert isinstance(error, ToolNotReadyError)
    assert google.requests == []


def test_b123_no_refresh_token_is_a_clear_error(google: PlayedGoogle) -> None:
    google.token_answer = Answer(200, {"access_token": ACCESS_TOKEN})

    error = log_in_with(google, PretendBrowser())

    assert isinstance(error, ToolNotReadyError)
    assert "no refresh token" in str(error)
    assert_no_secret(failure_text(error))


@pytest.mark.parametrize(
    ("granted", "named"),
    [
        (
            GRANTED_SCOPES.replace(" https://www.googleapis.com/auth/yt-analytics.readonly", ""),
            "yt-analytics.readonly",
        ),
        (
            GRANTED_SCOPES.replace("https://www.googleapis.com/auth/youtube.upload ", ""),
            "youtube.upload",
        ),
        (None, "youtube.upload, youtube.readonly, yt-analytics.readonly"),
    ],
)
def test_b133_a_permission_left_unticked_stops_the_login_naming_it(
    google: PlayedGoogle, granted: str | None, named: str
) -> None:
    body: dict[str, object] = {"access_token": ACCESS_TOKEN, "refresh_token": REFRESH_TOKEN}
    if granted is not None:
        body["scope"] = granted
    google.token_answer = Answer(200, body)

    error = log_in_with(google, PretendBrowser())

    assert isinstance(error, ToolNotReadyError)
    assert named in str(error)
    assert "tick" in error.fix_hint
    assert "reel connect --youtube" in error.fix_hint
    assert_no_secret(failure_text(error))
    assert not any(seen.path.startswith("/channels") for seen in google.requests)


def test_b123_a_google_without_a_channel_says_so(google: PlayedGoogle) -> None:
    google.channel_answer = Answer(200, {"items": []})

    error = log_in_with(google, PretendBrowser())

    assert isinstance(error, ToolNotReadyError)
    assert "no YouTube channel" in str(error)


def test_b123_a_google_error_answer_is_shown_by_its_error_and_description(
    google: PlayedGoogle,
) -> None:
    google.token_answer = Answer(
        400, {"error": "invalid_client", "error_description": "The OAuth client was not found."}
    )

    error = log_in_with(google, PretendBrowser())

    assert isinstance(error, ToolNotReadyError)
    assert "invalid_client: The OAuth client was not found." in str(error)
    assert "YOUTUBE_CLIENT_ID" in error.fix_hint
    assert_no_secret(failure_text(error))


def test_b123_a_busy_google_is_a_temporary_error(google: PlayedGoogle) -> None:
    google.token_answer = Answer(503, {"error": "backend_error"})

    assert isinstance(log_in_with(google, PretendBrowser()), TemporaryError)


def test_b125_a_lost_connection_names_no_address(google: PlayedGoogle) -> None:
    addresses = google.addresses
    google.stop()  # nothing listens at the token address now
    browser = PretendBrowser()

    with pytest.raises(TemporaryError) as caught:
        log_in(CLIENT_ID, CLIENT_SECRET, browser, addresses, 5)

    text = failure_text(caught.value)
    assert_no_secret(text)
    assert "127.0.0.1" not in text
    assert "?" not in text


def test_b125_no_secret_is_in_any_failure_text(google: PlayedGoogle) -> None:
    kinds = (
        PretendBrowser("denied"),
        PretendBrowser("wrong_state"),
        PretendBrowser("no_code"),
        PretendBrowser(opens=False),
    )
    for browser in kinds:
        error = log_in_with(google, browser)
        assert error is not None
        text = failure_text(error)
        assert_no_secret(text)
        assert urllib.parse.quote(CLIENT_ID) not in text
