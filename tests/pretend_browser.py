"""A pretend browser: given the authorization address, it answers the way Google's page would.

It reads `redirect_uri` and `state` from the address, then in a thread calls the answer server
with a code, a wrong state, a refusal, or never. It keeps the address it was given.
"""

import contextlib
import threading
import urllib.error
import urllib.parse
import urllib.request

from google_server import CODE


class PretendBrowser:
    def __init__(self, how: str = "good", opens: bool = True) -> None:
        self.how = how
        self.opens = opens
        self.address = ""
        self.answered = threading.Event()

    def __call__(self, address: str) -> bool:
        self.address = address
        if self.opens and self.how != "never":
            threading.Thread(target=self._answer, daemon=True).start()
        return self.opens

    def query(self) -> dict[str, str]:
        return dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(self.address).query))

    def _answer(self) -> None:
        asked = self.query()
        base = asked["redirect_uri"]
        self._get(f"{base}/favicon.ico")  # a browser asks for this too: it must be ignored
        if self.how == "denied":
            query = {"error": "access_denied", "state": asked["state"]}
        elif self.how == "wrong_state":
            query = {"code": CODE, "state": "not-the-state"}
        elif self.how == "no_code":
            query = {"state": asked["state"]}
        else:
            query = {"code": CODE, "state": asked["state"]}
        self._get(f"{base}/?{urllib.parse.urlencode(query)}")
        self.answered.set()

    @staticmethod
    def _get(address: str) -> None:
        with contextlib.suppress(urllib.error.URLError):
            urllib.request.urlopen(address, timeout=5).close()
