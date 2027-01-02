"""A played Facebook for the insights: the Page check, a video's status and its metrics.

Nothing real is called. It keeps every request, answers the status from the state a test sets (an
id in `gone` gets Facebook's "does not exist" refusal) and answers the metrics from the values a
test sets: a metric a test leaves out is left out of the answer, and a metric in `refused` makes
the whole request fail with code 100, as Facebook does for a metric that is no longer valid.
`video_reels` answers the page a test set for the `after` cursor asked ("" for the first page).
"""

import json
import threading
import urllib.parse
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import cast

from facebook_server import Answer

from reelfactory.adapters.facebook import GraphAddresses


def graph_error(code: int, message: str, status: int = 400, subcode: int | None = None) -> Answer:
    """Facebook's usual error form, with an optional subcode."""
    error: dict[str, object] = {"message": message, "type": "OAuthException", "code": code}
    if subcode is not None:
        error["error_subcode"] = subcode
    return Answer(status, {"error": error})


def status_of(publish_status: object) -> Answer:
    """The answer to `?fields=status`, with only the publishing phase."""
    return Answer(
        200, {"status": {"publishing_phase": {"publish_status": publish_status}}, "id": "x"}
    )


@dataclass(frozen=True)
class Seen:
    path: str
    query: dict[str, str]
    headers: dict[str, str]


class PlayedInsights(HTTPServer):
    def __init__(self) -> None:
        super().__init__(("127.0.0.1", 0), _Handler)
        self.requests: list[Seen] = []
        self.me_answer = Answer(200, {"id": "1122", "name": "কফি পেজ"})
        self.states: dict[str, object] = {}  # video id -> the publish_status word
        self.gone: set[str] = set()
        self.created: dict[str, object] = {}  # video id -> the created_time text
        self.reel_pages: dict[str, dict[str, object]] = {}  # `after` cursor ("" first) -> answer
        self.reels_answer: Answer | None = None  # replaces every answer to `video_reels`
        self.state_answer: Answer | None = None  # replaces every answer to a status
        self.values: dict[str, dict[str, object]] = {}  # video id -> metric -> value
        self.refused: set[str] = set()  # metrics that Facebook refuses with code 100
        self.insights_answer: Answer | None = None  # replaces every answer to the metrics
        self.drop_insights = False  # close the connection on a metrics request, no answer
        threading.Thread(
            target=self.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True
        ).start()

    @property
    def addresses(self) -> GraphAddresses:
        return GraphAddresses(base=f"http://127.0.0.1:{self.server_port}/v27.0")

    def asked(self, suffix: str) -> list[Seen]:
        return [seen for seen in self.requests if seen.path.endswith(suffix)]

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

    def _reels(self, server: PlayedInsights, query: dict[str, str]) -> None:
        """The page a test set for the `after` cursor asked; the first page has the cursor ""."""
        if server.reels_answer is not None:
            self._json(server.reels_answer)
            return
        self._json(Answer(200, server.reel_pages[query.get("after", "")]))

    def _status(self, server: PlayedInsights, video_id: str) -> None:
        if server.state_answer is not None:
            self._json(server.state_answer)
        elif video_id in server.gone or video_id not in server.states:
            self._json(graph_error(100, "Object does not exist", subcode=33))
        else:
            answer = status_of(server.states[video_id])
            if video_id in server.created:
                answer.body["created_time"] = server.created[video_id]
            self._json(answer)

    def _metrics(self, server: PlayedInsights, video_id: str, query: dict[str, str]) -> None:
        if server.drop_insights:
            self.close_connection = True
            return
        if server.insights_answer is not None:
            self._json(server.insights_answer)
            return
        asked = query["metric"].split(",")
        if server.refused.intersection(asked):
            self._json(graph_error(100, "(#100) The value must be a valid insights metric"))
            return
        known = server.values.get(video_id, {})
        rows = [
            {
                "name": name,
                "period": "lifetime",
                "values": [{"value": known[name]}],
                "title": name,
                "id": f"{video_id}/video_insights/{name}/lifetime",
            }
            for name in asked
            if name in known
        ]
        self._json(Answer(200, {"data": rows}))

    def do_GET(self) -> None:
        server = cast("PlayedInsights", self.server)
        parts = urllib.parse.urlsplit(self.path)
        query = dict(urllib.parse.parse_qsl(parts.query))
        headers = {name.lower(): value for name, value in self.headers.items()}
        server.requests.append(Seen(parts.path, query, headers))
        pieces = parts.path.strip("/").split("/")
        if pieces[-1] == "me":
            self._json(server.me_answer)
        elif pieces[-1] == "video_reels":
            self._reels(server, query)
        elif pieces[-1] == "video_insights":
            self._metrics(server, pieces[-2], query)
        else:
            self._status(server, pieces[-1])

    def log_message(self, format: str, *args: object) -> None:
        """Keep the test output free of the server's log lines."""
