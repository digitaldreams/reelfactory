"""A small local server that plays Draw Things, for the painter's tests."""

import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread


class Dropped:
    """A reply that closes the connection without answering."""


Reply = bytes | tuple[int, bytes] | Dropped  # a 200 body, a status with a body, or a dropped call


class PlayedDrawThings:
    """A local server that answers each call from a list of replies, and notes the calls."""

    def __init__(self) -> None:
        self.replies: list[Reply] = []
        self.requests: list[dict[str, object]] = []
        self.paths: list[str] = []  # the address of each request, in the same order
        # The handler class below has its own `self`, so it reaches this server through `owner`.
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                self._answer(200, b"{}")

            def do_POST(self) -> None:
                size = int(self.headers["Content-Length"])
                owner.paths.append(self.path)
                owner.requests.append(json.loads(self.rfile.read(size)))
                reply = owner.replies.pop(0)
                if isinstance(reply, Dropped):
                    self.close_connection = True
                elif isinstance(reply, tuple):
                    self._answer(*reply)
                else:
                    self._answer(200, reply)

            def _answer(self, status: int, body: bytes) -> None:
                self.send_response(status)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, format: str, *args: object) -> None:
                return

        self._server = HTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self._server.server_port}"
        Thread(
            target=self._server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True
        ).start()

    def stop(self) -> None:
        self._server.shutdown()
        self._server.server_close()


EMPTY_REPLY = json.dumps({"images": []}).encode()
