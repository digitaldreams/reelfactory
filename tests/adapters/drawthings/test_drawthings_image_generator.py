"""The Draw Things painter against a small local server that plays Draw Things (no real app)."""

import base64
import io
import json
import socket
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from threading import Thread
from typing import Any

import pytest
from PIL import Image

from reelfactory.adapters.drawthings import DrawThingsImageGenerator
from reelfactory.domain.errors import ToolNotReadyError


class Dropped:
    """A reply that closes the connection without answering."""


Reply = bytes | tuple[int, bytes] | Dropped  # a 200 body, a status with a body, or a dropped call


class PlayedDrawThings:
    """A local server that answers each txt2img call from a list of replies, and notes the calls."""

    def __init__(self) -> None:
        self.replies: list[Reply] = []
        self.requests: list[dict[str, object]] = []
        # The handler class below has its own `self`, so it reaches this server through `owner`.
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                self._answer(200, b"{}")

            def do_POST(self) -> None:
                size = int(self.headers["Content-Length"])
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


@pytest.fixture
def drawthings() -> Iterator[PlayedDrawThings]:
    server = PlayedDrawThings()
    yield server
    server.stop()


def a_reply_with(picture: Image.Image) -> bytes:
    buffer = io.BytesIO()
    picture.save(buffer, format="PNG")
    return json.dumps({"images": [base64.b64encode(buffer.getvalue()).decode()]}).encode()


def an_image_reply() -> bytes:
    return a_reply_with(Image.new("RGB", (20, 40), (30, 80, 120)))


EMPTY_REPLY = json.dumps({"images": []}).encode()


def painter(url: str, waits: list[float]) -> DrawThingsImageGenerator:
    return DrawThingsImageGenerator(url=url, sleep=waits.append)


A_CUT_OFF_PICTURE = json.dumps(
    {"images": [base64.b64encode(an_image_reply()[:60]).decode()]}
).encode()


@pytest.mark.parametrize(
    "nothing",
    [
        EMPTY_REPLY,
        (500, b""),
        Dropped(),
        A_CUT_OFF_PICTURE,
        json.dumps({"images": [base64.b64encode(b"not a picture").decode()]}).encode(),
    ],
    ids=["empty", "server-error", "dropped", "cut-off-picture", "not-a-picture"],
)
def test_b19_three_replies_of_nothing_give_false_after_three_tries_and_two_waits(
    drawthings: PlayedDrawThings, tmp_path: Path, nothing: Reply
) -> None:
    drawthings.replies = [nothing] * 3
    waits: list[float] = []

    result = painter(drawthings.url, waits).generate("a boat", "flat", tmp_path / "a.png")

    assert result is False
    assert len(drawthings.requests) == 3
    assert waits == [30, 30]
    assert not (tmp_path / "a.png").exists()


def test_b19_one_empty_reply_then_a_picture_gives_true(
    drawthings: PlayedDrawThings, tmp_path: Path
) -> None:
    drawthings.replies = [EMPTY_REPLY, an_image_reply()]
    waits: list[float] = []

    result = painter(drawthings.url, waits).generate("a boat", "flat", tmp_path / "x" / "a.png")

    assert result is True
    assert waits == [30]
    assert Image.open(tmp_path / "x" / "a.png").size == (20, 40)


def test_every_setting_is_sent_with_the_style_before_the_description(
    drawthings: PlayedDrawThings, tmp_path: Path
) -> None:
    drawthings.replies = [an_image_reply()]

    painter(drawthings.url, []).generate("a boat", "flat colours", tmp_path / "a.png")

    sent = drawthings.requests[0]
    assert sent["prompt"] == "flat colours a boat"
    assert (sent["width"], sent["height"]) == (896, 1600)  # the default (decision 74)
    assert sent["model"] == "flux_3_klein_i4x.ckpt"
    assert (sent["steps"], sent["guidance_scale"], sent["sampler"]) == (16, 1, "DDIM Trailing")
    assert sent["negative_prompt"] == ""  # the app's leftover negative prompt must not apply


def test_b18_a_picture_with_a_blank_top_strip_is_saved_trimmed(
    drawthings: PlayedDrawThings, tmp_path: Path
) -> None:
    """The trim runs inside generate, with the profile's largest strip."""
    picture = Image.new("RGB", (200, 400), (40, 60, 90))
    picture.paste((245, 240, 230), (0, 0, 200, 15))
    drawthings.replies = [a_reply_with(picture), a_reply_with(picture)]
    saved = tmp_path / "a.png"

    DrawThingsImageGenerator(url=drawthings.url).generate("a", "b", saved)
    assert Image.open(saved).size == (200, 400)
    assert Image.open(saved).getpixel((100, 0)) == (40, 60, 90)

    narrow = DrawThingsImageGenerator(url=drawthings.url, largest_blank_strip=0.02)
    narrow.generate("a", "b", saved)  # the strip is wider than 2%: left alone
    assert Image.open(saved).getpixel((100, 0)) == (245, 240, 230)


@pytest.mark.parametrize(
    ("status_detail", "words"),
    [
        ('Unrecognized model name "nope.ckpt"', "Unrecognized model name"),
        ("x" * 500, "x" * 200),
    ],
)
def test_a_refused_request_is_not_ready_with_the_servers_words_and_is_not_retried(
    drawthings: PlayedDrawThings, tmp_path: Path, status_detail: str, words: str
) -> None:
    body = json.dumps({"detail": status_detail}).encode()
    drawthings.replies = [(422, body)]
    waits: list[float] = []

    with pytest.raises(ToolNotReadyError) as refused:
        painter(drawthings.url, waits).generate("a", "b", tmp_path / "a.png")

    assert "HTTP 422" in str(refused.value)
    assert words in str(refused.value)
    assert "x" * 201 not in str(refused.value)
    assert "(model, sampler, size)" in refused.value.fix_hint
    assert len(drawthings.requests) == 1
    assert waits == []


def test_a_server_that_is_not_running_is_not_ready_not_nothing(tmp_path: Path) -> None:
    gone = DrawThingsImageGenerator(url="http://127.0.0.1:1", sleep=lambda _: None)

    with pytest.raises(ToolNotReadyError) as from_generate:
        gone.generate("a boat", "flat", tmp_path / "a.png")
    with pytest.raises(ToolNotReadyError) as from_check:
        gone.check_ready()
    assert "API server" in from_generate.value.fix_hint
    assert "API server" in from_check.value.fix_hint
    assert "http://127.0.0.1:1" in from_check.value.fix_hint  # built from the url, not port 7860


def test_readiness_passes_when_the_server_answers(drawthings: PlayedDrawThings) -> None:
    painter(drawthings.url, []).check_ready()


@pytest.mark.parametrize(
    "option",
    [
        {"url": "localhost"},
        {"width": 0},
        {"height": 1.5},
        {"width": 864},
        {"height": 1500},
        {"steps": True},
        {"wait_seconds": True},
        {"guidance": True},
        {"timeout_seconds": True},
        {"tries": 0},
        {"wait_seconds": -1},
        {"guidance": 0},
        {"largest_blank_strip": 0.6},
        {"model": " "},
        {"timeout_seconds": 0},
    ],
)
def test_a_wrong_option_value_is_refused(option: dict[str, Any]) -> None:
    with pytest.raises(ValueError, match=next(iter(option))):
        DrawThingsImageGenerator(**option)


def test_a_side_that_is_not_a_multiple_of_64_is_refused_with_the_reason_and_a_fix() -> None:
    """B10: Draw Things would round it, so the file would not have the profile's size."""
    message = r"^width 864 must be a multiple of 64, because .*\(try 832 or 896\)$"
    with pytest.raises(ValueError, match=message):
        DrawThingsImageGenerator(width=864)


@pytest.mark.parametrize(
    ("option", "side", "advice"),
    [("height", 64, "try 128"), ("height", 30, "try 128"), ("width", 8256, "try 8192")],
)
def test_a_side_outside_128_to_8192_is_refused_with_the_nearest_allowed_size(
    option: str, side: int, advice: str
) -> None:
    options: dict[str, Any] = {option: side}
    with pytest.raises(ValueError, match=rf"{option} {side} .*128 to 8192.*{advice}\)"):
        DrawThingsImageGenerator(**options)


@pytest.mark.parametrize("side", [128, 8192])
def test_the_smallest_and_largest_sides_are_accepted(side: int) -> None:
    DrawThingsImageGenerator(width=side, height=side)


def test_a_server_that_does_not_speak_http_is_not_ready() -> None:
    """A server set to gRPC answers with bytes that are not HTTP."""
    with socket.create_server(("127.0.0.1", 0)) as server:
        port = server.getsockname()[1]

        def answer_with_binary() -> None:
            connection, _ = server.accept()
            with connection:
                connection.recv(4096)
                connection.sendall(b"\x00\x00\x12\x04\x00\x00\x00\x00\x00 not http\r\n")

        thread = Thread(target=answer_with_binary, daemon=True)
        thread.start()
        with pytest.raises(ToolNotReadyError):
            DrawThingsImageGenerator(url=f"http://127.0.0.1:{port}").check_ready()
        thread.join()
