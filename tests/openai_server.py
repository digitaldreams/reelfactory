"""A played OpenAI on this machine: tests talk to it, never to the real API (owner rule).

It answers like OpenAI does by default (a PNG picture for an image request, a model for a
lookup), or with the replies a test queues. It keeps every request it got, with its headers.
"""

import base64
import json
import threading
from collections import deque
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import cast

# A real one-pixel PNG.
PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGP4z8DwHwAFAAH/iZk9HQAAAABJRU5ErkJggg=="
)
KEY = "sk-test-key-that-must-never-show"


@dataclass(frozen=True)
class Request:
    method: str
    path: str
    headers: dict[str, str]
    body: dict[str, object]


@dataclass
class Reply:
    status: int
    body: bytes
    headers: dict[str, str] = field(default_factory=dict[str, str])


def picture_reply(png: bytes = PNG) -> Reply:
    body = {"data": [{"b64_json": base64.b64encode(png).decode("ascii")}]}
    return Reply(200, json.dumps(body).encode())


def error_reply(
    status: int, code: str | None, message: str = "no", kind: str = "invalid_request_error"
) -> Reply:
    body = {"error": {"code": code, "type": kind, "message": message, "param": None}}
    return Reply(status, json.dumps(body).encode())


class PlayedOpenAi(HTTPServer):
    """Answers with the queued replies in order (the last one repeats), else a good default."""

    def __init__(self) -> None:
        super().__init__(("127.0.0.1", 0), _Handler)
        self.url = f"http://127.0.0.1:{self.server_port}"
        self.requests: list[Request] = []
        self._queue: deque[Reply] = deque()
        threading.Thread(
            target=self.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True
        ).start()

    def reply(self, *replies: Reply) -> None:
        """Answer the next requests with these, in order; the last one stays for the rest."""
        self._queue = deque(replies)

    def answer(self, request: Request) -> Reply:
        if len(self._queue) > 1:
            return self._queue.popleft()
        if self._queue:
            return self._queue[0]
        if request.method == "GET":
            return Reply(200, json.dumps({"id": request.path.rsplit("/", 1)[-1]}).encode())
        return picture_reply()

    def stop(self) -> None:
        self.shutdown()
        self.server_close()


class _Handler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:
        server = cast("PlayedOpenAi", self.server)
        length = int(self.headers.get("Content-Length") or 0)
        sent = json.loads(self.rfile.read(length)) if length else {}
        request = Request(
            self.command,
            self.path,
            {name.lower(): value for name, value in self.headers.items()},
            sent,
        )
        server.requests.append(request)
        reply = server.answer(request)
        self.send_response(reply.status)
        for name, value in reply.headers.items():
            self.send_header(name, value)
        self.send_header("Content-Length", str(len(reply.body)))
        self.end_headers()
        self.wfile.write(reply.body)

    def do_GET(self) -> None:
        self.do_POST()

    def log_message(self, format: str, *args: object) -> None:
        """Keep the test output free of the server's log lines."""
