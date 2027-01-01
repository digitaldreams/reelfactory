"""A played Google on this machine: the token and channel addresses, never the real ones.

It keeps every request (path, headers, form values) and answers with the replies a test sets.
"""

import json
import threading
import urllib.parse
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import cast

from reelfactory.adapters.youtube import GoogleAddresses

CLIENT_ID = "client-id-made-up-123.apps.example"
CLIENT_SECRET = "client-secret-made-up-456"
CODE = "auth-code-made-up-789"
ACCESS_TOKEN = "access-token-made-up-abc"
REFRESH_TOKEN = "refresh-token-made-up-def"


@dataclass(frozen=True)
class Seen:
    method: str
    path: str
    headers: dict[str, str]
    form: dict[str, str]


@dataclass
class Answer:
    status: int
    body: dict[str, object]


GRANTED_SCOPES = (
    "https://www.googleapis.com/auth/youtube.upload "
    "https://www.googleapis.com/auth/youtube.readonly "
    "https://www.googleapis.com/auth/yt-analytics.readonly"
)
GOOD_TOKENS = Answer(
    200,
    {"access_token": ACCESS_TOKEN, "refresh_token": REFRESH_TOKEN, "scope": GRANTED_SCOPES},
)
GOOD_CHANNEL = Answer(200, {"items": [{"id": "UC-made-up", "snippet": {"title": "Café Kolkata"}}]})


class PlayedGoogle(HTTPServer):
    def __init__(self) -> None:
        super().__init__(("127.0.0.1", 0), _Handler)
        self.requests: list[Seen] = []
        self.token_answer = GOOD_TOKENS
        self.channel_answer = GOOD_CHANNEL
        threading.Thread(
            target=self.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True
        ).start()

    @property
    def addresses(self) -> GoogleAddresses:
        base = f"http://127.0.0.1:{self.server_port}"
        return GoogleAddresses(
            authorization=f"{base}/auth",
            token=f"{base}/token",
            channel=f"{base}/channels?part=snippet&mine=true",
        )

    def stop(self) -> None:
        self.shutdown()
        self.server_close()


class _Handler(BaseHTTPRequestHandler):
    def _answer(self) -> None:
        server = cast("PlayedGoogle", self.server)
        length = int(self.headers.get("Content-Length") or 0)
        form = dict(urllib.parse.parse_qsl(self.rfile.read(length).decode())) if length else {}
        headers = {name.lower(): value for name, value in self.headers.items()}
        server.requests.append(Seen(self.command, self.path, headers, form))
        answer = server.token_answer if self.path.startswith("/token") else server.channel_answer
        body = json.dumps(answer.body).encode()
        self.send_response(answer.status)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self) -> None:
        self._answer()

    def do_GET(self) -> None:
        self._answer()

    def log_message(self, format: str, *args: object) -> None:
        """Keep the test output free of the server's log lines."""
