"""The running ComfyUI program: start it, use it, stop it.

ComfyUI is a separate program with its own Python, so its libraries are no engine dependency
(as with IndicF5, decision 143). The engine starts it by itself when the first picture is asked
for, on a free port and for this Mac only, and stops it when the pipeline releases the tool.
Nobody opens an app, and an open Comfy Desktop is not disturbed.

Everything the program writes goes into one temporary folder, so stopping it leaves nothing
behind. The temporary folder and the process are noted in the object the moment each exists:
an error or Ctrl+C at any moment, also in the middle of starting, is cleaned up by `stop()`.

A web request that only timed out is asked again while the program runs, because ComfyUI is
silent for a while as it loads its model. A dead program or a lost connection is different:
the program is stopped and the next `run` starts a fresh one (decision 142 says what a lost
connection is).
"""

import json
import os
import shutil
import socket
import subprocess
import tempfile
import time
import uuid
from collections.abc import Callable
from pathlib import Path

from reelfactory.adapters.comfyui import web
from reelfactory.adapters.comfyui.web import NoAnswerError
from reelfactory.domain.errors import ToolNotReadyError

LINES_OF_LOG_IN_AN_ERROR = 12
STOP_WAIT_SECONDS = 10.0  # how long a stopping program may take before it is killed
START_POLL_SECONDS = 0.1
RUN_POLL_SECONDS = 1.0
MEMORY_SETTINGS = {
    # Too little memory is then an error of ComfyUI, not a crash of the Mac.
    "PYTORCH_MPS_HIGH_WATERMARK_RATIO": "1.0",
    "PYTORCH_MPS_LOW_WATERMARK_RATIO": "0.8",
}


class ComfyUiProgram:
    """Owns one ComfyUI process, started on demand and stopped by `stop()`."""

    def __init__(
        self,
        folder: str,
        models_folder: str,
        model: str,
        text_encoder: str,
        vae: str,
        start_timeout_seconds: float,
        sleep: Callable[[float], None],
    ) -> None:
        for option, text in (
            ("folder", folder),
            ("models_folder", models_folder),
            ("model", model),
            ("text_encoder", text_encoder),
            ("vae", vae),
        ):
            if not isinstance(text, str) or not text.strip():
                raise ValueError(f"option '{option}' must be text that is not empty")
        if isinstance(start_timeout_seconds, bool) or not isinstance(
            start_timeout_seconds, int | float
        ):
            raise ValueError("option 'start_timeout_seconds' must be a number")
        if start_timeout_seconds <= 0:
            raise ValueError("option 'start_timeout_seconds' must be more than 0")
        self._folder = Path(folder).expanduser()
        self._models_folder = Path(models_folder).expanduser()
        self._model = model
        self._text_encoder = text_encoder
        self._vae = vae
        self._start_timeout_seconds = start_timeout_seconds
        self._sleep = sleep
        self._process: subprocess.Popen[bytes] | None = None
        self._temp: Path | None = None
        self._url = ""

    # --- the parts the program needs -------------------------------------------------------

    def check_ready(self) -> None:
        """Look for every part, in order, and name the first one that is missing. Starts nothing."""
        for what, option, path in self._needed_parts():
            if not path.exists():
                raise ToolNotReadyError(
                    f"ComfyUI is not ready: {what} is missing: {path}",
                    f"follow docs/setup.md section 4.1b, or check the option '{option}' "
                    "in settings.toml",
                )

    def _needed_parts(self) -> list[tuple[str, str, Path]]:
        models = self._models_folder
        return [
            ("the program", "folder", self._folder / "main.py"),
            ("its Python", "folder", self._folder / ".venv" / "bin" / "python"),
            ("the add-on ComfyUI-GGUF", "folder", self._folder / "custom_nodes" / "ComfyUI-GGUF"),
            ("the model file", "model", models / "diffusion_models" / self._model),
            (
                "the text encoder file",
                "text_encoder",
                models / "text_encoders" / self._text_encoder,
            ),
            ("the VAE file", "vae", models / "vae" / self._vae),
        ]

    # --- using it --------------------------------------------------------------------------

    def run(self, workflow: dict[str, object], timeout_seconds: float) -> Path | None:
        """Paint one workflow. The path of the first saved picture, or None for "gave nothing".

        Raises ToolNotReadyError when ComfyUI refuses the workflow (a wrong option), or cannot
        be started. A dead program, a lost connection, a broken answer or too long a wait stop
        the program and give None; the next call starts it again.
        """
        self._start_when_not_running()
        deadline = time.monotonic() + timeout_seconds
        try:
            prompt_id = self._queue(workflow, deadline)
            history = self._wait_for_history(prompt_id, deadline)
        except NoAnswerError:
            self.stop()  # the only sure way to end a painting that hangs
            return None
        return self._saved_picture(history)

    def put_picture(self, png: bytes) -> str:
        """Save a picture where ComfyUI's `LoadImage` node finds it, and return its name.

        The name is only good for the running program: a stop and a new start empty the folder.
        """
        self._start_when_not_running()
        assert self._temp is not None  # set by the start
        name = f"{uuid.uuid4().hex}.png"
        (self._temp / "input" / name).write_bytes(png)
        return name

    def stop(self) -> None:
        """End the program and delete its temporary folder. Raises nothing, safe to call twice."""
        process, self._process = self._process, None
        temp, self._temp = self._temp, None
        try:
            if process is not None:
                _end(process)
        finally:  # a second Ctrl+C while the program is ending must still delete the folder
            if temp is not None:
                # ignore_errors: an undeletable folder must not hide the error that led here
                shutil.rmtree(temp, ignore_errors=True)

    # --- starting --------------------------------------------------------------------------

    def _is_running(self) -> bool:
        return self._process is not None and self._process.poll() is None

    def _start_when_not_running(self) -> None:
        if self._is_running():
            return
        self.stop()  # clears what a program that ended on its own left behind
        self._temp = Path(tempfile.mkdtemp(prefix="reelfactory-comfyui-"))
        for name in ("input", "output", "temp", "user"):
            (self._temp / name).mkdir()
        self._write_model_paths(self._temp / "models.yaml")
        port = _free_port()
        self._url = f"http://127.0.0.1:{port}"
        self._launch(port)
        self._wait_until_it_answers()

    def _write_model_paths(self, target: Path) -> None:
        """json.dumps writes valid YAML text, so spaces and quotes in a path are safe."""
        models = self._models_folder
        lines = ["reelfactory:"]
        for key in ("diffusion_models", "text_encoders", "vae"):
            lines.append(f"  {key}: {json.dumps(str(models / key))}")
        target.write_text("\n".join(lines) + "\n", encoding="utf-8")

    def _launch(self, port: int) -> None:
        assert self._temp is not None
        temp = self._temp
        command = [
            str(self._folder / ".venv" / "bin" / "python"),
            "main.py",
            *("--listen", "127.0.0.1", "--port", str(port)),
            "--offline",
            "--disable-auto-launch",
            "--use-pytorch-cross-attention",
            *("--extra-model-paths-config", str(temp / "models.yaml")),
            *("--input-directory", str(temp / "input")),
            *("--output-directory", str(temp / "output")),
            *("--temp-directory", str(temp / "temp")),
            *("--user-directory", str(temp / "user")),
            *("--database-url", "sqlite:///:memory:"),
        ]
        try:
            with (temp / "comfyui.log").open("wb") as log:
                self._process = subprocess.Popen(
                    command,
                    cwd=self._folder,
                    env={**os.environ, **MEMORY_SETTINGS},
                    stdin=subprocess.DEVNULL,
                    stdout=log,  # a file, never a pipe nobody reads
                    stderr=subprocess.STDOUT,
                    # Same process group on purpose: when the Terminal window closes, the system
                    # ends the whole group, so ComfyUI (up to 12 GB) cannot be left running.
                    # Ctrl+C reaches it too, which is harmless: `stop()` still cleans up.
                )
        except OSError as error:
            self.stop()
            raise ToolNotReadyError(
                f"ComfyUI cannot be started from {self._folder}: {error}",
                "check the option 'folder' in settings.toml, and follow docs/setup.md section 4.1b",
            ) from error

    def _wait_until_it_answers(self) -> None:
        deadline = time.monotonic() + self._start_timeout_seconds
        while True:
            if self._process is None or self._process.poll() is not None:
                self._fail_to_start("ComfyUI ended before it answered")
            if time.monotonic() >= deadline:
                self._fail_to_start(
                    f"ComfyUI did not answer in {self._start_timeout_seconds:g} seconds"
                )
            time_left = max(deadline - time.monotonic(), 0.01)
            if web.it_answers(self._url, min(web.REQUEST_SECONDS, time_left)):
                return
            self._sleep(START_POLL_SECONDS)

    def _fail_to_start(self, message: str) -> None:
        log_end = self._log_end()
        self.stop()
        raise ToolNotReadyError(
            f"{message}. The last lines of its log:\n{log_end}",
            "check the ComfyUI install (docs/setup.md section 4.1b) and the option 'folder'",
        )

    def _log_end(self) -> str:
        if self._temp is None:
            return ""
        log = self._temp / "comfyui.log"
        text = log.read_text(encoding="utf-8", errors="replace") if log.is_file() else ""
        return "\n".join(text.strip().splitlines()[-LINES_OF_LOG_IN_AN_ERROR:])

    # --- the web requests ------------------------------------------------------------------

    def _queue(self, workflow: dict[str, object], deadline: float) -> str:
        body = json.dumps({"prompt": workflow}).encode("utf-8")
        answer = web.ask(
            f"{self._url}/prompt",
            deadline,
            self._is_running,
            body,
            a_400_is_a_refused_workflow=True,
        )
        try:
            return str(json.loads(answer)["prompt_id"])
        except (json.JSONDecodeError, KeyError, TypeError) as error:
            raise NoAnswerError("ComfyUI gave no prompt id") from error

    def _wait_for_history(self, prompt_id: str, deadline: float) -> dict[str, object]:
        """Ask about once a second until the id is in the answer."""
        while True:
            answer = web.ask(f"{self._url}/history/{prompt_id}", deadline, self._is_running)
            try:
                found = json.loads(answer)
            except json.JSONDecodeError as error:
                raise NoAnswerError("the answer is not JSON") from error
            if not isinstance(found, dict):
                raise NoAnswerError("the answer has the wrong shape")
            if prompt_id in found:
                entry = found[prompt_id]
                return entry if isinstance(entry, dict) else {}
            self._sleep(RUN_POLL_SECONDS)

    def _saved_picture(self, history: dict[str, object]) -> Path | None:
        """The first saved picture, or None when the painting failed or left no file."""
        status = history.get("status")
        if not isinstance(status, dict) or status.get("status_str") != "success":
            return None
        assert self._temp is not None
        files = web.saved_files(history.get("outputs"))
        if not files:
            return None
        subfolder, filename = files[0]
        picture = self._temp / "output" / subfolder / filename
        return picture if picture.is_file() else None


def _free_port() -> int:
    """Ask the system for a free port by binding port 0."""
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


def _end(process: subprocess.Popen[bytes]) -> None:
    """Terminate, wait, then kill. Never raises."""
    try:
        process.terminate()
        try:
            process.wait(timeout=STOP_WAIT_SECONDS)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
    except ProcessLookupError:
        return  # it ended by itself in the meantime: that is what we wanted
