"""The Strata vision model against a small local server that plays Strata (no real app)."""

import base64
import contextlib
import io
import json
import socket
import urllib.error
import urllib.request
from collections.abc import Callable, Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from threading import Thread
from typing import Any

import pytest
from PIL import Image

from reelfactory.adapters.strata import StrataVisionModel
from reelfactory.domain.errors import TemporaryError, ToolNotReadyError
from reelfactory.domain.picture_questions import QuestionKind

Reply = bytes | tuple[int, bytes]  # a 200 body, or a status with a body

LOADED = {"id": "inkling-2-mini-sq-10", "status": {"value": "loaded"}, "meta": {"aliases": []}}


def models_reply(*models: dict[str, Any]) -> bytes:
    return json.dumps({"object": "list", "data": list(models)}).encode()


def chat_reply(content: object) -> bytes:
    return json.dumps({"choices": [{"message": {"content": content}}]}).encode()


def answers(*values: bool) -> bytes:
    return chat_reply(json.dumps({"answers": list(values)}))


def order(*positions: int) -> bytes:
    return chat_reply(json.dumps({"order": list(positions)}))


class PlayedStrata:
    """A local server: GET /models gives `models`; each POST gets the next reply, and is noted."""

    def __init__(self) -> None:
        self.models: bytes = models_reply(LOADED)
        self.next_models: list[bytes] = []  # one-off answers to GET /models, used before `models`
        self.model_reads = 0
        self.replies: list[Reply] = []
        self.requests: list[dict[str, Any]] = []
        owner = self  # the handler class below has its own `self`

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                owner.model_reads += 1
                self._answer(200, owner.next_models.pop(0) if owner.next_models else owner.models)

            def do_POST(self) -> None:
                size = int(self.headers["Content-Length"])
                owner.requests.append(json.loads(self.rfile.read(size)))
                reply = owner.replies.pop(0)
                if isinstance(reply, tuple):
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
        self.url = f"http://127.0.0.1:{self._server.server_port}/v1"
        Thread(
            target=self._server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True
        ).start()

    def stop(self) -> None:
        self._server.shutdown()
        self._server.server_close()


@pytest.fixture
def strata() -> Iterator[PlayedStrata]:
    server = PlayedStrata()
    yield server
    server.stop()


@pytest.fixture
def picture(tmp_path: Path) -> Path:
    path = tmp_path / "a.png"
    Image.new("RGB", (900, 1600), (200, 30, 30)).save(path)
    return path


def model_at(url: str, **options: Any) -> StrataVisionModel:
    return StrataVisionModel(url=url, **options)


def text_sent(request: dict[str, Any]) -> str:
    return request["messages"][0]["content"][0]["text"]


def check(vision: StrataVisionModel, picture: Path, *questions: str) -> tuple[bool, ...] | None:
    return vision.answer_yes_no(picture, questions, "Judge.", "a red boat", QuestionKind.CHECK)


# --- B21: the thinking level comes from the profile ---------------------------------------


def test_b21_a_check_asks_with_the_profiles_check_level(
    strata: PlayedStrata, picture: Path
) -> None:
    strata.replies = [answers(True)]

    check(model_at(strata.url, check_effort="minimal", check_max_tokens=123), picture, "Boat?")

    sent = strata.requests[0]
    assert sent["reasoning_effort"] == "minimal"
    assert sent["max_tokens"] == 123
    assert sent["temperature"] == 0
    assert sent["model"] == "inkling-2-mini-sq-10"


def test_b21_a_fact_question_asks_with_the_profiles_fact_level(
    strata: PlayedStrata, picture: Path
) -> None:
    strata.replies = [answers(True)]

    model_at(strata.url, fact_effort="high", fact_max_tokens=456).answer_yes_no(
        picture, ["Are they cherries?"], "Judge.", "red cherries", QuestionKind.FACT
    )

    assert strata.requests[0]["reasoning_effort"] == "high"
    assert strata.requests[0]["max_tokens"] == 456


def test_b21_the_defaults_are_low_for_checks_and_medium_for_facts(
    strata: PlayedStrata, picture: Path
) -> None:
    strata.replies = [answers(True), answers(True)]
    vision = model_at(strata.url)

    check(vision, picture, "Boat?")
    vision.answer_yes_no(picture, ["Boat?"], "Judge.", "a boat", QuestionKind.FACT)

    assert [r["reasoning_effort"] for r in strata.requests] == ["low", "medium"]
    assert [r["max_tokens"] for r in strata.requests] == [800, 2000]


def test_b21_ranking_uses_the_fact_level_and_the_rank_prompt(
    strata: PlayedStrata, picture: Path
) -> None:
    strata.replies = [order(1, 0)]

    result = model_at(strata.url, fact_effort="high").rank([picture, picture], "Pick the best.")

    assert result == (1, 0)
    sent = strata.requests[0]
    assert sent["reasoning_effort"] == "high"
    assert sent["max_tokens"] == 2000
    assert text_sent(sent).startswith("Pick the best.")
    parts = sent["messages"][0]["content"]
    assert [part["type"] for part in parts] == ["text", "image_url", "image_url"]


# --- B17, adapter half: facts come with the description -------------------------------------


def test_b17_a_fact_question_carries_the_description_and_a_check_does_not(
    strata: PlayedStrata, picture: Path
) -> None:
    strata.replies = [answers(True), answers(True)]
    vision = model_at(strata.url)

    vision.answer_yes_no(picture, ["Boat?"], "Judge.", "a red boat at dawn", QuestionKind.FACT)
    vision.answer_yes_no(picture, ["Boat?"], "Judge.", "a red boat at dawn", QuestionKind.CHECK)

    assert "a red boat at dawn" in text_sent(strata.requests[0])
    assert "a red boat at dawn" not in text_sent(strata.requests[1])


def test_the_text_is_the_prompt_then_the_numbered_questions_then_the_format(
    strata: PlayedStrata, picture: Path
) -> None:
    strata.replies = [answers(True, False)]

    check(model_at(strata.url), picture, "Boat?", "Text?")

    lines = text_sent(strata.requests[0]).splitlines()
    assert lines[:3] == ["Judge.", "1. Boat?", "2. Text?"]
    assert lines[3].startswith("Reply with ONLY one JSON object")
    assert '"answers"' in lines[3]


def test_the_fact_text_puts_the_description_between_the_prompt_and_the_questions(
    strata: PlayedStrata, picture: Path
) -> None:
    strata.replies = [answers(True)]

    model_at(strata.url).answer_yes_no(
        picture, ["Boat?"], "Judge.", "a red boat", QuestionKind.FACT
    )

    lines = text_sent(strata.requests[0]).splitlines()
    assert lines[0] == "Judge."
    assert "a red boat" in lines[1]
    assert lines[2] == "1. Boat?"


def test_the_ranking_text_numbers_the_pictures_from_zero_and_names_the_format(
    strata: PlayedStrata, picture: Path
) -> None:
    strata.replies = [order(0, 1, 2)]

    model_at(strata.url).rank([picture] * 3, "Pick.")

    text = text_sent(strata.requests[0])
    assert "0. picture 0" in text
    assert "2. picture 2" in text
    assert text.splitlines()[-1].startswith("Reply with ONLY one JSON object")
    assert '"order"' in text.splitlines()[-1]


# --- the picture --------------------------------------------------------------------------


def test_the_sent_picture_is_a_jpeg_whose_longer_side_is_the_picture_size(
    strata: PlayedStrata, picture: Path
) -> None:
    strata.replies = [answers(True)]

    check(model_at(strata.url, picture_size=400), picture, "Boat?")

    url = strata.requests[0]["messages"][0]["content"][1]["image_url"]["url"]
    assert url.startswith("data:image/jpeg;base64,")
    sent = Image.open(io.BytesIO(base64.b64decode(url.split(",", 1)[1])))
    assert sent.format == "JPEG"
    assert sent.size == (225, 400)  # 900x1600 shrunk, same shape


def test_a_picture_smaller_than_the_picture_size_is_not_enlarged(
    strata: PlayedStrata, tmp_path: Path
) -> None:
    small = tmp_path / "small.png"
    Image.new("RGBA", (100, 50), (1, 2, 3, 255)).save(small)
    strata.replies = [answers(True)]

    check(model_at(strata.url), small, "Boat?")

    url = strata.requests[0]["messages"][0]["content"][1]["image_url"]["url"]
    sent = Image.open(io.BytesIO(base64.b64decode(url.split(",", 1)[1])))
    assert sent.size == (100, 50)


# --- reading the reply ----------------------------------------------------------------------


def test_decision_78_extra_answers_are_ignored(strata: PlayedStrata, picture: Path) -> None:
    strata.replies = [answers(True, True, True)]

    assert check(model_at(strata.url), picture, "One?") == (True,)


def test_decision_78_a_short_answer_list_is_asked_once_more_and_then_gives_none(
    strata: PlayedStrata, picture: Path
) -> None:
    strata.replies = [answers(True), answers(True)]

    assert check(model_at(strata.url), picture, "One?", "Two?") is None
    assert len(strata.requests) == 2


def test_decision_78_a_full_list_on_the_retry_is_used(strata: PlayedStrata, picture: Path) -> None:
    strata.replies = [answers(True), answers(True, False)]

    assert check(model_at(strata.url), picture, "One?", "Two?") == (True, False)
    assert len(strata.requests) == 2


def test_a_thinking_part_is_cut_off_and_list_content_is_read(
    strata: PlayedStrata, picture: Path
) -> None:
    thinking = '<think>maybe {"answers": [false]} </think>\n{"answers": [true]}'
    strata.replies = [
        chat_reply(thinking),
        chat_reply([{"type": "text", "text": '{"answers": [true]}'}]),
    ]
    vision = model_at(strata.url)

    assert check(vision, picture, "Boat?") == (True,)
    assert check(vision, picture, "Boat?") == (True,)


def test_an_unreadable_reply_is_asked_once_more_and_then_the_good_answers_are_used(
    strata: PlayedStrata, picture: Path
) -> None:
    strata.replies = [chat_reply("I cannot tell."), answers(True, False)]

    assert check(model_at(strata.url), picture, "One?", "Two?") == (True, False)
    assert len(strata.requests) == 2


@pytest.mark.parametrize(
    "unreadable",
    [chat_reply("no json"), chat_reply('{"answers": "yes"}'), chat_reply(None), b"not json at all"],
    ids=["no-json", "wrong-shape", "no-content", "not-a-reply"],
)
def test_decision_78_two_unreadable_replies_give_no_answers_at_all(
    strata: PlayedStrata, picture: Path, unreadable: bytes
) -> None:
    strata.replies = [unreadable, unreadable]

    assert check(model_at(strata.url), picture, "One?", "Two?") is None
    assert len(strata.requests) == 2


def test_decision_78_text_that_looks_like_json_but_is_not_is_unreadable(
    strata: PlayedStrata, picture: Path
) -> None:
    broken = chat_reply('{"answers": [true,}')
    strata.replies = [broken, broken]

    assert check(model_at(strata.url), picture, "One?") is None


def test_decision_78_a_reply_cut_off_inside_its_thinking_is_unreadable(
    strata: PlayedStrata, picture: Path
) -> None:
    """The draft inside an unclosed <think> must not be taken as the answer."""
    cut_off = chat_reply('<think>maybe {"answers": [true]} but let me')
    strata.replies = [cut_off, cut_off]

    assert check(model_at(strata.url), picture, "One?") is None


def test_no_questions_are_not_asked(strata: PlayedStrata, picture: Path) -> None:
    assert check(model_at(strata.url), picture) == ()
    assert strata.requests == []


# --- ranking --------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("reply", "expected"),
    [
        (order(2, 0, 1), (2, 0, 1)),
        (order(2), (2, 0, 1)),
        (order(1, 1, 0), (1, 0, 2)),
        (order(7, -1, 2), (2, 0, 1)),
        (chat_reply('{"order": [true, 1.5, "0", 1]}'), (1, 0, 2)),
    ],
    ids=["valid", "partial", "duplicate", "out-of-range", "not-whole-numbers"],
)
def test_a_ranking_is_always_completed_to_every_position_once(
    strata: PlayedStrata, picture: Path, reply: bytes, expected: tuple[int, ...]
) -> None:
    strata.replies = [reply]

    assert model_at(strata.url).rank([picture] * 3, "Pick.") == expected


def test_an_unreadable_ranking_keeps_the_given_order_after_two_tries(
    strata: PlayedStrata, picture: Path
) -> None:
    strata.replies = [chat_reply("no idea"), chat_reply("still no idea")]

    assert model_at(strata.url).rank([picture] * 3, "Pick.") == (0, 1, 2)
    assert len(strata.requests) == 2


def test_fewer_than_two_pictures_need_no_question(strata: PlayedStrata, picture: Path) -> None:
    vision = model_at(strata.url)

    assert vision.rank([], "Pick.") == ()
    assert vision.rank([picture], "Pick.") == (0,)
    assert strata.requests == []


# --- errors ---------------------------------------------------------------------------------


def test_a_refused_request_is_not_ready_with_the_servers_words_and_is_not_retried(
    strata: PlayedStrata, picture: Path
) -> None:
    body = json.dumps({"error": {"message": "Unknown model nope"}}).encode()
    strata.replies = [(404, body)]

    with pytest.raises(ToolNotReadyError) as refused:
        check(model_at(strata.url), picture, "Boat?")

    assert "HTTP 404" in str(refused.value)
    assert "Unknown model nope" in str(refused.value)
    assert "vision model options" in refused.value.fix_hint
    assert len(strata.requests) == 1


def test_the_servers_words_are_shortened(strata: PlayedStrata, picture: Path) -> None:
    strata.replies = [(400, b"x" * 500)]

    with pytest.raises(ToolNotReadyError) as refused:
        check(model_at(strata.url), picture, "Boat?")

    assert "x" * 200 in str(refused.value)
    assert "x" * 201 not in str(refused.value)


def test_a_server_error_is_asked_once_more_and_then_a_good_reply_is_used(
    strata: PlayedStrata, picture: Path
) -> None:
    strata.replies = [(503, b""), answers(True)]

    assert check(model_at(strata.url), picture, "Boat?") == (True,)


def test_two_server_errors_are_a_temporary_error(strata: PlayedStrata, picture: Path) -> None:
    strata.replies = [(500, b""), (500, b"")]

    with pytest.raises(TemporaryError):
        check(model_at(strata.url), picture, "Boat?")
    assert len(strata.requests) == 2


def test_a_timeout_is_a_temporary_error(picture: Path) -> None:
    with socket.create_server(("127.0.0.1", 0)) as silent:  # accepts the call, never answers
        url = f"http://127.0.0.1:{silent.getsockname()[1]}/v1"
        with pytest.raises(TemporaryError):
            check(model_at(url, timeout_seconds=0.3), picture, "Boat?")


def test_a_timeout_wrapped_by_the_web_client_is_a_temporary_error(
    picture: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """While sending, the web client wraps a timeout in URLError; it is still a timeout."""

    def time_out(*args: object, **kwargs: object) -> None:
        raise urllib.error.URLError(TimeoutError("timed out"))

    monkeypatch.setattr(urllib.request, "urlopen", time_out)

    with pytest.raises(TemporaryError):
        check(StrataVisionModel(), picture, "Boat?")


def test_a_server_that_is_not_running_is_not_ready_with_the_fix_built_from_the_options(
    picture: Path,
) -> None:
    gone = StrataVisionModel(url="http://127.0.0.1:1/v1", model="my-model")

    with pytest.raises(ToolNotReadyError) as from_ask:
        check(gone, picture, "Boat?")
    with pytest.raises(ToolNotReadyError) as from_check:
        gone.check_ready()

    assert from_ask.value.fix_hint == "open Strata and load my-model"
    assert from_check.value.fix_hint == "open Strata and load my-model"


@contextlib.contextmanager
def serve_once(action: Callable[[socket.socket], None]) -> Iterator[str]:
    """A bare socket server for one call: `action` gets the connection once a request is in."""
    with socket.create_server(("127.0.0.1", 0)) as server:
        server.settimeout(5)

        def handle_one_call() -> None:
            connection, _ = server.accept()
            with connection:
                connection.recv(65536)
                action(connection)

        thread = Thread(target=handle_one_call, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.getsockname()[1]}/v1"
        finally:
            thread.join()


def send_binary(connection: socket.socket) -> None:
    connection.sendall(b"\x00\x00\x12\x04\x00\x00\x00\x00\x00 not http\r\n")


def close_without_reply(connection: socket.socket) -> None:
    """The request was read; closing the connection is the whole answer."""


def test_a_server_that_does_not_speak_http_is_not_ready() -> None:
    with serve_once(send_binary) as url, pytest.raises(ToolNotReadyError):
        StrataVisionModel(url=url).check_ready()


def test_a_question_to_a_server_that_does_not_speak_http_is_not_ready(picture: Path) -> None:
    with serve_once(send_binary) as url, pytest.raises(ToolNotReadyError):
        check(StrataVisionModel(url=url), picture, "Boat?")


def test_a_connection_dropped_mid_call_is_a_temporary_error(picture: Path) -> None:
    with serve_once(close_without_reply) as url, pytest.raises(TemporaryError):
        check(StrataVisionModel(url=url), picture, "Boat?")


# --- readiness ------------------------------------------------------------------------------


def test_readiness_passes_when_the_model_is_loaded(strata: PlayedStrata) -> None:
    model_at(strata.url).check_ready()


def test_readiness_finds_the_model_by_an_alias(strata: PlayedStrata) -> None:
    strata.models = models_reply(
        {"id": "long-id", "status": {"value": "loaded"}, "meta": {"aliases": ["short"]}}
    )

    model_at(strata.url, model="short").check_ready()


@pytest.mark.parametrize("status", ["unloaded", "loading"])
def test_readiness_passes_when_the_model_is_listed_but_not_loaded(
    strata: PlayedStrata, status: str
) -> None:
    """Decision 85: Strata's idle unload is expected; it loads the model on the next question."""
    strata.models = models_reply({**LOADED, "status": {"value": status}})

    model_at(strata.url).check_ready()


def test_readiness_names_the_fix_when_the_model_is_not_listed(strata: PlayedStrata) -> None:
    strata.models = models_reply({**LOADED, "id": "other", "meta": {"aliases": []}})

    with pytest.raises(ToolNotReadyError) as raised:
        model_at(strata.url).check_ready()

    assert "does not list the model inkling-2-mini-sq-10" in str(raised.value)
    assert raised.value.fix_hint == "open Strata and load inkling-2-mini-sq-10"


def test_readiness_refuses_a_list_in_another_shape(strata: PlayedStrata) -> None:
    strata.models = b'{"models": []}'

    with pytest.raises(ToolNotReadyError, match="did not list its models"):
        model_at(strata.url).check_ready()


def test_readiness_refuses_a_list_that_is_not_valid_text(strata: PlayedStrata) -> None:
    strata.models = b"\xff\xfe not text"

    with pytest.raises(ToolNotReadyError, match="did not list its models"):
        model_at(strata.url).check_ready()


# --- release and options --------------------------------------------------------------------


UNLOADED = {"id": "inkling-2-mini-sq-10", "status": {"value": "unloaded"}, "meta": {"aliases": []}}


def used_for_one_question(strata: PlayedStrata, picture: Path, **options: Any) -> StrataVisionModel:
    """A vision model that has asked one question, so its release has something to wait for."""
    strata.replies.append(answers(True))
    vision = model_at(strata.url, **options)
    check(vision, picture, "Is it red?")
    return vision


def test_b97_release_waits_until_strata_says_the_model_is_unloaded(
    strata: PlayedStrata, picture: Path
) -> None:
    vision = used_for_one_question(strata, picture, release_check_seconds=0.01)
    strata.next_models = [models_reply(LOADED), models_reply(LOADED), models_reply(UNLOADED)]

    vision.release()

    assert strata.model_reads == 3


def test_b97_release_gives_up_after_the_limit_and_raises_nothing(
    strata: PlayedStrata, picture: Path
) -> None:
    vision = used_for_one_question(
        strata, picture, release_wait_seconds=0.05, release_check_seconds=0.01
    )

    vision.release()  # the model stays loaded: it must still return

    assert 2 <= strata.model_reads <= 10  # it kept looking until the limit


def test_b97_release_does_not_wait_when_this_run_asked_nothing(strata: PlayedStrata) -> None:
    """An unchanged rerun asks nothing, so it does not wait; no private unload is used."""
    vision = model_at(strata.url)

    vision.release()
    vision.release()

    assert strata.model_reads == 0
    assert strata.requests == []


def test_b97_a_second_release_after_a_wait_does_not_look_again(
    strata: PlayedStrata, picture: Path
) -> None:
    vision = used_for_one_question(strata, picture, release_check_seconds=0.01)
    strata.next_models = [models_reply(UNLOADED)]

    vision.release()
    vision.release()

    assert strata.model_reads == 1


def test_b97_release_returns_quietly_when_strata_is_gone(
    strata: PlayedStrata, picture: Path
) -> None:
    vision = used_for_one_question(
        strata, picture, release_wait_seconds=0.05, release_check_seconds=0.01
    )
    strata.stop()

    vision.release()  # the test passes when nothing is raised


BAD_MODEL_LISTS = [
    b'{"models": []}',
    b'{"data": null}',
    b'{"data": 5}',
    b"[]",
    b"this is not json",
    b"\xff\xfe not text",
    b'{"data": [{"id": "inkling-2-mini-sq-10"}]}',
    b'{"data": [{"id": "inkling-2-mini-sq-10", "status": "loaded"}]}',
]


@pytest.mark.parametrize("bad_list", BAD_MODEL_LISTS)
def test_b97_release_returns_quietly_on_a_list_in_another_shape(
    strata: PlayedStrata, picture: Path, bad_list: bytes
) -> None:
    vision = used_for_one_question(
        strata, picture, release_wait_seconds=0.05, release_check_seconds=0.01
    )
    strata.models = bad_list

    vision.release()

    assert strata.model_reads == 1


def test_b97_a_model_missing_from_the_list_counts_as_not_loaded(
    strata: PlayedStrata, picture: Path
) -> None:
    vision = used_for_one_question(
        strata, picture, release_wait_seconds=0.05, release_check_seconds=0.01
    )
    strata.models = models_reply()

    vision.release()

    assert strata.model_reads == 1


@pytest.mark.parametrize(
    "option",
    [
        {"url": "localhost"},
        {"url": " "},
        {"model": ""},
        {"check_effort": "extreme"},
        {"fact_effort": True},
        {"check_max_tokens": 0},
        {"fact_max_tokens": 1.5},
        {"picture_size": True},
        {"picture_size": 0},
        {"timeout_seconds": 0},
        {"timeout_seconds": True},
        {"ready_timeout_seconds": -1},
        {"release_wait_seconds": -1},
        {"release_wait_seconds": True},
        {"release_check_seconds": 0},
    ],
)
def test_a_wrong_option_value_is_refused(option: dict[str, Any]) -> None:
    with pytest.raises(ValueError, match=next(iter(option))):
        StrataVisionModel(**option)


# --- the real app (run with --real) -------------------------------------------------------


@pytest.mark.real
def test_real_strata_reads_the_picture_and_says_yes_and_no_correctly() -> None:
    """A broken reply reader gives all-no or None, never a True, so this proves it reads."""
    cherries = Path(__file__).parents[3] / "videos" / "demo" / "input" / "cherries.png"

    answers = StrataVisionModel().answer_yes_no(
        cherries,
        ["Are there red coffee cherries?", "Is there a cat?"],
        "Answer each question about the picture truthfully.",
        "coffee cherries on a branch",
        QuestionKind.FACT,
    )

    assert answers == (True, False)
