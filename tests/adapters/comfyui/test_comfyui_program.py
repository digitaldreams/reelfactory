"""The ComfyUI program against a stand-in folder: start it, use it, stop it (T18.3).

Every test leaves no process behind: the fixture stops each program at its end, also when the
test fails. The time limits that are the point of a test are small real ones, measured with a
monotonic clock.
"""

import json
import os
import tempfile
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from comfyui_folder import (
    MODEL,
    TEXT_ENCODER,
    VAE,
    PlayedComfyUi,
    is_running,
    played_comfyui,
)

from reelfactory.adapters.comfyui import program as program_module
from reelfactory.adapters.comfyui import web as web_module
from reelfactory.adapters.comfyui.program import ComfyUiProgram
from reelfactory.domain.errors import ToolNotReadyError

WORKFLOW: dict[str, object] = {"save": {"class_type": "SaveImage", "inputs": {}}}


def a_short_wait(_: float) -> None:
    time.sleep(0.01)


@pytest.fixture
def temp_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """The folder where the program's temporary folders go: empty again means nothing is left."""
    root = tmp_path / "temporary"
    root.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(root))
    return root


@pytest.fixture
def make_program(temp_root: Path) -> Iterator[Callable[..., ComfyUiProgram]]:
    """Make programs for a played folder; every one is stopped at the end of the test."""
    made: list[ComfyUiProgram] = []

    def make(
        played: PlayedComfyUi,
        start_timeout: float = 10,
        sleep: Callable[[float], None] = a_short_wait,
    ) -> ComfyUiProgram:
        program = ComfyUiProgram(
            folder=str(played.folder),
            models_folder=str(played.models_folder),
            model=MODEL,
            text_encoder=TEXT_ENCODER,
            vae=VAE,
            start_timeout_seconds=start_timeout,
            sleep=sleep,
        )
        made.append(program)
        return program

    yield make
    for program in made:
        program.stop()


def pid_of(played: PlayedComfyUi) -> int:
    return played.process_id()


def argument_after(played: PlayedComfyUi, name: str) -> str:
    arguments = played.arguments()
    return arguments[arguments.index(name) + 1]


def temp_folder_of(played: PlayedComfyUi) -> Path:
    return Path(argument_after(played, "--input-directory")).parent


def test_nothing_is_left_after_stop(
    tmp_path: Path, make_program: Callable[..., ComfyUiProgram], temp_root: Path
) -> None:
    """Done when: no process and no temporary folder is left after `stop`."""
    played = played_comfyui(tmp_path)
    program = make_program(played)
    program.run(WORKFLOW, 5)
    process_id, temp = pid_of(played), temp_folder_of(played)
    assert is_running(process_id)
    assert temp.is_dir()

    program.stop()

    assert not is_running(process_id)
    assert not temp.exists()
    assert list(temp_root.iterdir()) == []


# --- check_ready --------------------------------------------------------------------------


def test_check_ready_passes_and_starts_nothing(
    tmp_path: Path, make_program: Callable[..., ComfyUiProgram], temp_root: Path
) -> None:
    played = played_comfyui(tmp_path)

    make_program(played).check_ready()

    assert not played.has_started()
    assert list(temp_root.iterdir()) == []


@pytest.mark.parametrize(
    ("missing", "option"),
    [
        ("ComfyUI/main.py", "folder"),
        ("ComfyUI/.venv/bin/python", "folder"),
        ("ComfyUI/custom_nodes/ComfyUI-GGUF", "folder"),
        (f"models/diffusion_models/{MODEL}", "model"),
        (f"models/text_encoders/{TEXT_ENCODER}", "text_encoder"),
        (f"models/vae/{VAE}", "vae"),
    ],
)
def test_check_ready_names_the_missing_part_with_its_full_path(
    tmp_path: Path, make_program: Callable[..., ComfyUiProgram], missing: str, option: str
) -> None:
    played = played_comfyui(tmp_path)
    part = tmp_path / missing
    if part.is_dir():
        part.rmdir()
    else:
        part.unlink()

    with pytest.raises(ToolNotReadyError) as raised:
        make_program(played).check_ready()

    assert str(part) in str(raised.value)
    assert "docs/setup.md section 4.1b" in raised.value.fix_hint
    assert f"'{option}'" in raised.value.fix_hint


def test_check_ready_names_the_first_missing_part_in_order(
    tmp_path: Path, make_program: Callable[..., ComfyUiProgram]
) -> None:
    played = played_comfyui(tmp_path)
    (tmp_path / "models" / "vae" / VAE).unlink()
    (tmp_path / "ComfyUI" / "main.py").unlink()

    with pytest.raises(ToolNotReadyError, match=r"main\.py"):
        make_program(played).check_ready()


def test_a_tilde_works_in_both_folders(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, temp_root: Path
) -> None:
    played_comfyui(tmp_path)
    monkeypatch.setenv("HOME", str(tmp_path))
    program = ComfyUiProgram("~/ComfyUI", "~/models", MODEL, TEXT_ENCODER, VAE, 5, a_short_wait)

    program.check_ready()


# --- start ---------------------------------------------------------------------------------


def test_the_start_command_environment_and_folders(
    tmp_path: Path, make_program: Callable[..., ComfyUiProgram]
) -> None:
    played = played_comfyui(tmp_path)
    make_program(played).run(WORKFLOW, 5)

    notes = played.notes()
    arguments = played.arguments()
    temp = temp_folder_of(played)
    assert arguments == [
        "main.py",
        "--listen", "127.0.0.1",
        "--port", argument_after(played, "--port"),
        "--offline",
        "--disable-auto-launch",
        "--use-pytorch-cross-attention",
        "--extra-model-paths-config", str(temp / "models.yaml"),
        "--input-directory", str(temp / "input"),
        "--output-directory", str(temp / "output"),
        "--temp-directory", str(temp / "temp"),
        "--user-directory", str(temp / "user"),
        "--database-url", "sqlite:///:memory:",
    ]  # fmt: skip
    assert Path(str(notes["folder"])).resolve() == played.folder.resolve()
    assert notes["environment"] == {
        "PYTORCH_MPS_HIGH_WATERMARK_RATIO": "1.0",
        "PYTORCH_MPS_LOW_WATERMARK_RATIO": "0.8",
    }
    for name in ("input", "output", "temp", "user"):
        assert (temp / name).is_dir()
    assert (temp / "comfyui.log").is_file()


def test_the_model_paths_file_is_safe_for_spaces_and_quotes(
    tmp_path: Path, make_program: Callable[..., ComfyUiProgram]
) -> None:
    odd_root = tmp_path / 'my "odd" folder'
    odd_root.mkdir()
    played = played_comfyui(odd_root)

    make_program(played).run(WORKFLOW, 5)

    text = str(played.notes()["models_yaml"])
    lines = text.splitlines()
    assert lines[0] == "reelfactory:"
    for line, key in zip(lines[1:], ("diffusion_models", "text_encoders", "vae"), strict=True):
        name, _, written = line.strip().partition(": ")
        assert name == key
        assert json.loads(written) == str(played.models_folder / key)


def test_the_program_listens_on_this_mac_only(
    tmp_path: Path, make_program: Callable[..., ComfyUiProgram]
) -> None:
    played = played_comfyui(tmp_path)
    make_program(played).run(WORKFLOW, 5)

    assert argument_after(played, "--listen") == "127.0.0.1"
    assert played.notes()["listening_on"] == ["127.0.0.1", int(argument_after(played, "--port"))]


def test_two_programs_at_once_get_two_ports(
    tmp_path: Path, make_program: Callable[..., ComfyUiProgram]
) -> None:
    first = played_comfyui(tmp_path / "one")
    second = played_comfyui(tmp_path / "two")
    make_program(first).run(WORKFLOW, 5)
    make_program(second).run(WORKFLOW, 5)

    assert argument_after(first, "--port") != argument_after(second, "--port")


def test_it_starts_only_once_for_many_pictures(
    tmp_path: Path, make_program: Callable[..., ComfyUiProgram]
) -> None:
    played = played_comfyui(tmp_path)
    program = make_program(played)
    program.run(WORKFLOW, 5)
    first_id = pid_of(played)
    program.run(WORKFLOW, 5)

    assert pid_of(played) == first_id


def test_a_start_after_stop_works(
    tmp_path: Path, make_program: Callable[..., ComfyUiProgram]
) -> None:
    played = played_comfyui(tmp_path)
    program = make_program(played)
    program.run(WORKFLOW, 5)
    first_id, first_temp = pid_of(played), temp_folder_of(played)
    program.stop()

    picture = program.run(WORKFLOW, 5)

    assert picture is not None
    assert picture.is_file()
    assert pid_of(played) != first_id
    assert temp_folder_of(played) != first_temp
    assert not first_temp.exists()


def test_a_program_that_ends_before_it_answers_is_not_ready_with_its_log(
    tmp_path: Path, make_program: Callable[..., ComfyUiProgram], temp_root: Path
) -> None:
    played = played_comfyui(tmp_path, dies_at_start=True, log_lines=20)

    with pytest.raises(ToolNotReadyError) as raised:
        make_program(played).run(WORKFLOW, 5)

    words = str(raised.value)
    assert "log line 20" in words
    assert "log line 9" in words
    assert "log line 8\n" not in words  # only the last 12 lines
    assert list(temp_root.iterdir()) == []


def test_a_program_that_never_answers_is_stopped_after_the_start_time_limit(
    tmp_path: Path, make_program: Callable[..., ComfyUiProgram], temp_root: Path
) -> None:
    played = played_comfyui(tmp_path, never_starts=True)
    began = time.monotonic()

    with pytest.raises(ToolNotReadyError, match=r"did not answer in 1\.5 seconds"):
        make_program(played, start_timeout=1.5).run(WORKFLOW, 5)

    assert 1.4 < time.monotonic() - began < 6
    assert not is_running(int(str(played.wait_for_notes()["pid"])))
    assert list(temp_root.iterdir()) == []


def test_ctrl_c_while_starting_leaves_nothing_once_stop_is_called(
    tmp_path: Path, make_program: Callable[..., ComfyUiProgram], temp_root: Path
) -> None:
    played = played_comfyui(tmp_path, never_starts=True)

    def interrupted(_: float) -> None:
        raise KeyboardInterrupt

    program = make_program(played, sleep=interrupted)
    with pytest.raises(KeyboardInterrupt):
        program.run(WORKFLOW, 5)
    process_id = int(str(played.wait_for_notes()["pid"]))
    assert is_running(process_id)

    program.stop()

    assert not is_running(process_id)
    assert list(temp_root.iterdir()) == []


def test_a_program_that_cannot_be_started_is_not_ready_and_leaves_nothing(
    tmp_path: Path, make_program: Callable[..., ComfyUiProgram], temp_root: Path
) -> None:
    played = played_comfyui(tmp_path)
    (played.folder / ".venv" / "bin" / "python").chmod(0o644)  # a file that cannot be run

    with pytest.raises(ToolNotReadyError, match="cannot be started"):
        make_program(played).run(WORKFLOW, 5)

    assert list(temp_root.iterdir()) == []


# --- run -----------------------------------------------------------------------------------


def test_run_posts_the_workflow_and_returns_the_saved_picture(
    tmp_path: Path, make_program: Callable[..., ComfyUiProgram]
) -> None:
    played = played_comfyui(tmp_path)

    picture = make_program(played).run(WORKFLOW, 5)

    assert picture == temp_folder_of(played) / "output" / "sub" / "reel_1.png"
    assert picture is not None
    assert picture.read_bytes() == f"png of {pid_of(played)}".encode()
    assert played.notes()["workflow"] == {"prompt": WORKFLOW}


def test_run_asks_about_once_a_second_until_the_id_is_in_the_answer(
    tmp_path: Path, make_program: Callable[..., ComfyUiProgram]
) -> None:
    played = played_comfyui(tmp_path, empty_answers=2)
    waits: list[float] = []

    def noting(seconds: float) -> None:
        if seconds >= 1:  # the start asks more often, in tenths of a second
            waits.append(seconds)

    picture = make_program(played, sleep=noting).run(WORKFLOW, 5)

    assert picture is not None
    assert waits == [1.0, 1.0]
    assert played.requests().count("GET /history/abc") == 3


def test_a_wrong_option_names_the_node_and_the_value_first_and_is_shortened(
    tmp_path: Path, make_program: Callable[..., ComfyUiProgram]
) -> None:
    played = played_comfyui(tmp_path, rejects="node_errors")

    with pytest.raises(ToolNotReadyError) as raised:
        make_program(played).run(WORKFLOW, 5)

    words = str(raised.value).removeprefix("ComfyUI refused the workflow: ")
    assert words.startswith("node sample: Value not in list: sampler_name: 'eulr' not in [")
    assert len(words) == 200
    assert "model, sampler, scheduler" in raised.value.fix_hint


def test_a_node_that_is_not_installed_names_the_node_and_the_hint_names_the_add_on(
    tmp_path: Path, make_program: Callable[..., ComfyUiProgram]
) -> None:
    played = played_comfyui(tmp_path, rejects="missing_node")

    with pytest.raises(ToolNotReadyError) as raised:
        make_program(played).run(WORKFLOW, 5)

    assert "UnetLoaderGGUF" in str(raised.value)
    assert "ComfyUI-GGUF" in raised.value.fix_hint
    assert "docs/setup.md section 4.1b" in raised.value.fix_hint


@pytest.mark.parametrize(
    ("kind", "words"),
    [
        ("error_only", "Value not in list: sampler_name: 'eulr'"),
        ("error_string", "just words"),
        ("raw", "plain words, not json"),
    ],
)
def test_a_400_without_node_errors_gives_the_error_or_the_raw_words(
    tmp_path: Path, make_program: Callable[..., ComfyUiProgram], kind: str, words: str
) -> None:
    played = played_comfyui(tmp_path, rejects=kind)

    with pytest.raises(ToolNotReadyError) as raised:
        make_program(played).run(WORKFLOW, 5)

    assert words in str(raised.value)


def test_b112_a_400_whose_words_are_cut_off_is_a_lost_connection(
    tmp_path: Path, make_program: Callable[..., ComfyUiProgram], temp_root: Path
) -> None:
    """README 142: run gives None and stops the program."""
    played = played_comfyui(tmp_path, rejects="cut_off")

    assert make_program(played).run(WORKFLOW, 5) is None

    assert not is_running(pid_of(played))
    assert list(temp_root.iterdir()) == []


def test_a_500_on_history_gives_none_and_stops_the_program(
    tmp_path: Path, make_program: Callable[..., ComfyUiProgram], temp_root: Path
) -> None:
    played = played_comfyui(tmp_path, history_500=True)

    assert make_program(played).run(WORKFLOW, 5) is None

    assert not is_running(pid_of(played))
    assert list(temp_root.iterdir()) == []


def test_a_program_that_ends_between_two_questions_gives_none(
    tmp_path: Path, make_program: Callable[..., ComfyUiProgram], temp_root: Path
) -> None:
    """The second question meets a refused connection: nothing listens any more."""
    played = played_comfyui(tmp_path, dies_after_first_history=True)

    assert make_program(played).run(WORKFLOW, 5) is None

    assert not is_running(pid_of(played))
    assert list(temp_root.iterdir()) == []


@pytest.mark.parametrize(
    "options",
    [
        {"folder": ""},
        {"models_folder": "  "},
        {"model": ""},
        {"text_encoder": 3},
        {"vae": ""},
        {"start_timeout_seconds": 0},
        {"start_timeout_seconds": True},
        {"start_timeout_seconds": "9"},
    ],
)
def test_wrong_constructor_options_are_refused(options: dict[str, Any]) -> None:
    given: dict[str, Any] = {
        "folder": "/f",
        "models_folder": "/m",
        "model": MODEL,
        "text_encoder": TEXT_ENCODER,
        "vae": VAE,
        "start_timeout_seconds": 5,
        "sleep": a_short_wait,
    }

    with pytest.raises(ValueError, match="option"):
        ComfyUiProgram(**{**given, **options})


def test_the_program_runs_in_the_same_process_group_as_the_engine(
    tmp_path: Path, make_program: Callable[..., ComfyUiProgram]
) -> None:
    """So closing the Terminal window ends it too."""
    played = played_comfyui(tmp_path)
    make_program(played).run(WORKFLOW, 5)

    assert played.notes()["process_group"] == os.getpgid(0)


@pytest.mark.parametrize("painting", ["fails", "no_picture", "missing_file"])
def test_a_failed_painting_no_picture_or_a_missing_file_gives_none(
    tmp_path: Path, make_program: Callable[..., ComfyUiProgram], painting: str
) -> None:
    played = played_comfyui(tmp_path, painting=painting)

    assert make_program(played).run(WORKFLOW, 5) is None


def test_a_program_that_ends_gives_none_is_stopped_and_starts_again_next_time(
    tmp_path: Path, make_program: Callable[..., ComfyUiProgram], temp_root: Path
) -> None:
    played = played_comfyui(tmp_path, dies_on_prompt=True)
    program = make_program(played)

    assert program.run(WORKFLOW, 5) is None

    first_id = pid_of(played)
    assert not is_running(first_id)
    assert list(temp_root.iterdir()) == []
    played.change_behaviour()
    assert program.run(WORKFLOW, 5) is not None
    assert pid_of(played) != first_id


def test_a_lost_connection_gives_none_and_stops_the_program(
    tmp_path: Path, make_program: Callable[..., ComfyUiProgram], temp_root: Path
) -> None:
    played = played_comfyui(tmp_path, drops=True)

    assert make_program(played).run(WORKFLOW, 5) is None

    assert not is_running(pid_of(played))
    assert list(temp_root.iterdir()) == []


def test_an_answer_that_is_not_json_gives_none_and_stops_the_program(
    tmp_path: Path, make_program: Callable[..., ComfyUiProgram], temp_root: Path
) -> None:
    played = played_comfyui(tmp_path, not_json=True)

    assert make_program(played).run(WORKFLOW, 5) is None

    assert not is_running(pid_of(played))
    assert list(temp_root.iterdir()) == []


def test_a_slow_answer_is_asked_again_and_the_program_is_not_stopped(
    tmp_path: Path, make_program: Callable[..., ComfyUiProgram], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(web_module, "REQUEST_SECONDS", 0.2)
    played = played_comfyui(tmp_path, slow_first_answer=0.8)
    program = make_program(played)

    picture = program.run(WORKFLOW, 5)

    assert picture is not None
    assert is_running(pid_of(played))
    assert played.requests().count("GET /history/abc") == 2


def test_a_silent_program_is_asked_again_until_the_time_limit_then_stopped(
    tmp_path: Path,
    make_program: Callable[..., ComfyUiProgram],
    monkeypatch: pytest.MonkeyPatch,
    temp_root: Path,
) -> None:
    monkeypatch.setattr(web_module, "REQUEST_SECONDS", 0.2)
    played = played_comfyui(tmp_path, silent=True)
    program = make_program(played)
    program.put_picture(b"")  # start the program first: only the waiting is timed
    began = time.monotonic()

    assert program.run(WORKFLOW, 0.7) is None

    assert 0.6 < time.monotonic() - began < 2.5
    assert played.requests().count("GET /history/abc") >= 2
    assert not is_running(pid_of(played))
    assert list(temp_root.iterdir()) == []


def test_one_request_never_outlasts_the_time_limit_of_the_run(
    tmp_path: Path, make_program: Callable[..., ComfyUiProgram]
) -> None:
    """The request limit (30 s) is cut to the time left, so a silent program cannot hang it."""
    played = played_comfyui(tmp_path, silent=True)
    program = make_program(played)
    program.put_picture(b"")  # start the program first: only the waiting is timed
    began = time.monotonic()

    assert program.run(WORKFLOW, 0.5) is None

    assert time.monotonic() - began < 3


# --- put_picture and stop ------------------------------------------------------------------


def test_put_picture_saves_into_the_input_folder_and_returns_the_name(
    tmp_path: Path, make_program: Callable[..., ComfyUiProgram]
) -> None:
    played = played_comfyui(tmp_path)

    name = make_program(played).put_picture(b"png bytes")

    assert (temp_folder_of(played) / "input" / name).read_bytes() == b"png bytes"


def test_stop_kills_a_program_that_ignores_the_request_to_end(
    tmp_path: Path,
    make_program: Callable[..., ComfyUiProgram],
    monkeypatch: pytest.MonkeyPatch,
    temp_root: Path,
) -> None:
    monkeypatch.setattr(program_module, "STOP_WAIT_SECONDS", 0.3)
    played = played_comfyui(tmp_path, ignores_terminate=True)
    program = make_program(played)
    program.run(WORKFLOW, 5)

    program.stop()

    assert not is_running(pid_of(played))
    assert list(temp_root.iterdir()) == []


def test_stop_is_safe_before_a_start_and_twice(
    tmp_path: Path, make_program: Callable[..., ComfyUiProgram]
) -> None:
    played = played_comfyui(tmp_path)
    program = make_program(played)

    program.stop()
    program.run(WORKFLOW, 5)
    program.stop()
    program.stop()

    assert not is_running(pid_of(played))
