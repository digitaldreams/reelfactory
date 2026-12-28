"""A played YouTube and Google on this machine: token, channel and the resumable upload.

Nothing real is called. The upload keeps what arrived per session, counts every body byte it
read (so a test can see bytes sent twice), and has switches to play a drop halfway through a
piece, a drop after the last byte with no answer, a busy answer, an expired session and more.
"""

import json
import re
import threading
import urllib.parse
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import cast

from google_server import GOOD_CHANNEL, GOOD_TOKENS, Answer, Seen

from reelfactory.adapters.youtube import GoogleAddresses

VIDEO_ID = "vid-made-up-1"
RANGE = re.compile(r"bytes (\d+)-(\d+)/(\d+)")


def processing(status: str) -> Answer:
    """YouTube's answer about how far it is with the video."""
    return Answer(200, {"items": [{"processingDetails": {"processingStatus": status}}]})


@dataclass
class Session:
    """One upload session: the fields sent at the start and the bytes that arrived."""

    fields: dict[str, object]
    headers: dict[str, str]
    data: bytearray = field(default_factory=bytearray)
    size: int = 0


class PlayedYoutube(HTTPServer):
    def __init__(self) -> None:
        super().__init__(("127.0.0.1", 0), _Handler)
        self.requests: list[Seen] = []
        self.sessions: list[Session] = []
        self.piece_bytes_read = 0  # every byte of every piece read, so a repeat shows
        self.token_answer = GOOD_TOKENS
        self.channel_answer = GOOD_CHANNEL
        self.start_answer: Answer | None = None  # an error to give instead of a session
        self.no_location = False
        self.drop_the_start = False  # close the connection on the start, with no answer
        self.forgetful_pieces = 0  # answer 308 to this many pieces, keeping none of them
        self.piece_answer: Answer | None = None  # an error for every piece
        self.drop_after_bytes: int | None = None  # read this many of the next piece, then drop
        self.drop_after_last_byte = False  # take the whole piece, then drop with no answer once
        self.busy_pieces = 0  # answer 503 to this many pieces, taking none of them
        self.ask_answer: Answer | None = None  # replaces every answer to "how much arrived"
        self.ask_headers: dict[str, str] = {}  # headers added to ask_answer
        self.piece_log: list[tuple[str, int]] = []
        self.processing_answers: list[Answer] = []  # given first, one each; then "succeeded"
        self.thumbnail_answer = Answer(200, {"kind": "youtube#thumbnailSetResponse"})
        self.drop_the_thumbnail = False  # close the connection on the picture, with no answer
        self.thumbnails: list[tuple[str, str, bytes]] = []  # path, content type, bytes
        threading.Thread(
            target=self.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True
        ).start()

    @property
    def base(self) -> str:
        return f"http://127.0.0.1:{self.server_port}"

    @property
    def addresses(self) -> GoogleAddresses:
        return GoogleAddresses(
            authorization=f"{self.base}/auth",
            token=f"{self.base}/token",
            channel=f"{self.base}/channels?part=snippet&mine=true",
            processing=f"{self.base}/videos?part=processingDetails",
            thumbnail=f"{self.base}/thumbnails/set?uploadType=media",
        )

    @property
    def upload_address(self) -> str:
        return f"{self.base}/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status"

    def stop(self) -> None:
        self.shutdown()
        self.server_close()


class _Handler(BaseHTTPRequestHandler):
    def _reply(self, status: int, body: bytes = b"", headers: dict[str, str] | None = None) -> None:
        self.send_response(status)
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json(self, answer: Answer, headers: dict[str, str] | None = None) -> None:
        self._reply(answer.status, json.dumps(answer.body).encode(), headers)

    def _read(self, count: int) -> bytes:
        return self.rfile.read(count)

    def _read_piece(self, count: int) -> bytes:
        data = self.rfile.read(count)
        cast("PlayedYoutube", self.server).piece_bytes_read += len(data)
        return data

    def _seen(self) -> tuple[PlayedYoutube, dict[str, str], int]:
        server = cast("PlayedYoutube", self.server)
        headers = {name.lower(): value for name, value in self.headers.items()}
        return server, headers, int(headers.get("content-length") or 0)

    def do_GET(self) -> None:
        server, headers, _ = self._seen()
        server.requests.append(Seen("GET", self.path, headers, {}))
        if self.path.startswith("/videos"):
            waiting = server.processing_answers
            self._json(waiting.pop(0) if waiting else processing("succeeded"))
            return
        self._json(server.channel_answer)

    def do_POST(self) -> None:
        server, headers, length = self._seen()
        raw = self._read(length)
        if self.path.startswith("/token"):
            form = dict(urllib.parse.parse_qsl(raw.decode()))
            server.requests.append(Seen("POST", self.path, headers, form))
            self._json(server.token_answer)
            return
        server.requests.append(Seen("POST", self.path, headers, {}))
        if self.path.startswith("/thumbnails"):
            if server.drop_the_thumbnail:
                self.close_connection = True
                return
            server.thumbnails.append((self.path, headers["content-type"], raw))
            self._json(server.thumbnail_answer)
            return
        if server.drop_the_start:
            self.close_connection = True
            return
        if server.start_answer is not None:
            self._json(server.start_answer)
            return
        fields = cast("dict[str, object]", json.loads(raw))
        server.sessions.append(
            Session(fields, headers, size=int(headers["x-upload-content-length"]))
        )
        where = (
            {}
            if server.no_location
            else {"Location": f"{server.base}/session/{len(server.sessions)}"}
        )
        self._reply(200, b"", where)

    def do_PUT(self) -> None:
        server, headers, length = self._seen()
        server.requests.append(Seen("PUT", self.path, headers, {}))
        session = server.sessions[int(self.path.rsplit("/", 1)[1]) - 1]
        content_range = headers.get("content-range", "")
        server.piece_log.append((content_range, length))
        if content_range.startswith("bytes */"):
            self._answer_ask(server, session)
            return
        if server.piece_answer is not None:
            self._read_piece(length)
            self._json(server.piece_answer)
            return
        if server.busy_pieces > 0:
            server.busy_pieces -= 1
            self._read_piece(length)
            self._reply(503)
            return
        if server.forgetful_pieces > 0:
            server.forgetful_pieces -= 1
            self._read_piece(length)
            self._progress(session)
            return
        self._take_piece(server, session, content_range, length)

    def _take_piece(
        self, server: PlayedYoutube, session: Session, content_range: str, length: int
    ) -> None:
        matched = RANGE.fullmatch(content_range)
        assert matched is not None
        if int(matched.group(1)) != len(session.data):
            self._read_piece(length)
            self._progress(session)
            return
        if server.drop_after_bytes is not None:
            session.data += self._read_piece(server.drop_after_bytes)
            server.drop_after_bytes = None
            self.close_connection = True
            return
        session.data += self._read_piece(length)
        if server.drop_after_last_byte and len(session.data) == session.size:
            server.drop_after_last_byte = False
            self.close_connection = True
            return
        if len(session.data) == session.size:
            self._json(Answer(201, {"id": VIDEO_ID}))
        else:
            self._progress(session)

    def _answer_ask(self, server: PlayedYoutube, session: Session) -> None:
        if server.ask_answer is not None:
            self._json(server.ask_answer, server.ask_headers)
        elif len(session.data) == session.size:
            self._json(Answer(200, {"id": VIDEO_ID}))
        else:
            self._progress(session)

    def _progress(self, session: Session) -> None:
        """A 308 with no `Location`, and a `Range` only when something arrived."""
        held = len(session.data)
        self._reply(308, b"", {"Range": f"bytes=0-{held - 1}"} if held else {})

    def log_message(self, format: str, *args: object) -> None:
        """Keep the test output free of the server's log lines."""
