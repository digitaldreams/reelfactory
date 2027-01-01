"""A played Facebook (Graph API) on this machine, never the real one.

For the login: swap, permissions and Pages. For the channel: the Page check, the three steps of a
Reels upload (start, send, finish) and the status. It keeps every request (path, query values,
headers) and answers with the replies a test sets; switches play a drop halfway through the send,
a busy send, a lost finish, a processing that fails or never ends.
"""

import email.message
import email.parser
import email.policy
import json
import threading
import urllib.parse
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import cast

from reelfactory.adapters.facebook import GraphAddresses

APP_ID = "app-id-made-up-123"
APP_SECRET = "app-secret-made-up-456"
COPIED_TOKEN = "copied-token-made-up-789"
LONG_TOKEN = "long-token-made-up-abc"
PAGE_TOKEN = "page-token-made-up-def"
OTHER_PAGE_TOKEN = "page-token-other-made-up-ghi"
UPLOAD_SECRET = "upload-secret-made-up-xyz"
VIDEO_ID = "5566778899"
ALL_SECRETS = (
    APP_ID,
    APP_SECRET,
    COPIED_TOKEN,
    LONG_TOKEN,
    PAGE_TOKEN,
    OTHER_PAGE_TOKEN,
    UPLOAD_SECRET,
)

PERMISSIONS = (
    "pages_show_list",
    "pages_read_engagement",
    "pages_manage_posts",
    "read_insights",
    "pages_manage_engagement",
)


@dataclass(frozen=True)
class Seen:
    method: str
    path: str
    query: dict[str, str]
    headers: dict[str, str]
    form: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class SeenThumbnail:
    """One `POST /<video id>/thumbnails`, its multipart body taken apart."""

    path: str
    headers: dict[str, str]
    fields: dict[str, str]
    file_field: str
    file_name: str
    picture: bytes
    raw: bytes


def thumbnail_of(path: str, headers: dict[str, str], raw: bytes) -> SeenThumbnail:
    """Read a multipart body the way a server would: by its boundary, not by looking for text."""
    head = f"Content-Type: {headers['content-type']}\r\n\r\n".encode()
    message = email.parser.BytesParser(policy=email.policy.HTTP).parsebytes(head + raw)
    fields: dict[str, str] = {}
    file_field = file_name = ""
    picture = b""
    for part in message.iter_parts():
        assert isinstance(part, email.message.EmailMessage)
        name = str(part.get_param("name", header="content-disposition"))
        if part.get_filename() is None:
            fields[name] = part.get_content()
        else:
            file_field, file_name = name, str(part.get_filename())
            picture = cast("bytes", part.get_payload(decode=True))
    return SeenThumbnail(path, headers, fields, file_field, file_name, picture, raw)


@dataclass
class Answer:
    status: int
    body: dict[str, object]


def granted(*names: str) -> Answer:
    rows: list[object] = [{"permission": name, "status": "granted"} for name in names]
    return Answer(200, {"data": rows})


def pages(*found: tuple[str, str, str]) -> Answer:
    rows: list[object] = [{"id": i, "name": n, "access_token": t} for i, n, t in found]
    return Answer(200, {"data": rows})


def facebook_error(code: int, message: str, status: int = 400) -> Answer:
    return Answer(status, {"error": {"message": message, "type": "OAuthException", "code": code}})


GOOD_SWAP = Answer(200, {"access_token": LONG_TOKEN, "token_type": "bearer"})
GOOD_PERMISSIONS = granted(*PERMISSIONS)
ONE_PAGE = pages(("1122", "কফি পেজ", PAGE_TOKEN))
TWO_PAGES = pages(("1122", "কফি পেজ", PAGE_TOKEN), ("3344", "Second Page", OTHER_PAGE_TOKEN))


class PlayedFacebook(HTTPServer):
    def __init__(self) -> None:
        super().__init__(("127.0.0.1", 0), _Handler)
        self.requests: list[Seen] = []
        # the login
        self.swap_answer = GOOD_SWAP
        self.permissions_answer = GOOD_PERMISSIONS
        self.accounts_answer = ONE_PAGE
        # the channel
        self.me_answer = Answer(200, {"id": "1122", "name": "কফি পেজ"})
        self.start_answer: Answer | None = None  # an error to give instead of a start
        self.finish_answer: Answer | None = None  # an error to give instead of a finish
        self.upload_answer: Answer | None = None  # an error for every send
        self.status_answer: Answer | None = None  # replaces every answer to the status
        self.drop_after_bytes: int | None = None  # read this many bytes of the next send, then drop
        self.busy_sends = 0  # answer 503 to this many sends, keeping none of their bytes
        self.drop_finish: str | None = None  # "after": taken, answer lost; "before": lost unseen
        self.finish_unreadable = False  # finish taken, answered 200 with something not JSON
        self.processing = "complete"  # or "error" or "in_progress"
        self.processing_polls_before_done = 0  # in_progress this many times first
        self.processing_errors: list[str] = []
        self.received = bytearray()
        self.upload_offsets: list[int] = []
        self.send_headers: list[dict[str, str]] = []
        self.forms: list[dict[str, str]] = []  # every form posted to video_reels
        self.thumbnails: list[SeenThumbnail] = []  # every picture posted to /thumbnails
        self.thumbnail_answer = Answer(200, {"success": True})
        self.drop_thumbnail = False  # read the thumbnail, then drop the connection unanswered
        self.finished = False
        self.status_asks = 0
        threading.Thread(
            target=self.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True
        ).start()

    @property
    def base(self) -> str:
        return f"http://127.0.0.1:{self.server_port}"

    @property
    def addresses(self) -> GraphAddresses:
        return GraphAddresses(base=f"{self.base}/v27.0")

    @property
    def upload_url(self) -> str:
        return f"{self.base}/rupload/{VIDEO_ID}?secret={UPLOAD_SECRET}"

    def finishes(self) -> list[dict[str, str]]:
        return [form for form in self.forms if form.get("upload_phase") == "finish"]

    def stop(self) -> None:
        self.shutdown()
        self.server_close()

    def status_body(self) -> Answer:
        """What the status says: how much arrived, the processing and the publishing."""
        self.status_asks += 1
        if self.status_answer is not None:
            return self.status_answer
        processing: dict[str, object] = {"status": "not_started"}
        if self.finished:
            if self.processing_polls_before_done > 0:
                self.processing_polls_before_done -= 1
                processing = {"status": "in_progress"}
            else:
                processing = {"status": self.processing}
                if self.processing == "error":
                    processing["errors"] = [{"message": m} for m in self.processing_errors]
        status = {
            "video_status": "upload_complete" if self.finished else "uploading",
            "uploading_phase": {"status": "in_progress", "bytes_transfered": len(self.received)},
            "processing_phase": processing,
            "publishing_phase": {"status": "not_started" if not self.finished else "draft"},
        }
        return Answer(200, {"status": status})


class _Handler(BaseHTTPRequestHandler):
    def _seen(self, form: dict[str, str] | None = None) -> tuple[PlayedFacebook, Seen]:
        server = cast("PlayedFacebook", self.server)
        parts = urllib.parse.urlsplit(self.path)
        query = dict(urllib.parse.parse_qsl(parts.query))
        headers = {name.lower(): value for name, value in self.headers.items()}
        seen = Seen(self.command, parts.path, query, headers, form or {})
        server.requests.append(seen)
        return server, seen

    def _reply(self, answer: Answer) -> None:
        body = json.dumps(answer.body).encode()
        self.send_response(answer.status)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        server, seen = self._seen()
        path = seen.path
        if path.endswith("/oauth/access_token"):
            answer = server.swap_answer
        elif path.endswith("/me/permissions"):
            answer = server.permissions_answer
        elif path.endswith("/me/accounts"):
            answer = server.accounts_answer
        elif path.endswith("/me"):
            answer = server.me_answer
        elif path.endswith(f"/{VIDEO_ID}"):
            answer = server.status_body()
        else:
            answer = Answer(404, {})
        self._reply(answer)

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length") or 0)
        if self.path.startswith("/rupload/"):
            self._take_bytes(length)
            return
        if self.path.endswith("/thumbnails"):
            self._take_thumbnail(length)
            return
        form = dict(urllib.parse.parse_qsl(self.rfile.read(length).decode()))
        server, _ = self._seen(form)
        server.forms.append(form)
        if form.get("upload_phase") == "start":
            self._reply(
                server.start_answer
                or Answer(200, {"video_id": VIDEO_ID, "upload_url": server.upload_url})
            )
            return
        if server.drop_finish == "before":
            self.close_connection = True
            return
        if server.finish_answer is not None:
            self._reply(server.finish_answer)
            return
        server.finished = True
        if server.drop_finish == "after":
            self.close_connection = True
            return
        if server.finish_unreadable:
            body = b"<html>not json</html>"
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        self._reply(Answer(200, {"success": True}))

    def _take_thumbnail(self, length: int) -> None:
        server, seen = self._seen()
        raw = self.rfile.read(length)
        server.thumbnails.append(thumbnail_of(seen.path, seen.headers, raw))
        if server.drop_thumbnail:
            self.close_connection = True
            return
        self._reply(server.thumbnail_answer)

    def _take_bytes(self, length: int) -> None:
        server, seen = self._seen()
        server.upload_offsets.append(int(seen.headers["offset"]))
        server.send_headers.append(seen.headers)
        if server.upload_answer is not None:
            self.rfile.read(length)
            self._reply(server.upload_answer)
            return
        if server.busy_sends > 0:
            server.busy_sends -= 1
            self.rfile.read(length)
            self._reply(Answer(503, {}))
            return
        if int(seen.headers["offset"]) != len(server.received):
            self.rfile.read(length)
            self._reply(facebook_error(1363033, "the offset is not where the upload stopped"))
            return
        if server.drop_after_bytes is not None:
            server.received += self.rfile.read(server.drop_after_bytes)
            server.drop_after_bytes = None
            self.close_connection = True
            return
        server.received += self.rfile.read(length)
        self._reply(Answer(200, {"success": True}))

    def log_message(self, format: str, *args: object) -> None:
        """Keep the test output free of the server's log lines."""
