"""The Facebook login against a played Facebook (B124, B125). No real network."""

from collections.abc import Iterator

import pytest
from facebook_server import (
    ALL_SECRETS,
    APP_ID,
    APP_SECRET,
    COPIED_TOKEN,
    LONG_TOKEN,
    OTHER_PAGE_TOKEN,
    PAGE_TOKEN,
    TWO_PAGES,
    Answer,
    PlayedFacebook,
    facebook_error,
    granted,
    pages,
)

from reelfactory.adapters.facebook import FacebookPage, find_pages
from reelfactory.adapters.facebook.login import PERMISSIONS
from reelfactory.domain.errors import ReelfactoryError, TemporaryError, ToolNotReadyError
from reelfactory.domain.export import Account


@pytest.fixture
def facebook() -> Iterator[PlayedFacebook]:
    server = PlayedFacebook()
    yield server
    server.stop()


def failure_of(facebook: PlayedFacebook) -> ReelfactoryError:
    with pytest.raises(ReelfactoryError) as caught:
        find_pages(APP_ID, APP_SECRET, COPIED_TOKEN, facebook.addresses)
    return caught.value


def assert_no_secret(text: str) -> None:
    for secret in ALL_SECRETS:
        assert secret not in text


def test_b124_one_page_comes_back_with_its_name_id_and_token(facebook: PlayedFacebook) -> None:
    found = find_pages(APP_ID, APP_SECRET, COPIED_TOKEN, facebook.addresses)

    assert found == (FacebookPage(Account(id="1122", name="কফি পেজ"), PAGE_TOKEN),)


def test_b124_several_pages_all_come_back(facebook: PlayedFacebook) -> None:
    facebook.accounts_answer = TWO_PAGES

    found = find_pages(APP_ID, APP_SECRET, COPIED_TOKEN, facebook.addresses)

    assert [page.account.id for page in found] == ["1122", "3344"]
    assert found[1].token == OTHER_PAGE_TOKEN


def test_b124_the_swap_sends_the_app_and_the_copied_token_and_later_calls_the_long_one(
    facebook: PlayedFacebook,
) -> None:
    find_pages(APP_ID, APP_SECRET, COPIED_TOKEN, facebook.addresses)

    swap, permissions, accounts = facebook.requests
    assert swap.path.endswith("/v27.0/oauth/access_token")
    assert swap.query == {
        "grant_type": "fb_exchange_token",
        "client_id": APP_ID,
        "client_secret": APP_SECRET,
        "fb_exchange_token": COPIED_TOKEN,
    }
    assert permissions.headers["authorization"] == f"OAuth {LONG_TOKEN}"
    assert accounts.headers["authorization"] == f"OAuth {LONG_TOKEN}"
    assert accounts.query["fields"] == "id,name,access_token"
    assert LONG_TOKEN not in permissions.query.values()


def test_b124_a_missing_permission_is_named_and_the_pages_are_not_asked(
    facebook: PlayedFacebook,
) -> None:
    facebook.permissions_answer = granted("pages_show_list")

    error = failure_of(facebook)

    assert isinstance(error, ToolNotReadyError)
    assert "pages_read_engagement" in str(error)
    assert "pages_manage_posts" in str(error)
    assert "pages_show_list" not in str(error)
    assert "reel connect --facebook" in error.fix_hint
    assert len(facebook.requests) == 2


def test_b134_the_five_permissions_are_checked_and_a_login_with_all_five_passes(
    facebook: PlayedFacebook,
) -> None:
    pages_found = find_pages(APP_ID, APP_SECRET, COPIED_TOKEN, facebook.addresses)

    assert len(pages_found) == 1
    assert PERMISSIONS == (
        "pages_show_list",
        "pages_read_engagement",
        "pages_manage_posts",
        "read_insights",
        "pages_manage_engagement",
    )


@pytest.mark.parametrize("missing", ["read_insights", "pages_manage_engagement"])
def test_b134_a_missing_new_permission_is_named_and_the_pages_are_not_asked(
    facebook: PlayedFacebook, missing: str
) -> None:
    facebook.permissions_answer = granted(*[name for name in PERMISSIONS if name != missing])

    error = failure_of(facebook)

    assert isinstance(error, ToolNotReadyError)
    assert missing in str(error)
    assert "reel connect --facebook" in error.fix_hint
    assert len(facebook.requests) == 2


def test_b124_a_declined_permission_counts_as_missing(facebook: PlayedFacebook) -> None:
    facebook.permissions_answer = Answer(
        200,
        {
            "data": [
                {"permission": "pages_show_list", "status": "granted"},
                {"permission": "pages_read_engagement", "status": "declined"},
                {"permission": "pages_manage_posts", "status": "granted"},
            ]
        },
    )

    error = failure_of(facebook)

    assert "pages_read_engagement" in str(error)


def test_b124_no_page_says_the_account_manages_none(facebook: PlayedFacebook) -> None:
    facebook.accounts_answer = pages()

    error = failure_of(facebook)

    assert isinstance(error, ToolNotReadyError)
    assert "no Page" in str(error)


def test_b124_a_refused_or_expired_copied_token_says_to_connect_again(
    facebook: PlayedFacebook,
) -> None:
    facebook.swap_answer = facebook_error(190, "Error validating access token: Session has expired")

    error = failure_of(facebook)

    assert isinstance(error, ToolNotReadyError)
    assert "refused or has expired" in str(error)
    assert error.fix_hint == (
        "copy a new token in Graph API Explorer and run `reel connect --facebook` again"
    )


@pytest.mark.parametrize("code", [10, 200, 299])
def test_b124_a_permission_error_from_facebook_says_a_permission_is_missing(
    facebook: PlayedFacebook, code: int
) -> None:
    facebook.accounts_answer = facebook_error(code, "needs pages_show_list", 403)

    error = failure_of(facebook)

    assert isinstance(error, ToolNotReadyError)
    assert "permission is missing" in str(error)


def test_b124_another_refusal_carries_facebooks_own_words(facebook: PlayedFacebook) -> None:
    facebook.swap_answer = facebook_error(1, "Invalid app, check it")

    error = failure_of(facebook)

    assert isinstance(error, ToolNotReadyError)
    assert "Invalid app, check it" in str(error)
    assert error.fix_hint == (
        "check FACEBOOK_APP_ID and FACEBOOK_APP_SECRET in the project's .env, "
        "then run `reel connect --facebook` again"
    )


@pytest.mark.parametrize("status", [500, 503, 429])
def test_b124_a_busy_facebook_is_a_temporary_error(facebook: PlayedFacebook, status: int) -> None:
    facebook.swap_answer = Answer(status, {})

    assert isinstance(failure_of(facebook), TemporaryError)


def test_b124_an_unreachable_facebook_is_temporary_and_shows_no_address(
    facebook: PlayedFacebook,
) -> None:
    addresses = facebook.addresses
    facebook.stop()

    with pytest.raises(TemporaryError) as caught:
        find_pages(APP_ID, APP_SECRET, COPIED_TOKEN, addresses)

    assert "127.0.0.1" not in str(caught.value)
    assert_no_secret(str(caught.value))


@pytest.mark.parametrize("step", ["swap", "permissions", "accounts"])
def test_b125_a_message_that_echoes_the_secrets_known_so_far_shows_none(
    facebook: PlayedFacebook, step: str
) -> None:
    known = (APP_ID, APP_SECRET, COPIED_TOKEN) + ((LONG_TOKEN,) if step != "swap" else ())
    echo = facebook_error(1, "bad " + " ".join(known) + " end")
    if step == "swap":
        facebook.swap_answer = echo
    elif step == "permissions":
        facebook.permissions_answer = echo
    else:
        facebook.accounts_answer = echo

    error = failure_of(facebook)

    assert isinstance(error, ToolNotReadyError)
    for text in (str(error), repr(error), error.fix_hint):
        assert_no_secret(text)
    assert "bad" in str(error)


def test_b125_a_page_does_not_show_its_token_in_repr(facebook: PlayedFacebook) -> None:
    found = find_pages(APP_ID, APP_SECRET, COPIED_TOKEN, facebook.addresses)

    assert PAGE_TOKEN not in repr(found)
