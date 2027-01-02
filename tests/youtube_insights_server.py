"""A played Google for the YouTube insights: token, channel, the `videos` list and the report.

Nothing real is called. It keeps every request, answers the `videos` list from the items a test
sets (an id it does not have is left out, as YouTube leaves out a deleted video) and answers
the report from the rows a test sets, in the column order a test sets.
"""

import json
import threading
import urllib.parse
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import cast

from google_server import GOOD_CHANNEL, GOOD_TOKENS, Answer

from reelfactory.adapters.youtube import GoogleAddresses

COLUMN_TYPES = {"video": "DIMENSION"}
ALL_COLUMNS = ("video", "views", "shares", "subscribersGained", "averageViewDuration")


def google_error(status: int, reason: str, message: str, *, in_details: bool = False) -> Answer:
    """Google's usual error form, with the reason in `errors` (old style) or in `details`."""
    error: dict[str, object] = {"code": status, "message": message, "status": "ERROR"}
    if in_details:
        error["details"] = [{"@type": "type.googleapis.com/google.rpc.ErrorInfo", "reason": reason}]
    else:
        error["errors"] = [{"reason": reason, "message": message}]
    return Answer(status, {"error": error})


def video_item(
    video_id: str,
    privacy: str = "public",
    publish_at: str | None = None,
    views: str | None = "10",
    likes: str | None = "2",
    comments: str | None = "1",
    published_at: str | None = None,
) -> dict[str, object]:
    """One entry of the `videos` list; a count of None is left out."""
    status: dict[str, object] = {"privacyStatus": privacy}
    if publish_at is not None:
        status["publishAt"] = publish_at
    counts = {"viewCount": views, "likeCount": likes, "commentCount": comments}
    statistics = {name: value for name, value in counts.items() if value is not None}
    item: dict[str, object] = {"id": video_id, "status": status, "statistics": statistics}
    if published_at is not None:
        item["snippet"] = {"publishedAt": published_at}
    return item


def playlist_entry(video_id: str | None, title: str = "A title") -> dict[str, object]:
    """One entry of a playlist page; no id leaves `contentDetails` without one."""
    details: dict[str, object] = {} if video_id is None else {"videoId": video_id}
    return {"snippet": {"title": title}, "contentDetails": details}


def _local(real_address: str, base: str) -> str:
    """The real address with only its scheme and host swapped for the local base.

    The query is the adapter's own (`part`, `maxResults`), so every test asserts the real one.
    The path is cut to its last word, which is what the handler routes on.
    """
    parts = urllib.parse.urlsplit(real_address)
    last_word = parts.path.rsplit("/", 1)[-1]
    query = f"?{parts.query}" if parts.query else ""
    return f"{base}/{last_word}{query}"


@dataclass(frozen=True)
class Seen:
    """One request: its path, its query values and its headers."""

    path: str
    query: dict[str, str]
    headers: dict[str, str]


@dataclass
class _State:
    items: dict[str, dict[str, object]] = field(default_factory=dict)
    rows: dict[str, dict[str, float]] = field(default_factory=dict)


class PlayedInsights(HTTPServer):
    def __init__(self) -> None:
        super().__init__(("127.0.0.1", 0), _Handler)
        self.requests: list[Seen] = []
        self.token_answer = GOOD_TOKENS
        self.channel_answer = GOOD_CHANNEL
        self.videos_answer: Answer | None = None  # replaces the list, for an error
        self.report_answer: Answer | None = None  # replaces the report, for an error
        self.items: dict[str, dict[str, object]] = {}
        self.rows: dict[str, dict[str, float]] = {}
        self.columns: tuple[str, ...] = ALL_COLUMNS  # the order of the report's columns
        self.playlists: dict[str, list[list[dict[str, object]]]] = {}  # id -> its pages
        self.playlist_answer: Answer | None = None  # replaces a playlist page, for an error
        self.next_token_override: str | None = None  # the token every page points to
        self.token_cycle: list[str] = []  # the tokens the pages point to, in turn, round and round
        self.drop_the_list = False  # close the connection on the videos list, with no answer
        threading.Thread(
            target=self.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True
        ).start()

    @property
    def addresses(self) -> GoogleAddresses:
        base = f"http://127.0.0.1:{self.server_port}"
        real = GoogleAddresses()
        return GoogleAddresses(
            authorization=f"{base}/auth",
            token=f"{base}/token",
            channel=_local(real.channel, base),
            videos=_local(real.videos, base),
            playlist_items=_local(real.playlist_items, base),
            reports=_local(real.reports, base),
        )

    def asked(self, path: str) -> list[Seen]:
        return [seen for seen in self.requests if seen.path == path]

    def stop(self) -> None:
        self.shutdown()
        self.server_close()


class _Handler(BaseHTTPRequestHandler):
    def _json(self, answer: Answer) -> None:
        body = json.dumps(answer.body).encode()
        self.send_response(answer.status)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _videos(self, server: PlayedInsights, query: dict[str, str]) -> None:
        if server.drop_the_list:
            self.close_connection = True
            return
        if server.videos_answer is not None:
            self._json(server.videos_answer)
            return
        asked = query["id"].split(",")
        if len(asked) > 50:
            self._json(Answer(400, {"error": {"message": "more than 50 ids in one list"}}))
            return
        self._json(Answer(200, {"items": [server.items[i] for i in asked if i in server.items]}))

    def _playlist(self, server: PlayedInsights, query: dict[str, str]) -> None:
        if server.playlist_answer is not None:
            self._json(server.playlist_answer)
            return
        pages = server.playlists.get(query["playlistId"])
        if pages is None:
            self._json(google_error(404, "playlistNotFound", "The playlist was not found."))
            return
        token = query.get("pageToken", "page0")
        number = int(token.removeprefix("page")) if token.startswith("page") else 0
        body: dict[str, object] = {"items": pages[number] if pages else []}
        if server.token_cycle:
            turn = len(server.asked("/playlistItems")) - 1
            body["nextPageToken"] = server.token_cycle[turn % len(server.token_cycle)]
        elif server.next_token_override is not None:
            body["nextPageToken"] = server.next_token_override
        elif number + 1 < len(pages):
            body["nextPageToken"] = f"page{number + 1}"
        self._json(Answer(200, body))

    def _report(self, server: PlayedInsights, query: dict[str, str]) -> None:
        if server.report_answer is not None:
            self._json(server.report_answer)
            return
        asked = query["filters"].removeprefix("video==").split(",")
        if len(asked) > 200:
            self._json(Answer(400, {"error": {"message": "more than 200 ids in one report"}}))
            return
        found = [video for video in asked if video in server.rows]
        headers = [
            {"name": name, "columnType": COLUMN_TYPES.get(name, "METRIC"), "dataType": "STRING"}
            for name in server.columns
        ]
        body: dict[str, object] = {"kind": "youtubeAnalytics#resultTable", "columnHeaders": headers}
        if found:  # with no data, Google leaves `rows` out
            body["rows"] = [
                [
                    video if name == "video" else server.rows[video].get(name)
                    for name in server.columns
                ]
                for video in found
            ]
        self._json(Answer(200, body))

    def do_GET(self) -> None:
        server = cast("PlayedInsights", self.server)
        parts = urllib.parse.urlsplit(self.path)
        query = dict(urllib.parse.parse_qsl(parts.query))
        headers = {name.lower(): value for name, value in self.headers.items()}
        server.requests.append(Seen(parts.path, query, headers))
        if parts.path == "/videos":
            self._videos(server, query)
        elif parts.path == "/playlistItems":
            self._playlist(server, query)
        elif parts.path == "/reports":
            self._report(server, query)
        else:
            self._json(server.channel_answer)

    def do_POST(self) -> None:
        server = cast("PlayedInsights", self.server)
        length = int(self.headers.get("Content-Length") or 0)
        form = dict(urllib.parse.parse_qsl(self.rfile.read(length).decode()))
        headers = {name.lower(): value for name, value in self.headers.items()}
        server.requests.append(Seen("/token", form, headers))
        self._json(server.token_answer)

    def log_message(self, format: str, *args: object) -> None:
        """Keep the test output free of the server's log lines."""
