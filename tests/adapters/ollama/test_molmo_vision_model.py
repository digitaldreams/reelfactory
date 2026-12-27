"""The Molmo checker (README 117) against a tiny stand-in for Ollama; no real model is needed."""

import json
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any

import pytest
from PIL import Image

from reelfactory.adapters.ollama import MolmoVisionModel
from reelfactory.domain.errors import TemporaryError, ToolNotReadyError
from reelfactory.domain.picture_questions import QuestionKind

CHECK, FACT = QuestionKind.CHECK, QuestionKind.FACT


class PlayedOllama:
    """Answers `/api/chat` with the scripted replies in turn, then "Yes"; keeps every request."""

    def __init__(self) -> None:
        self.requests: list[dict[str, Any]] = []
        self.replies: list[str] = []
        self.status = 200
        self.raw_body: bytes | None = None
        self.models = ["molmo3:latest"]
        played = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                self._send(200, {"models": [{"name": name} for name in played.models]})

            def do_POST(self) -> None:
                request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                played.requests.append(request)
                if played.status != 200:
                    self._send(played.status, {"error": "it broke"})
                elif played.raw_body is not None:
                    self._send_bytes(200, played.raw_body)
                else:
                    reply = played.replies.pop(0) if played.replies else "Yes"
                    self._send(200, {"message": {"content": reply}})

            def _send(self, status: int, body: object) -> None:
                self._send_bytes(status, json.dumps(body).encode())

            def _send_bytes(self, status: int, body: bytes) -> None:
                self.send_response(status)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, format: str, *args: object) -> None:
                """Keep the test output quiet."""

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"

    @property
    def questions(self) -> list[dict[str, Any]]:
        return [request for request in self.requests if request["messages"]]

    @property
    def unloads(self) -> list[dict[str, Any]]:
        return [request for request in self.requests if not request["messages"]]


@pytest.fixture
def ollama() -> Iterator[PlayedOllama]:
    played = PlayedOllama()
    threading.Thread(target=played.server.serve_forever, daemon=True).start()
    yield played
    played.server.shutdown()
    played.server.server_close()


def pictures(folder: Path, count: int) -> list[Path]:
    paths = [folder / f"picture-{number}.png" for number in range(count)]
    for path in paths:
        Image.new("RGB", (40, 80), "brown").save(path)
    return paths


def test_each_question_is_its_own_request_and_the_answers_keep_their_order(
    ollama: PlayedOllama, tmp_path: Path
) -> None:
    ollama.replies = ["Yes", "no."]
    (path,) = pictures(tmp_path, 1)

    answers = MolmoVisionModel(ollama.url).answer_yes_no(path, ["A?", "B?"], "Judge.", "x", CHECK)

    assert answers == (True, False)
    texts = [request["messages"][0]["content"] for request in ollama.questions]
    assert texts == [f"Judge.\n{q}\nAnswer with one word: yes or no." for q in ("A?", "B?")]
    assert all(len(request["messages"][0]["images"]) == 1 for request in ollama.questions)
    assert ollama.requests[0]["options"]["temperature"] == 0


def test_b17_only_a_fact_question_gets_the_description(
    ollama: PlayedOllama, tmp_path: Path
) -> None:
    (path,) = pictures(tmp_path, 1)
    molmo = MolmoVisionModel(ollama.url)

    molmo.answer_yes_no(path, ["A?"], "Judge.", "a red cup", FACT)
    molmo.answer_yes_no(path, ["A?"], "Judge.", "a red cup", CHECK)

    fact, check = (request["messages"][0]["content"] for request in ollama.questions)
    assert "a red cup" in fact
    assert "a red cup" not in check


def test_a_reply_without_yes_or_no_is_no_answer(ollama: PlayedOllama, tmp_path: Path) -> None:
    ollama.replies = ["Yes", "A cup."]
    (path,) = pictures(tmp_path, 1)
    molmo = MolmoVisionModel(ollama.url)
    assert molmo.answer_yes_no(path, ["A?", "B?"], "J", "x", CHECK) is None


@pytest.mark.parametrize("body", [b"not json", b"{}", b'{"message": {"content": 3}}'])
def test_a_reply_that_cannot_be_read_is_no_answer(
    ollama: PlayedOllama, tmp_path: Path, body: bytes
) -> None:
    ollama.raw_body = body
    (path,) = pictures(tmp_path, 1)
    assert MolmoVisionModel(ollama.url).answer_yes_no(path, ["A?"], "J", "x", CHECK) is None


def test_no_questions_ask_nothing(ollama: PlayedOllama) -> None:
    molmo = MolmoVisionModel(ollama.url)
    assert molmo.answer_yes_no(Path("none.png"), [], "J", "x", CHECK) == ()
    assert ollama.requests == []


def test_the_model_is_unloaded_after_every_few_pictures(
    ollama: PlayedOllama, tmp_path: Path
) -> None:
    molmo = MolmoVisionModel(ollama.url, pictures_per_load=2)
    for path in pictures(tmp_path, 5):
        molmo.answer_yes_no(path, ["A?"], "J", "x", CHECK)
        molmo.answer_yes_no(path, ["B?"], "J", "x", FACT)  # the same picture counts once

    kinds = ["ask" if request["messages"] else "unload" for request in ollama.requests]
    assert kinds == [*["ask"] * 4, "unload", *["ask"] * 4, "unload", *["ask"] * 2]


def test_release_unloads_once_and_only_after_use(ollama: PlayedOllama, tmp_path: Path) -> None:
    molmo = MolmoVisionModel(ollama.url)
    molmo.release()
    assert ollama.requests == []
    molmo.answer_yes_no(pictures(tmp_path, 1)[0], ["A?"], "J", "x", CHECK)
    molmo.release()
    molmo.release()
    assert [request["keep_alive"] for request in ollama.unloads] == [0]


def test_release_says_nothing_when_ollama_is_gone(ollama: PlayedOllama, tmp_path: Path) -> None:
    molmo = MolmoVisionModel(ollama.url)
    molmo.answer_yes_no(pictures(tmp_path, 1)[0], ["A?"], "J", "x", CHECK)
    ollama.server.shutdown()
    ollama.server.server_close()
    molmo.release()


@pytest.mark.parametrize(("status", "error"), [(500, TemporaryError), (404, ToolNotReadyError)])
def test_an_error_from_ollama_says_what_it_said(
    ollama: PlayedOllama, tmp_path: Path, status: int, error: type[Exception]
) -> None:
    ollama.status = status
    (path,) = pictures(tmp_path, 1)
    with pytest.raises(error, match="it broke"):
        MolmoVisionModel(ollama.url).answer_yes_no(path, ["A?"], "J", "x", CHECK)


def test_ranking_keeps_the_given_order_and_asks_nothing(ollama: PlayedOllama) -> None:
    assert MolmoVisionModel(ollama.url).rank([Path("a"), Path("b")], "Pick.") == (0, 1)
    assert ollama.requests == []


def test_readiness_needs_the_model_and_loads_nothing(ollama: PlayedOllama) -> None:
    MolmoVisionModel(ollama.url).check_ready()
    ollama.models = ["other-model:latest"]
    with pytest.raises(ToolNotReadyError, match="molmo3"):
        MolmoVisionModel(ollama.url).check_ready()
    assert ollama.requests == []


@pytest.mark.parametrize(
    "options",
    [
        {"url": "ollama"},
        {"model": " "},
        {"picture_size": 0},
        {"pictures_per_load": True},
        {"context_tokens": 1.5},
        {"timeout_seconds": 0},
    ],
)
def test_a_wrong_option_is_named(options: dict[str, Any]) -> None:
    with pytest.raises(ValueError, match=next(iter(options))):
        MolmoVisionModel(**options)
