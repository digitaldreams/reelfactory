"""B112: a lost connection is waited out, not "not running" (README 142), for Strata."""

import json
import socket
import threading
from pathlib import Path

import pytest
from dropping_server import (
    BIG_BODY_BYTES,
    a_server_that_resets_while_the_request_is_sent,
    a_server_with_a_broken_answer,
)
from PIL import Image

from reelfactory.adapters.strata import StrataVisionModel
from reelfactory.domain.errors import TemporaryError, ToolNotReadyError
from reelfactory.domain.picture_questions import QuestionKind


@pytest.fixture
def picture(tmp_path: Path) -> Path:
    path = tmp_path / "a.png"
    Image.new("RGB", (90, 160), (200, 30, 30)).save(path)
    return path


def ask(url: str, picture: Path, prompt: str = "Judge.", timeout: float = 0.2) -> object:
    model = StrataVisionModel(url=url, timeout_seconds=timeout, ready_timeout_seconds=0.2)
    return model.answer_yes_no(picture, ["Boat?"], prompt, "a boat", QuestionKind.CHECK)


def test_b112_a_drop_while_the_request_is_sent_is_a_temporary_error(picture: Path) -> None:
    with (
        a_server_that_resets_while_the_request_is_sent() as url,
        pytest.raises(TemporaryError, match="dropped the connection"),
    ):
        ask(url, picture, prompt="x" * BIG_BODY_BYTES, timeout=5)


@pytest.mark.parametrize(("cut_off", "text"), [(False, "did not answer"), (True, "dropped")])
def test_b112_a_refusal_whose_words_stall_or_are_cut_off_is_a_temporary_error(
    picture: Path, cut_off: bool, text: str
) -> None:
    with (
        a_server_with_a_broken_answer(400, cut_off) as url,
        pytest.raises(TemporaryError, match=text),
    ):
        ask(url, picture)


def test_b112_an_answer_cut_off_in_the_middle_is_a_drop_not_bad_http(picture: Path) -> None:
    """A good status whose body stops short is http.client.IncompleteRead."""
    with (
        a_server_with_a_broken_answer(200, cut_off=True) as url,
        pytest.raises(TemporaryError, match="dropped"),
    ):
        ask(url, picture)


def test_b112_a_server_that_does_not_speak_http_is_still_not_ready(picture: Path) -> None:
    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    listener.listen(1)

    def answer_with_nonsense() -> None:
        try:
            connection, _ = listener.accept()
        except OSError:
            return
        with connection:
            connection.recv(65536)
            connection.sendall(b"this is not http\r\n\r\n")

    thread = threading.Thread(target=answer_with_nonsense, daemon=True)
    thread.start()
    try:
        with pytest.raises(ToolNotReadyError, match="does not speak HTTP"):
            ask(f"http://127.0.0.1:{listener.getsockname()[1]}", picture, timeout=2)
    finally:
        listener.close()
        thread.join()


def test_b112_a_refused_connection_is_still_not_running(picture: Path) -> None:
    with socket.socket() as taken:
        taken.bind(("127.0.0.1", 0))
        port = taken.getsockname()[1]
    with pytest.raises(ToolNotReadyError, match="is not running"):
        ask(f"http://127.0.0.1:{port}", picture)


@pytest.mark.parametrize("cut_off", [False, True])
def test_b112_release_raises_nothing_when_the_answer_breaks(picture: Path, cut_off: bool) -> None:
    """One question first, so the release really looks at the list of models."""
    first = json.dumps({"choices": [{"message": {"content": '{"answers": [true]}'}}]}).encode()
    seen: list[bytes] = []
    with a_server_with_a_broken_answer(503, cut_off, first_answer=first, requests_seen=seen) as url:
        model = StrataVisionModel(url=url, ready_timeout_seconds=0.2, release_wait_seconds=0.3)
        model.answer_yes_no(picture, ["Boat?"], "Judge.", "a boat", QuestionKind.CHECK)
        model.release()
    assert len(seen) >= 2
    assert seen[1].startswith(b"GET /models")
