"""The wiring of `reel connect`: reads the client's keys, runs the login, saves it (B123, B124).

Only the wiring reads and writes `.env`. A refusal or a failed login leaves the file as it was.
"""

import getpass
import webbrowser
from collections.abc import Callable, Mapping
from pathlib import Path

from reelfactory.adapters.facebook import GRAPH, FacebookPage, GraphAddresses, find_pages
from reelfactory.adapters.facebook import LOGIN_AGAIN as FACEBOOK_LOGIN_AGAIN
from reelfactory.adapters.youtube import GOOGLE, LOGIN_AGAIN, GoogleAddresses, log_in
from reelfactory.application.outcome import RunOutcome
from reelfactory.domain.errors import ProfileWrongError, ReelfactoryError, ToolNotReadyError
from reelfactory.domain.exit_codes import ExitCode
from reelfactory.wiring.secrets import read_secrets, save_secret

CLIENT_ID = "YOUTUBE_CLIENT_ID"
CLIENT_SECRET = "YOUTUBE_CLIENT_SECRET"
REFRESH_TOKEN = "YOUTUBE_REFRESH_TOKEN"
FACEBOOK_APP_ID = "FACEBOOK_APP_ID"
FACEBOOK_APP_SECRET = "FACEBOOK_APP_SECRET"
FACEBOOK_PAGE_TOKEN = "FACEBOOK_PAGE_TOKEN"


def connect_login(project_folder: Path, youtube: bool, facebook: bool = False) -> RunOutcome:
    """`reel connect`: say where to log in when no place is named, else log in there."""
    if youtube and facebook:
        return RunOutcome(ExitCode.BRIEF_WRONG, "Log in to one place at a time.")
    if youtube:
        return connect_youtube(project_folder)
    if facebook:
        return connect_facebook(project_folder)
    return RunOutcome(ExitCode.BRIEF_WRONG, "Say where to log in: add --youtube or --facebook.")


def connect_youtube(
    project_folder: Path,
    open_browser: Callable[[str], bool] = webbrowser.open,
    addresses: GoogleAddresses = GOOGLE,
    wait_seconds: float = 300,
    environment: Mapping[str, str] | None = None,
) -> RunOutcome:
    """`reel connect --youtube`: log in through the browser and save the refresh token."""
    root = project_folder.resolve()
    try:
        keys = read_secrets(root, [CLIENT_ID, CLIENT_SECRET], environment)
    except ProfileWrongError as error:
        return RunOutcome(ExitCode.BRIEF_WRONG, str(error))
    missing = [name for name in (CLIENT_ID, CLIENT_SECRET) if name not in keys]
    if missing:
        return RunOutcome(
            ExitCode.BRIEF_WRONG,
            f"Cannot log in: {' and '.join(missing)} not set. Put "
            f"{'it' if len(missing) == 1 else 'them'} in the project's .env (see docs/setup.md).",
        )
    try:
        login = log_in(keys[CLIENT_ID], keys[CLIENT_SECRET], open_browser, addresses, wait_seconds)
    except ReelfactoryError as error:
        return RunOutcome(ExitCode.STOPPED_BY_ERROR, _login_failed(error))
    try:
        save_secret(root, REFRESH_TOKEN, login.refresh_token)
    except ProfileWrongError as error:
        return RunOutcome(ExitCode.BRIEF_WRONG, str(error))
    except OSError as error:
        return RunOutcome(
            ExitCode.STOPPED_BY_ERROR,
            f"The login worked, but {root / '.env'} could not be written "
            f"({type(error).__name__}). Fix its rights or the disk, then {LOGIN_AGAIN}.",
        )
    account = login.account
    return RunOutcome(
        ExitCode.BUILT_CLEAN,
        f"Logged in to the YouTube channel '{account.name}' (id {account.id}). "
        f"Paste the id into the page's settings.toml as youtube_channel_id.",
    )


def _login_failed(error: ReelfactoryError) -> str:
    if isinstance(error, ToolNotReadyError):
        return f"The login failed: {error} ({error.fix_hint})"
    return f"The login failed: {error}"


def connect_facebook(
    project_folder: Path,
    ask_token: Callable[[str], str] = getpass.getpass,
    ask: Callable[[str], str] = input,
    addresses: GraphAddresses = GRAPH,
    environment: Mapping[str, str] | None = None,
) -> RunOutcome:
    """`reel connect --facebook`: swap the copied token and save the chosen Page's token (B124)."""
    root = project_folder.resolve()
    names = [FACEBOOK_APP_ID, FACEBOOK_APP_SECRET]
    try:
        keys = read_secrets(root, names, environment)
    except ProfileWrongError as error:
        return RunOutcome(ExitCode.BRIEF_WRONG, str(error))
    missing = [name for name in names if name not in keys]
    if missing:
        return RunOutcome(
            ExitCode.BRIEF_WRONG,
            f"Cannot log in: {' and '.join(missing)} not set. Put "
            f"{'it' if len(missing) == 1 else 'them'} in the project's .env (see docs/setup.md).",
        )
    try:
        copied_token = ask_token(
            "Paste the user token from Graph API Explorer (it is not shown): "
        ).strip()
    except EOFError, KeyboardInterrupt:
        return _stopped_asking()
    if not copied_token:
        return RunOutcome(ExitCode.BRIEF_WRONG, "No token was pasted, so nothing was done.")
    try:
        pages = find_pages(
            keys[FACEBOOK_APP_ID], keys[FACEBOOK_APP_SECRET], copied_token, addresses
        )
    except ReelfactoryError as error:
        return RunOutcome(ExitCode.STOPPED_BY_ERROR, _login_failed(error))
    try:
        page = _chosen_page(pages, ask)
    except EOFError, KeyboardInterrupt:
        return _stopped_asking()
    if page is None:
        return RunOutcome(
            ExitCode.BRIEF_WRONG, "That is not one of the numbers, so nothing was saved."
        )
    try:
        save_secret(root, FACEBOOK_PAGE_TOKEN, page.token)
    except ProfileWrongError as error:
        return RunOutcome(ExitCode.BRIEF_WRONG, str(error))
    except OSError as error:
        return RunOutcome(
            ExitCode.STOPPED_BY_ERROR,
            f"The login worked, but {root / '.env'} could not be written "
            f"({type(error).__name__}). Fix its rights or the disk, then {FACEBOOK_LOGIN_AGAIN}.",
        )
    account = page.account
    return RunOutcome(
        ExitCode.BUILT_CLEAN,
        f"Logged in to the Facebook Page '{account.name}' (id {account.id}). "
        f"Paste the id into the page's settings.toml as facebook_page_id.",
    )


def _stopped_asking() -> RunOutcome:
    """Input closed or Ctrl-C at a prompt: stop cleanly, with nothing saved."""
    return RunOutcome(ExitCode.BRIEF_WRONG, "Stopped at the question. Nothing was saved.")


def _chosen_page(pages: tuple[FacebookPage, ...], ask: Callable[[str], str]) -> FacebookPage | None:
    """The only Page, or the one the owner picks by number; None for any other answer."""
    if len(pages) == 1:
        return pages[0]
    lines = [
        f"  {number}. {page.account.name} (id {page.account.id})"
        for number, page in enumerate(pages, 1)
    ]
    answer = ask(
        "This account manages several Pages:\n" + "\n".join(lines) + "\nNumber of the Page to use: "
    )
    text = answer.strip()
    if text.isdecimal() and 1 <= int(text) <= len(pages):
        return pages[int(text) - 1]
    return None
