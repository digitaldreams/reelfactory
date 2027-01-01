"""The Facebook login: a copied user token becomes a long one, then a Page token (B124, B125).

The owner copies a short user token from Meta's Graph API Explorer. It is swapped for a long
one, the permissions are checked, and the Pages it manages are listed with their tokens (a Page
token made from a long user token has no expiry date). Nothing here reads files or asks the owner.
"""

from dataclasses import dataclass, field
from typing import cast

from reelfactory.adapters.facebook.graph import (
    GRAPH,
    LOGIN_AGAIN,
    GraphAddresses,
    get,
)
from reelfactory.domain.errors import ToolNotReadyError
from reelfactory.domain.export import Account

PERMISSIONS = (
    "pages_show_list",
    "pages_read_engagement",
    "pages_manage_posts",
    "read_insights",
    "pages_manage_engagement",
)
CHECK_APP = "check FACEBOOK_APP_ID and FACEBOOK_APP_SECRET in the project's .env"


@dataclass(frozen=True)
class FacebookPage:
    """A Page the login manages, with the token to save; the token stays out of `repr`."""

    account: Account
    token: str = field(repr=False)


def find_pages(
    app_id: str,
    app_secret: str,
    copied_token: str,
    addresses: GraphAddresses = GRAPH,
    timeout_seconds: float = 30,
) -> tuple[FacebookPage, ...]:
    """Swap the copied token, check the permissions and return the Pages (at least one)."""
    known = [app_id, app_secret, copied_token]
    long_token = _swap(addresses, app_id, app_secret, copied_token, timeout_seconds)
    known.append(long_token)
    _check_permissions(addresses, long_token, known, timeout_seconds)
    return _pages(addresses, long_token, known, timeout_seconds)


def _swap(
    addresses: GraphAddresses, app_id: str, app_secret: str, copied_token: str, timeout: float
) -> str:
    reply = get(
        f"{addresses.base}/oauth/access_token",
        {
            "grant_type": "fb_exchange_token",
            "client_id": app_id,
            "client_secret": app_secret,
            "fb_exchange_token": copied_token,
        },
        None,
        [app_id, app_secret, copied_token],
        timeout,
        "the login",
        f"{CHECK_APP}, then {LOGIN_AGAIN}",
    )
    long_token = reply.get("access_token")
    if not isinstance(long_token, str) or not long_token:
        raise ToolNotReadyError("Facebook gave no long token", f"{CHECK_APP}, then {LOGIN_AGAIN}")
    return long_token


def _check_permissions(
    addresses: GraphAddresses, long_token: str, known: list[str], timeout: float
) -> None:
    reply = get(f"{addresses.base}/me/permissions", {}, long_token, known, timeout, "the login")
    rows = reply.get("data")
    granted: set[str] = set()
    if isinstance(rows, list):
        for row in cast("list[object]", rows):
            if isinstance(row, dict):
                fields = cast("dict[str, object]", row)
                if fields.get("status") == "granted" and isinstance(fields.get("permission"), str):
                    granted.add(cast("str", fields["permission"]))
    missing = [name for name in PERMISSIONS if name not in granted]
    if missing:
        raise ToolNotReadyError(
            f"the token lacks the permission {' and '.join(missing)}",
            f"tick it in Graph API Explorer, copy a new token, then {LOGIN_AGAIN}",
        )


def _pages(
    addresses: GraphAddresses, long_token: str, known: list[str], timeout: float
) -> tuple[FacebookPage, ...]:
    reply = get(
        f"{addresses.base}/me/accounts",
        {"fields": "id,name,access_token", "limit": "100"},
        long_token,
        known,
        timeout,
        "the Page list",
    )
    rows = reply.get("data")
    found = [_page_of(row) for row in cast("list[object]", rows)] if isinstance(rows, list) else []
    if not found:
        raise ToolNotReadyError(
            "this Facebook account manages no Page",
            f"make a Page or get access to one, then {LOGIN_AGAIN}",
        )
    return tuple(found)


def _page_of(row: object) -> FacebookPage:
    if isinstance(row, dict):
        fields = cast("dict[str, object]", row)
        identifier = fields.get("id")
        name = fields.get("name")
        token = fields.get("access_token")
        if (
            isinstance(identifier, str)
            and identifier
            and isinstance(name, str)
            and name
            and isinstance(token, str)
            and token
        ):
            return FacebookPage(Account(id=identifier, name=name), token)
    raise ToolNotReadyError("Facebook's Page list was not understood", LOGIN_AGAIN)
