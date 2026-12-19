"""The OpenAI painter against a played OpenAI (tests/openai_server.py).

No test here calls the real API: it costs money (owner rule). The real tests are in the
contract file and run only when the owner asks (`--real --paid`).
"""

import socket
import threading
import time
import traceback
import urllib.error
import urllib.request
from collections.abc import Callable
from pathlib import Path

import pytest
from openai_server import KEY, PNG, PlayedOpenAi, Reply, error_reply, picture_reply

from reelfactory.adapters.openai import OpenAiImageGenerator
from reelfactory.domain.errors import TemporaryError, ToolNotReadyError


def painter_at(
    server: PlayedOpenAi,
    waits: list[float] | None = None,
    model: str = "gpt-image-2.6-flare",
    quality: str = "medium",
    width: int = 1088,
    height: int = 1920,
    wait_seconds: float = 20,
) -> OpenAiImageGenerator:
    """A painter on the played server; its waits are recorded, never slept."""
    sleeps = [] if waits is None else waits
    return OpenAiImageGenerator(
        api_key=KEY,
        url=server.url,
        model=model,
        quality=quality,
        width=width,
        height=height,
        wait_seconds=wait_seconds,
        sleep=sleeps.append,
    )


def paint(painter: OpenAiImageGenerator, tmp_path: Path) -> bool:
    return painter.generate("a red boat", "flat colours", tmp_path / "pictures" / "a.png")


def nothing_left_in(tmp_path: Path) -> bool:
    return not any(path.is_file() for path in tmp_path.rglob("*"))


# ---- the request ---------------------------------------------------------------------------


def test_the_request_has_the_profiles_model_size_quality_and_the_joined_prompt(
    openai: PlayedOpenAi, tmp_path: Path
) -> None:
    painter = painter_at(openai, model="gpt-x", quality="high", width=640, height=1024)

    assert paint(painter, tmp_path) is True

    sent = openai.requests[0]
    assert (sent.method, sent.path) == ("POST", "/v1/images/generations")
    assert sent.body == {
        "model": "gpt-x",
        "prompt": "flat colours a red boat",
        "size": "640x1024",
        "quality": "high",
        "output_format": "png",
        "n": 1,
    }
    assert sent.headers["authorization"] == f"Bearer {KEY}"


def test_b10_the_size_in_the_request_is_the_profiles_and_the_default_is_1088_by_1920(
    openai: PlayedOpenAi, tmp_path: Path
) -> None:
    paint(painter_at(openai), tmp_path)
    paint(painter_at(openai, width=1536, height=1024), tmp_path)

    assert [request.body["size"] for request in openai.requests] == ["1088x1920", "1536x1024"]


def test_an_empty_style_prompt_leaves_only_the_description(
    openai: PlayedOpenAi, tmp_path: Path
) -> None:
    painter_at(openai).generate("a red boat", "", tmp_path / "a.png")

    assert openai.requests[0].body["prompt"] == "a red boat"


def test_the_pictures_bytes_are_written_as_they_come_and_the_folder_is_made(
    openai: PlayedOpenAi, tmp_path: Path
) -> None:
    assert paint(painter_at(openai), tmp_path) is True

    assert (tmp_path / "pictures" / "a.png").read_bytes() == PNG
    assert [path.name for path in (tmp_path / "pictures").iterdir()] == ["a.png"]


# ---- weak results: False, and no file -------------------------------------------------------


@pytest.mark.parametrize("code", ["moderation_blocked", "content_policy_violation"])
def test_a_prompt_the_safety_check_blocks_is_a_weak_result_without_a_retry(
    openai: PlayedOpenAi, tmp_path: Path, code: str
) -> None:
    openai.reply(error_reply(400, code, "blocked by the safety system"))
    waits: list[float] = []

    assert paint(painter_at(openai, waits), tmp_path) is False

    assert len(openai.requests) == 1
    assert waits == []
    assert nothing_left_in(tmp_path)


@pytest.mark.parametrize(
    "reply",
    [
        Reply(200, b"<html>not json</html>"),
        Reply(200, b'{"data": []}'),
        Reply(200, b'{"data": [{"url": "https://example.com/a.png"}]}'),
        Reply(200, b'{"data": [{"b64_json": "%%% not base64 %%%"}]}'),
        picture_reply(b"GIF89a this is not a png"),
        picture_reply(b""),
    ],
    ids=["not-json", "no-data", "no-picture", "bad-base64", "not-a-png", "empty"],
)
def test_an_answer_without_a_png_is_a_weak_result_and_writes_no_file(
    openai: PlayedOpenAi, tmp_path: Path, reply: Reply
) -> None:
    openai.reply(reply)

    assert paint(painter_at(openai), tmp_path) is False

    assert len(openai.requests) == 1  # a billed answer is never asked for twice
    assert nothing_left_in(tmp_path)


def test_a_failed_write_leaves_no_half_picture(openai: PlayedOpenAi, tmp_path: Path) -> None:
    blocked = tmp_path / "a.png"
    blocked.mkdir()  # the target is a folder, so the final rename fails

    with pytest.raises(IsADirectoryError):
        painter_at(openai).generate("a boat", "style", blocked)

    assert not (tmp_path / "a.png.part").exists()


# ---- stops ---------------------------------------------------------------------------------


def test_a_missing_key_stops_before_any_request(openai: PlayedOpenAi, tmp_path: Path) -> None:
    painter = OpenAiImageGenerator(api_key=None, url=openai.url)

    with pytest.raises(ToolNotReadyError, match="OPENAI_API_KEY") as raised:
        paint(painter, tmp_path)

    assert ".env" in raised.value.fix_hint
    assert openai.requests == []


def test_a_refused_key_stops_with_a_fix_and_never_prints_the_key(
    openai: PlayedOpenAi, tmp_path: Path
) -> None:
    openai.reply(error_reply(401, "invalid_api_key", f"Incorrect API key provided: {KEY}"))

    with pytest.raises(ToolNotReadyError) as raised:
        paint(painter_at(openai), tmp_path)

    assert "OPENAI_API_KEY" in raised.value.fix_hint
    assert KEY not in str(raised.value) + raised.value.fix_hint


@pytest.mark.parametrize(
    ("code", "kind"),
    [
        ("insufficient_quota", "insufficient_quota"),
        ("billing_hard_limit_reached", "invalid_request_error"),
        ("credit_balance_exhausted", "insufficient_quota"),
        ("project_spend_limit_exceeded", "insufficient_quota"),
        (None, "insufficient_quota"),
    ],
)
@pytest.mark.parametrize("status", [429, 400])
def test_used_up_credit_is_a_stop_not_a_wait(
    openai: PlayedOpenAi, tmp_path: Path, code: str | None, kind: str, status: int
) -> None:
    openai.reply(error_reply(status, code, "You exceeded your current quota", kind))
    waits: list[float] = []

    with pytest.raises(ToolNotReadyError, match="exceeded your current quota") as raised:
        paint(painter_at(openai, waits), tmp_path)

    assert "credit" in raised.value.fix_hint
    assert len(openai.requests) == 1
    assert waits == []


@pytest.mark.parametrize("status", [400, 404, 422])
def test_a_refused_request_is_a_stop_with_the_options_to_check(
    openai: PlayedOpenAi, tmp_path: Path, status: int
) -> None:
    openai.reply(error_reply(status, "invalid_value", "Invalid size"))

    with pytest.raises(ToolNotReadyError, match=f"status {status}.*Invalid size") as raised:
        paint(painter_at(openai), tmp_path)

    assert "settings.toml" in raised.value.fix_hint
    assert len(openai.requests) == 1


def test_a_forbidden_request_is_a_stop(openai: PlayedOpenAi, tmp_path: Path) -> None:
    openai.reply(error_reply(403, None, "Country not supported"))

    with pytest.raises(ToolNotReadyError, match="403"):
        paint(painter_at(openai), tmp_path)


def test_an_error_body_that_is_not_json_is_still_reported(
    openai: PlayedOpenAi, tmp_path: Path
) -> None:
    openai.reply(Reply(400, b"gateway says no"))

    with pytest.raises(ToolNotReadyError, match="gateway says no"):
        paint(painter_at(openai), tmp_path)


def test_a_server_that_is_not_there_is_a_stop_with_a_connection_hint(tmp_path: Path) -> None:
    painter = OpenAiImageGenerator(api_key=KEY, url="http://127.0.0.1:1", sleep=lambda _: None)

    with pytest.raises(ToolNotReadyError, match="cannot be reached") as raised:
        paint(painter, tmp_path)

    assert "internet" in raised.value.fix_hint
    assert KEY not in str(raised.value)


# ---- temporary: retried, then handed to the manager ---------------------------------------


def test_a_rate_limit_is_tried_again_and_then_the_picture_is_written(
    openai: PlayedOpenAi, tmp_path: Path
) -> None:
    openai.reply(error_reply(429, "rate_limit_exceeded", "slow", "requests"), picture_reply())
    waits: list[float] = []

    assert paint(painter_at(openai, waits, wait_seconds=7), tmp_path) is True

    assert len(openai.requests) == 2
    assert waits == [7]


def test_a_server_error_that_never_ends_is_a_temporary_error_after_all_the_tries(
    openai: PlayedOpenAi, tmp_path: Path
) -> None:
    openai.reply(Reply(503, b"{}", {"Retry-After": "30"}))
    waits: list[float] = []

    with pytest.raises(TemporaryError, match=r"status 503\) after 3 tries") as raised:
        paint(painter_at(openai, waits), tmp_path)

    assert len(openai.requests) == 3
    assert len(waits) == 2  # no wait after the last try
    assert raised.value.retry_at is not None
    assert nothing_left_in(tmp_path)


def test_a_timeout_is_a_temporary_error_at_once_because_it_may_have_been_billed(
    tmp_path: Path,
) -> None:
    with socket.socket() as silent:  # takes the connection and never answers
        silent.bind(("127.0.0.1", 0))
        silent.listen(1)
        url = f"http://127.0.0.1:{silent.getsockname()[1]}"
        painter = OpenAiImageGenerator(
            api_key=KEY, url=url, timeout_seconds=0.2, sleep=lambda _: None
        )

        with pytest.raises(TemporaryError, match=r"did not answer in 0\.2 seconds"):
            paint(painter, tmp_path)


def test_a_dropped_connection_is_a_temporary_error_not_a_raw_exception(
    tmp_path: Path,
) -> None:
    with socket.socket() as hangs_up:
        hangs_up.bind(("127.0.0.1", 0))
        hangs_up.listen(1)
        url = f"http://127.0.0.1:{hangs_up.getsockname()[1]}"
        painter = OpenAiImageGenerator(api_key=KEY, url=url, timeout_seconds=2)

        def close_the_first_connection() -> None:
            connection, _ = hangs_up.accept()
            connection.recv(65536)  # read the request, then hang up while it waits for the answer
            connection.close()

        thread = threading.Thread(target=close_the_first_connection)
        thread.start()

        with pytest.raises(TemporaryError, match="dropped the connection"):
            paint(painter, tmp_path)
        thread.join()


def raise_url_error(reason: OSError) -> Callable[..., object]:
    def urlopen(*_args: object, **_kwargs: object) -> object:
        raise urllib.error.URLError(reason)

    return urlopen


@pytest.mark.parametrize(
    "reason",
    [ConnectionResetError(), BrokenPipeError(), ConnectionAbortedError()],
    ids=["reset", "broken-pipe", "aborted"],
)
def test_a_drop_while_sending_is_a_temporary_error(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, reason: OSError
) -> None:
    monkeypatch.setattr(urllib.request, "urlopen", raise_url_error(reason))
    painter = OpenAiImageGenerator(api_key=KEY, url="http://127.0.0.1:9")

    with pytest.raises(TemporaryError, match="dropped the connection"):
        paint(painter, tmp_path)


def test_a_refused_connection_is_still_cannot_be_reached(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(urllib.request, "urlopen", raise_url_error(ConnectionRefusedError()))
    painter = OpenAiImageGenerator(api_key=KEY, url="http://127.0.0.1:9")

    with pytest.raises(ToolNotReadyError, match="cannot be reached"):
        paint(painter, tmp_path)


# ---- a key that cannot be sent is refused without showing it ----------------------------------


@pytest.mark.parametrize(
    "bad_key",
    ["sk-secret-abc123\n", "sk-secret \u201cabc123\u201d", "sk-secret abc123"],
    ids=["newline", "curly-quote", "space"],
)
def test_a_key_that_cannot_be_sent_is_refused_and_never_shown(
    openai: PlayedOpenAi, tmp_path: Path, bad_key: str
) -> None:
    painter = OpenAiImageGenerator(api_key=bad_key, url=openai.url)

    for action in (lambda: paint(painter, tmp_path), painter.check_ready):
        with pytest.raises(ToolNotReadyError) as raised:
            action()
        shown = str(raised.value) + raised.value.fix_hint
        shown += "".join(traceback.format_exception(raised.value))
        assert "secret" not in shown
        assert "OPENAI_API_KEY" in raised.value.fix_hint
    assert openai.requests == []


# ---- an error answer that stalls or is cut off ---------------------------------------------


def serve_a_broken_error_once(listener: socket.socket, cut_off: bool) -> threading.Thread:
    """Answer one request with a 503 whose body never finishes: it stalls or is cut off."""

    def serve() -> None:
        connection, _ = listener.accept()
        with connection:
            connection.recv(65536)
            connection.sendall(
                b"HTTP/1.1 503 Service Unavailable\r\nContent-Length: 100\r\n\r\nshort"
            )
            if not cut_off:
                time.sleep(1)  # stalls past the painter's timeout

    thread = threading.Thread(target=serve)
    thread.start()
    return thread


@pytest.mark.parametrize(("cut_off", "text"), [(False, "did not answer"), (True, "dropped")])
def test_an_error_answer_that_stalls_or_is_cut_off_is_a_temporary_error(
    tmp_path: Path, cut_off: bool, text: str
) -> None:
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        url = f"http://127.0.0.1:{listener.getsockname()[1]}"
        painter = OpenAiImageGenerator(api_key=KEY, url=url, timeout_seconds=0.3)
        thread = serve_a_broken_error_once(listener, cut_off)

        with pytest.raises(TemporaryError, match=text):
            paint(painter, tmp_path)
        thread.join()


# ---- readiness (B48: asks the model, costs nothing) ---------------------------------------


def test_b95_readiness_asks_for_the_model_and_nothing_else(openai: PlayedOpenAi) -> None:
    painter_at(openai, model="gpt-x").check_ready()

    assert [(request.method, request.path) for request in openai.requests] == [
        ("GET", "/v1/models/gpt-x")
    ]
    assert openai.requests[0].headers["authorization"] == f"Bearer {KEY}"


def test_b95_readiness_without_a_key_names_the_key_and_the_env_file() -> None:
    painter = OpenAiImageGenerator(api_key=None)

    with pytest.raises(ToolNotReadyError, match="OPENAI_API_KEY") as raised:
        painter.check_ready()

    assert ".env" in raised.value.fix_hint


def test_b95_readiness_with_an_unknown_model_names_the_option(openai: PlayedOpenAi) -> None:
    openai.reply(error_reply(404, "model_not_found", "no such model"))

    with pytest.raises(ToolNotReadyError, match=r"no model 'gpt-image-2\.6-flare'"):
        painter_at(openai).check_ready()


def test_b95_readiness_with_a_refused_key_never_prints_the_key(openai: PlayedOpenAi) -> None:
    openai.reply(error_reply(401, "invalid_api_key", f"Incorrect API key: {KEY}"))

    with pytest.raises(ToolNotReadyError) as raised:
        painter_at(openai).check_ready()

    assert KEY not in str(raised.value) + raised.value.fix_hint


def test_b95_readiness_when_openai_cannot_be_reached_is_not_ready_with_a_hint() -> None:
    painter = OpenAiImageGenerator(api_key=KEY, url="http://127.0.0.1:1")

    with pytest.raises(ToolNotReadyError, match="cannot be reached"):
        painter.check_ready()


def test_b95_readiness_turns_a_timeout_into_not_ready(tmp_path: Path) -> None:
    with socket.socket() as silent:
        silent.bind(("127.0.0.1", 0))
        silent.listen(1)
        url = f"http://127.0.0.1:{silent.getsockname()[1]}"
        painter = OpenAiImageGenerator(api_key=KEY, url=url, ready_timeout_seconds=0.2)

        with pytest.raises(ToolNotReadyError, match="did not answer"):
            painter.check_ready()


@pytest.mark.parametrize("status", [429, 503])
def test_b95_readiness_when_openai_is_busy_says_try_again_later(
    openai: PlayedOpenAi, status: int
) -> None:
    openai.reply(error_reply(status, "rate_limit_exceeded", "slow down", "requests"))

    with pytest.raises(ToolNotReadyError, match="busy") as raised:
        painter_at(openai).check_ready()

    assert "try again later" in raised.value.fix_hint
    assert "settings.toml" not in raised.value.fix_hint


def test_b95_readiness_with_used_up_credit_says_add_credit(openai: PlayedOpenAi) -> None:
    openai.reply(error_reply(400, "billing_hard_limit_reached", "limit"))

    with pytest.raises(ToolNotReadyError) as raised:
        painter_at(openai).check_ready()

    assert "credit" in raised.value.fix_hint


def test_release_does_nothing_and_is_safe_twice(openai: PlayedOpenAi) -> None:
    painter = painter_at(openai)
    painter.release()
    painter.release()


# ---- options are checked when built --------------------------------------------------------


@pytest.mark.parametrize(
    ("build", "message"),
    [
        (lambda: OpenAiImageGenerator(width=1000), "'width' must be a multiple of 16"),
        (lambda: OpenAiImageGenerator(height=3856), "'height' must be at most 3840"),
        (lambda: OpenAiImageGenerator(width=512, height=1600), "ratio must be at most 3:1"),
        (lambda: OpenAiImageGenerator(width=512, height=1024), "655,360 to 8,294,400 pixels"),
        (lambda: OpenAiImageGenerator(width=3840, height=3840), "655,360 to 8,294,400 pixels"),
        (lambda: OpenAiImageGenerator(width=0), "'width' must be a whole number"),
        (lambda: OpenAiImageGenerator(height=True), "'height' must be a whole number"),
        (lambda: OpenAiImageGenerator(quality="ultra"), "'quality' must be one of: low, medium"),
        (lambda: OpenAiImageGenerator(model=" "), "'model' must be text"),
        (lambda: OpenAiImageGenerator(url="ftp://x"), "'url' must start with http"),
        (lambda: OpenAiImageGenerator(tries=0), "'tries' must be a whole number"),
        (lambda: OpenAiImageGenerator(wait_seconds=-1), "'wait_seconds' must be a number, 0 or"),
        (lambda: OpenAiImageGenerator(timeout_seconds=0), "'timeout_seconds' must be a number"),
        (
            lambda: OpenAiImageGenerator(ready_timeout_seconds=True),
            "'ready_timeout_seconds' must be a number above zero",
        ),
    ],
)
def test_a_wrong_option_is_refused_when_built(
    build: Callable[[], OpenAiImageGenerator], message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        build()


def test_the_largest_and_smallest_sizes_openai_takes_are_accepted() -> None:
    OpenAiImageGenerator(width=3840, height=2160)
    OpenAiImageGenerator(width=640, height=1024)
    OpenAiImageGenerator(width=1920, height=640)  # exactly 3:1
