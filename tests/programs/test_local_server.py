"""The shared start-and-stop of a local program (decision 148), with a tiny played server.

The played program is a short Python script started with `sys.executable`. Every test stops
its server at the end, so a failing test leaves no process behind.
"""

import os
import socket
import sys
import tempfile
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

from reelfactory.programs import local_server
from reelfactory.programs.local_server import (
    CannotStartError,
    DidNotAnswerError,
    LocalServer,
    find_free_port,
)

PLAYED_PROGRAM = """
import signal, sys, time
from http.server import BaseHTTPRequestHandler, HTTPServer

mode, port, pid_file = sys.argv[1], int(sys.argv[2]), sys.argv[3]
open(pid_file, "w").write(str(__import__("os").getpid()))
for number in range(20):
    print(f"log line {number}", flush=True)
if mode == "exit":
    sys.exit(3)
if mode == "silent":
    time.sleep(60)
if mode == "mute":  # takes the connection, never answers it
    import socket
    mute = socket.socket()
    mute.bind(("127.0.0.1", port))
    mute.listen()
    connection, _ = mute.accept()
    time.sleep(60)
if mode == "stubborn":
    signal.signal(signal.SIGTERM, signal.SIG_IGN)


class Answer(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"up")

    def log_message(self, *arguments):
        pass


HTTPServer(("127.0.0.1", port), Answer).serve_forever()
"""


def is_running(process_id: int) -> bool:
    """True while a process with this id exists (signal 0 only asks)."""
    try:
        os.kill(process_id, 0)
    except ProcessLookupError:
        return False
    return True


@pytest.fixture
def temp_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Where the temporary folders go: empty again means nothing is left."""
    root = tmp_path / "temporary"
    root.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(root))
    return root


class Played:
    """One server under test, with the way to start the played program in a mode."""

    def __init__(self, server: LocalServer, tmp_path: Path) -> None:
        self.server = server
        self.pid_file = tmp_path / "pid.txt"
        self.port = find_free_port()

    def start(self, mode: str) -> None:
        self.server.make_folder()
        command = [sys.executable, "-c", PLAYED_PROGRAM, mode, str(self.port), str(self.pid_file)]
        self.server.start(command, Path.cwd(), {}, f"http://127.0.0.1:{self.port}/")

    def pid(self) -> int:
        return int(self.pid_file.read_text())


@pytest.fixture
def make_played(tmp_path: Path, temp_root: Path) -> Iterator[Callable[[float], Played]]:
    """Make played servers with a start time limit; every one is stopped at the end."""
    made: list[Played] = []

    def make(start_timeout_seconds: float = 20.0) -> Played:
        server = LocalServer(
            "reelfactory-test-", "played.log", start_timeout_seconds, lambda _seconds: None
        )
        played = Played(server, tmp_path)
        made.append(played)
        return played

    yield make
    for played in made:
        played.server.stop()


def test_a_started_program_answers_runs_and_a_stop_leaves_nothing(
    make_played: Callable[..., Played], temp_root: Path
) -> None:
    played = make_played()
    assert not played.server.is_running()

    played.start("serve")

    assert played.server.is_running()
    assert is_running(played.pid())
    assert len(list(temp_root.iterdir())) == 1
    played.server.stop()
    assert not played.server.is_running()
    assert not is_running(played.pid())
    assert list(temp_root.iterdir()) == []


def test_the_temporary_folder_has_the_given_prefix_and_holds_the_log(
    make_played: Callable[..., Played], temp_root: Path
) -> None:
    played = make_played()

    played.start("serve")

    folder = played.server.folder
    assert folder is not None
    assert folder.name.startswith("reelfactory-test-")
    assert "log line 19" in (folder / "played.log").read_text()


def test_the_log_end_is_the_last_lines(make_played: Callable[..., Played]) -> None:
    played = make_played()
    played.start("serve")

    assert played.server.log_end(3) == "log line 17\nlog line 18\nlog line 19"
    played.server.stop()
    assert played.server.log_end(3) == ""


def test_a_program_that_ends_before_it_answers_fails_with_its_log_and_leaves_nothing(
    make_played: Callable[..., Played], temp_root: Path
) -> None:
    played = make_played()

    with pytest.raises(DidNotAnswerError) as raised:
        played.start("exit")

    assert raised.value.reason == "ended before it answered"
    assert raised.value.log_end.splitlines()[-1] == "log line 19"
    assert len(raised.value.log_end.splitlines()) == local_server.LOG_LINES_IN_AN_ERROR
    assert not played.server.is_running()
    assert list(temp_root.iterdir()) == []


def test_a_command_that_cannot_be_started_fails_and_leaves_nothing(
    tmp_path: Path, make_played: Callable[..., Played], temp_root: Path
) -> None:
    played = make_played()
    played.server.make_folder()

    with pytest.raises(CannotStartError) as raised:
        played.server.start(
            [str(tmp_path / "no-such-program")], tmp_path, {}, "http://127.0.0.1:1/"
        )

    assert "no-such-program" in raised.value.reason
    assert not played.server.is_running()
    assert list(temp_root.iterdir()) == []


def test_a_program_that_never_answers_times_out_and_leaves_nothing(
    make_played: Callable[..., Played], temp_root: Path
) -> None:
    played = make_played(start_timeout_seconds=0.5)

    with pytest.raises(DidNotAnswerError) as raised:
        played.start("silent")

    assert raised.value.reason == "did not answer in 0.5 seconds"
    assert not is_running(played.pid())
    assert list(temp_root.iterdir()) == []


def test_a_program_that_takes_the_connection_but_never_answers_times_out(
    make_played: Callable[..., Played], temp_root: Path
) -> None:
    played = make_played(start_timeout_seconds=0.5)

    with pytest.raises(DidNotAnswerError) as raised:
        played.start("mute")

    assert raised.value.reason == "did not answer in 0.5 seconds"
    assert not is_running(played.pid())
    assert list(temp_root.iterdir()) == []


def test_making_a_folder_twice_leaves_only_one_folder(
    make_played: Callable[..., Played], temp_root: Path
) -> None:
    played = make_played()

    first = played.server.make_folder()
    second = played.server.make_folder()

    assert first != second
    assert list(temp_root.iterdir()) == [second]


def test_a_start_without_a_folder_is_a_mistake_of_the_caller(
    make_played: Callable[..., Played], temp_root: Path
) -> None:
    played = make_played()

    with pytest.raises(RuntimeError, match="make_folder"):
        played.server.start(["no-program"], Path.cwd(), {}, "http://127.0.0.1:1/")

    assert list(temp_root.iterdir()) == []


def test_stop_twice_and_before_a_start_raise_nothing(
    make_played: Callable[..., Played], temp_root: Path
) -> None:
    played = make_played()

    played.server.stop()
    played.start("serve")
    played.server.stop()
    played.server.stop()

    assert not is_running(played.pid())
    assert list(temp_root.iterdir()) == []


def test_a_start_after_a_stop_works_with_a_new_folder(
    make_played: Callable[..., Played], temp_root: Path
) -> None:
    played = make_played()
    played.start("serve")
    first_pid = played.pid()
    played.server.stop()

    played.start("serve")

    assert played.server.is_running()
    assert not is_running(first_pid)
    assert played.pid() != first_pid
    played.server.stop()
    assert list(temp_root.iterdir()) == []


def test_stop_kills_a_program_that_ignores_the_request_to_end(
    make_played: Callable[..., Played], temp_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(local_server, "STOP_WAIT_SECONDS", 0.3)
    played = make_played()
    played.start("stubborn")

    played.server.stop()

    assert not is_running(played.pid())
    assert list(temp_root.iterdir()) == []


def test_a_found_port_can_be_bound_at_once() -> None:
    port = find_free_port()

    with socket.socket() as probe:
        probe.bind(("127.0.0.1", port))
