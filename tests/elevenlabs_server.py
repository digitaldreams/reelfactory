"""A played ElevenLabs on this machine: tests talk to it, never to the real API (owner rule).

It answers like ElevenLabs does by default (sound for a speak request, a voice for a lookup),
or with whatever status and body a test tells it. It keeps every request it got, with its
headers, so a test can see what the adapter sent.
"""

import json
import threading
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import cast

SOUND = bytes(range(200)) * 2  # 400 bytes: 200 samples of 16 bit mono sound
KEY = "test-key-that-must-never-show"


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


class PlayedElevenLabs(HTTPServer):
    """Answers every request with the reply a test set, else a good default."""

    def __init__(self) -> None:
        super().__init__(("127.0.0.1", 0), _Handler)
        self.url = f"http://127.0.0.1:{self.server_port}"
        self.requests: list[Request] = []
        self._reply: Reply | None = None
        self._voice_replies: dict[str, Reply] = {}
        threading.Thread(
            target=self.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True
        ).start()

    def reply(self, status: int, body: bytes, headers: dict[str, str] | None = None) -> None:
        """Answer every request with this."""
        self._reply = Reply(status, body, headers or {})

    def reply_to_voice(self, voice: str, status: int, body: bytes = b"{}") -> None:
        """Answer the lookup of one voice with this."""
        self._voice_replies[voice] = Reply(status, body)

    def answer(self, request: Request) -> Reply:
        if self._reply is not None:
            return self._reply
        if request.method == "GET":
            voice = request.path.rsplit("/", 1)[-1]
            return self._voice_replies.get(
                voice, Reply(200, json.dumps({"voice_id": voice}).encode())
            )
        return Reply(200, SOUND)

    def stop(self) -> None:
        self.shutdown()
        self.server_close()


class _Handler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:
        server = cast("PlayedElevenLabs", self.server)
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
