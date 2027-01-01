"""`reel connect --facebook` through the wiring: a played Facebook (B124, B125)."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from facebook_server import (
    ALL_SECRETS,
    APP_ID,
    APP_SECRET,
    COPIED_TOKEN,
    OTHER_PAGE_TOKEN,
    PAGE_TOKEN,
    PERMISSIONS,
    TWO_PAGES,
    PlayedFacebook,
    facebook_error,
    granted,
    pages,
)

from reelfactory.application.outcome import RunOutcome
from reelfactory.domain.exit_codes import ExitCode
from reelfactory.wiring import connect_login
from reelfactory.wiring.connecting import connect_facebook
from reelfactory.wiring.secrets import read_secrets

ENV = f"# mine\nFACEBOOK_APP_ID={APP_ID}\nFACEBOOK_APP_SECRET={APP_SECRET}\nOTHER=keep\n"


@pytest.fixture
def facebook() -> Iterator[PlayedFacebook]:
    server = PlayedFacebook()
    yield server
    server.stop()


class Asked:
    """Plays the owner: answers the token and the number, and remembers every prompt."""

    def __init__(self, token: str = COPIED_TOKEN, number: str = "1") -> None:
        self.token = token
        self.number = number
        self.token_prompts: list[str] = []
        self.number_prompts: list[str] = []

    def ask_token(self, prompt: str) -> str:
        self.token_prompts.append(prompt)
        return self.token

    def ask(self, prompt: str) -> str:
        self.number_prompts.append(prompt)
        return self.number


def connect(project: Path, facebook: PlayedFacebook, asked: Asked) -> RunOutcome:
    return connect_facebook(project, asked.ask_token, asked.ask, facebook.addresses, {})


def assert_no_secret(text: str) -> None:
    for secret in ALL_SECRETS:
        assert secret not in text


def write_env(project: Path, text: str = ENV) -> Path:
    env = project / ".env"
    env.write_text(text, encoding="utf-8")
    return env


def test_b124_a_whole_login_with_one_page_saves_its_token_and_prints_name_and_id(
    tmp_path: Path, facebook: PlayedFacebook
) -> None:
    env = write_env(tmp_path)
    env.chmod(0o644)
    asked = Asked()

    outcome = connect(tmp_path, facebook, asked)

    assert outcome.exit_code is ExitCode.BUILT_CLEAN
    assert "কফি পেজ" in outcome.message
    assert "1122" in outcome.message
    assert "facebook_page_id" in outcome.message
    assert_no_secret(outcome.message)
    assert env.read_text(encoding="utf-8") == ENV + f"FACEBOOK_PAGE_TOKEN={PAGE_TOKEN}\n"
    assert env.stat().st_mode & 0o777 == 0o600
    assert "not shown" in asked.token_prompts[0]
    assert asked.number_prompts == []


def test_b124_a_bangla_digit_picks_a_page(tmp_path: Path, facebook: PlayedFacebook) -> None:
    write_env(tmp_path)
    facebook.accounts_answer = TWO_PAGES

    outcome = connect(tmp_path, facebook, Asked(number="২"))

    assert outcome.exit_code is ExitCode.BUILT_CLEAN
    assert "Second Page" in outcome.message
    saved = read_secrets(tmp_path, ["FACEBOOK_PAGE_TOKEN"], {})
    assert saved == {"FACEBOOK_PAGE_TOKEN": OTHER_PAGE_TOKEN}


@pytest.mark.parametrize("stop", [EOFError, KeyboardInterrupt])
@pytest.mark.parametrize("at", ["token", "number"])
def test_b124_input_that_closes_or_ctrl_c_at_a_prompt_stops_with_exit_2_and_saves_nothing(
    tmp_path: Path, facebook: PlayedFacebook, stop: type[BaseException], at: str
) -> None:
    write_env(tmp_path)
    facebook.accounts_answer = TWO_PAGES

    def give_up(_prompt: str) -> str:
        raise stop

    def token(prompt: str) -> str:
        return give_up(prompt) if at == "token" else COPIED_TOKEN

    def number(prompt: str) -> str:
        return give_up(prompt)

    outcome = connect_facebook(tmp_path, token, number, facebook.addresses, {})

    assert outcome.exit_code is ExitCode.BRIEF_WRONG
    assert "Nothing was saved" in outcome.message
    assert (tmp_path / ".env").read_text(encoding="utf-8") == ENV


def test_b124_with_several_pages_the_chosen_ones_token_is_saved(
    tmp_path: Path, facebook: PlayedFacebook
) -> None:
    write_env(tmp_path)
    facebook.accounts_answer = TWO_PAGES
    asked = Asked(number="2")

    outcome = connect(tmp_path, facebook, asked)

    assert outcome.exit_code is ExitCode.BUILT_CLEAN
    assert "Second Page" in outcome.message
    assert "3344" in outcome.message
    saved = read_secrets(tmp_path, ["FACEBOOK_PAGE_TOKEN", "OTHER"], {})
    assert saved == {"FACEBOOK_PAGE_TOKEN": OTHER_PAGE_TOKEN, "OTHER": "keep"}
    listing = asked.number_prompts[0]
    assert "1. কফি পেজ (id 1122)" in listing
    assert "2. Second Page (id 3344)" in listing
    assert_no_secret(listing)


def test_b124_a_new_login_replaces_the_old_page_token(
    tmp_path: Path, facebook: PlayedFacebook
) -> None:
    write_env(tmp_path, ENV + "FACEBOOK_PAGE_TOKEN=old\nLAST=1\n")

    connect(tmp_path, facebook, Asked())

    saved = read_secrets(tmp_path, ["FACEBOOK_PAGE_TOKEN", "LAST"], {})
    assert saved == {"FACEBOOK_PAGE_TOKEN": PAGE_TOKEN, "LAST": "1"}


@pytest.mark.parametrize("answer", ["", "0", "3", "x", "-1", "1.0", "²"])
def test_b124_a_wrong_choice_stops_with_exit_2_and_saves_nothing(
    tmp_path: Path, facebook: PlayedFacebook, answer: str
) -> None:
    write_env(tmp_path)
    facebook.accounts_answer = TWO_PAGES

    outcome = connect(tmp_path, facebook, Asked(number=answer))

    assert outcome.exit_code is ExitCode.BRIEF_WRONG
    assert "FACEBOOK_PAGE_TOKEN" not in (tmp_path / ".env").read_text(encoding="utf-8")
    assert_no_secret(outcome.message)


@pytest.mark.parametrize(
    ("env", "named"),
    [
        (f"FACEBOOK_APP_SECRET={APP_SECRET}\n", ["FACEBOOK_APP_ID"]),
        (f"FACEBOOK_APP_ID={APP_ID}\n", ["FACEBOOK_APP_SECRET"]),
        ("", ["FACEBOOK_APP_ID", "FACEBOOK_APP_SECRET"]),
    ],
)
def test_b124_a_missing_app_id_or_secret_stops_at_once_naming_only_the_names(
    tmp_path: Path, facebook: PlayedFacebook, env: str, named: list[str]
) -> None:
    write_env(tmp_path, env)
    asked = Asked()

    outcome = connect(tmp_path, facebook, asked)

    assert outcome.exit_code is ExitCode.BRIEF_WRONG
    for name in named:
        assert name in outcome.message
    assert_no_secret(outcome.message)
    assert asked.token_prompts == []
    assert facebook.requests == []


def test_b124_an_empty_pasted_token_stops_with_exit_2_and_calls_nothing(
    tmp_path: Path, facebook: PlayedFacebook
) -> None:
    write_env(tmp_path)

    outcome = connect(tmp_path, facebook, Asked(token="  "))

    assert outcome.exit_code is ExitCode.BRIEF_WRONG
    assert facebook.requests == []
    assert "FACEBOOK_PAGE_TOKEN" not in (tmp_path / ".env").read_text(encoding="utf-8")


def test_b124_a_pasted_token_with_spaces_around_it_is_trimmed(
    tmp_path: Path, facebook: PlayedFacebook
) -> None:
    write_env(tmp_path)

    connect(tmp_path, facebook, Asked(token=f"  {COPIED_TOKEN}\n"))

    assert facebook.requests[0].query["fb_exchange_token"] == COPIED_TOKEN


def test_b124_a_refused_copied_token_stops_with_exit_3_and_says_to_connect_again(
    tmp_path: Path, facebook: PlayedFacebook
) -> None:
    write_env(tmp_path)
    facebook.swap_answer = facebook_error(190, f"token {COPIED_TOKEN} has expired")

    outcome = connect(tmp_path, facebook, Asked())

    assert outcome.exit_code is ExitCode.STOPPED_BY_ERROR
    assert "reel connect --facebook" in outcome.message
    assert_no_secret(outcome.message)
    assert (tmp_path / ".env").read_text(encoding="utf-8") == ENV


def test_b124_a_missing_permission_stops_with_exit_3_and_the_env_is_kept(
    tmp_path: Path, facebook: PlayedFacebook
) -> None:
    write_env(tmp_path)
    facebook.permissions_answer = granted("pages_show_list")

    outcome = connect(tmp_path, facebook, Asked())

    assert outcome.exit_code is ExitCode.STOPPED_BY_ERROR
    assert "pages_manage_posts" in outcome.message
    assert (tmp_path / ".env").read_text(encoding="utf-8") == ENV


@pytest.mark.parametrize("missing", ["read_insights", "pages_manage_engagement"])
def test_b134_a_missing_new_permission_stops_with_exit_3_and_nothing_is_saved(
    tmp_path: Path, facebook: PlayedFacebook, missing: str
) -> None:
    write_env(tmp_path)
    facebook.permissions_answer = granted(*[name for name in PERMISSIONS if name != missing])

    outcome = connect(tmp_path, facebook, Asked())

    assert outcome.exit_code is ExitCode.STOPPED_BY_ERROR
    assert missing in outcome.message
    assert "reel connect --facebook" in outcome.message
    assert (tmp_path / ".env").read_text(encoding="utf-8") == ENV


def test_b124_no_page_stops_with_exit_3_and_the_env_is_kept(
    tmp_path: Path, facebook: PlayedFacebook
) -> None:
    write_env(tmp_path)
    facebook.accounts_answer = pages()

    outcome = connect(tmp_path, facebook, Asked())

    assert outcome.exit_code is ExitCode.STOPPED_BY_ERROR
    assert "no Page" in outcome.message
    assert (tmp_path / ".env").read_text(encoding="utf-8") == ENV


def test_b124_a_busy_facebook_stops_with_exit_3(tmp_path: Path, facebook: PlayedFacebook) -> None:
    write_env(tmp_path)
    facebook.swap_answer = facebook_error(2, "busy", 503)

    outcome = connect(tmp_path, facebook, Asked())

    assert outcome.exit_code is ExitCode.STOPPED_BY_ERROR
    assert "busy" in outcome.message
    assert (tmp_path / ".env").read_text(encoding="utf-8") == ENV


def test_b125_an_error_that_echoes_every_secret_shows_none(
    tmp_path: Path, facebook: PlayedFacebook
) -> None:
    write_env(tmp_path)
    facebook.accounts_answer = facebook_error(1, "oops " + " ".join(ALL_SECRETS[:4]))

    outcome = connect(tmp_path, facebook, Asked())

    assert outcome.exit_code is ExitCode.STOPPED_BY_ERROR
    assert "oops" in outcome.message
    assert_no_secret(outcome.message)


def test_b125_a_broken_env_file_stops_without_showing_values(
    tmp_path: Path, facebook: PlayedFacebook
) -> None:
    (tmp_path / ".env").write_bytes(b"\xff\xfe\x00bad")

    outcome = connect(tmp_path, facebook, Asked())

    assert outcome.exit_code is ExitCode.BRIEF_WRONG
    assert ".env" in outcome.message


def test_b124_a_write_error_after_a_good_login_is_told_without_a_secret(
    tmp_path: Path, facebook: PlayedFacebook
) -> None:
    write_env(tmp_path)
    tmp_path.chmod(0o500)  # the folder cannot take the new file
    try:
        outcome = connect(tmp_path, facebook, Asked())
    finally:
        tmp_path.chmod(0o700)

    assert outcome.exit_code is ExitCode.STOPPED_BY_ERROR
    assert "could not be written" in outcome.message
    assert_no_secret(outcome.message)


def test_b124_connect_login_wants_exactly_one_place(tmp_path: Path) -> None:
    none = connect_login(tmp_path, youtube=False, facebook=False)
    both = connect_login(tmp_path, youtube=True, facebook=True)

    assert none.exit_code is ExitCode.BRIEF_WRONG
    assert "--youtube or --facebook" in none.message
    assert both.exit_code is ExitCode.BRIEF_WRONG
    assert "one place at a time" in both.message
