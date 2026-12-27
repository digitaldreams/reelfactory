"""A stand-in for the folder of mlx-audio, so no real program or model is involved.

`played_mlx_audio(root)` makes, inside `root`, the parts the engine looks for: `.venv/bin/python`
and `models/<model>/` with `config.json` and `model.safetensors`. A model's voices are told in
one of two ways: files in `voices/`, or `talker_config.spk_id` in `config.json`. Give neither
and the model cannot tell (like Ming).

`.venv/bin/python` is a small real Python program (standard library only). Started as
`python -m mlx_audio.server --host ... --port ...` it serves `GET /v1/models` and
`POST /v1/audio/speech`, and notes what it was given. `played.json` beside the folder says how
it behaves (see `played_mlx_audio`); a program that is never started writes nothing, which
proves that a readiness check starts nothing.
"""

import json
import sys
import time
from dataclasses import dataclass
from pathlib import Path

ENVIRONMENT_KEYS = ["HF_HUB_OFFLINE"]

PROGRAM = r"""#!{python}
import http.server, io, json, os, struct, sys, threading, time, wave
from pathlib import Path

HERE = Path(__file__).resolve().parents[3]
BEHAVIOUR = json.loads((HERE / "played.json").read_text())
ARGS = sys.argv[1:]


def option(name):
    return ARGS[ARGS.index(name) + 1]


def append(name, entry):
    with (HERE / name).open("a") as notes:
        notes.write(json.dumps(entry) + "\n")


def small_wav(with_sound):
    # A real WAV (standard library only): 0.1 s, 24 kHz, 16 bit, mono; or no frames at all.
    frames = b"".join(struct.pack("<h", 3000 * (1 if n % 20 < 10 else -1)) for n in range(2400))
    data = io.BytesIO()
    with wave.open(data, "wb") as sound:
        sound.setnchannels(1)
        sound.setsampwidth(2)
        sound.setframerate(24000)
        sound.writeframes(frames if with_sound else b"")
    return data.getvalue()


for number in range(1, BEHAVIOUR.get("log_lines", 0) + 1):
    print("log line", number, flush=True)
if BEHAVIOUR.get("dies_at_start"):
    sys.exit(3)
append("starts.jsonl", {
    "pid": os.getpid(),
    "arguments": ARGS,
    "folder": os.getcwd(),
    "environment": {key: os.environ.get(key) for key in BEHAVIOUR["environment_keys"]},
})
STARTS = len((HERE / "starts.jsonl").read_text().splitlines())


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def answer(self, data, status=200, kind="application/json"):
        data = data if isinstance(data, bytes) else json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        append("requests.jsonl", {"method": "GET", "path": self.path})
        if self.path != "/v1/models":
            return self.answer({"detail": "Not Found"}, 404)
        if BEHAVIOUR.get("never_answers_models"):
            time.sleep(600)
        self.answer({"object": "list", "data": []})

    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        append("requests.jsonl", {
            "method": "POST",
            "path": self.path,
            "content_type": self.headers["Content-Type"],
            "body": json.loads(body),
        })
        if BEHAVIOUR.get("hangs") or (BEHAVIOUR.get("hangs_on_the_first_start") and STARTS == 1):
            time.sleep(600)
        if BEHAVIOUR.get("hangs_after_headers") or (
            BEHAVIOUR.get("hangs_after_headers_on_the_first_start") and STARTS == 1
        ):
            # Like the real server: status and headers first, the voice is made after.
            self.send_response(200)
            self.send_header("Content-Type", "audio/wav")
            self.send_header("Content-Length", "100000")
            self.end_headers()
            self.wfile.flush()
            time.sleep(600)
        if BEHAVIOUR.get("dies_on_every_ask") or (
            BEHAVIOUR.get("dies_on_the_first_start") and STARTS == 1
        ):
            os._exit(1)
        if BEHAVIOUR.get("error_status"):
            return self.answer(BEHAVIOUR["error_body"].encode(), BEHAVIOUR["error_status"],
                               kind=BEHAVIOUR.get("error_kind", "text/plain"))
        if BEHAVIOUR.get("breaks_off"):
            if not BEHAVIOUR.get("quiet_log"):
                print("ValueError: Speaker 'Nobody' is not supported", flush=True)
            self.send_response(200)
            self.send_header("Content-Type", "audio/wav")
            self.send_header("Content-Length", "100000")
            self.end_headers()
            self.wfile.write(b"RIFF")
            self.wfile.flush()
            self.close_connection = True
            if BEHAVIOUR.get("ends_after_breaking"):
                os._exit(1)
            return
        if "body" in BEHAVIOUR:
            return self.answer(BEHAVIOUR["body"].encode("latin-1"), kind="audio/wav")
        self.answer(small_wav(not BEHAVIOUR.get("no_sound")), kind="audio/wav")


class Server(http.server.ThreadingHTTPServer):
    daemon_threads = True


Server((option("--host"), int(option("--port"))), Handler).serve_forever()
"""


@dataclass(frozen=True)
class PlayedMlxAudio:
    """The played folder, and what its program noted."""

    root: Path
    folder: Path
    model: str

    @property
    def python(self) -> Path:
        return self.folder / ".venv" / "bin" / "python"

    @property
    def model_folder(self) -> Path:
        return self.folder / "models" / self.model

    def starts(self) -> list[dict[str, object]]:
        """What each start of the program was given: arguments, working folder, environment."""
        return self._lines("starts.jsonl")

    def requests(self) -> list[dict[str, object]]:
        """Every request the program got, with the body of a POST as it came."""
        return self._lines("requests.jsonl")

    def asked_to_speak(self) -> list[dict[str, object]]:
        """The JSON body of each POST to the speech address."""
        bodies = [r["body"] for r in self.requests() if r["method"] == "POST"]
        assert all(isinstance(body, dict) for body in bodies)
        return [body for body in bodies if isinstance(body, dict)]

    def was_started(self) -> bool:
        return (self.root / "starts.jsonl").is_file()

    def process_ids(self) -> list[int]:
        return [int(str(start["pid"])) for start in self.starts()]

    def change_behaviour(self, **behaviour: object) -> None:
        """What the next start of the program does; one that runs already is not changed."""
        settings = {"environment_keys": ENVIRONMENT_KEYS}
        (self.root / "played.json").write_text(json.dumps({**settings, **behaviour}))

    def wait_for_start(self) -> None:
        """For a program that a test started and has not yet answered."""
        end = time.monotonic() + 5
        while not self.was_started() and time.monotonic() < end:
            time.sleep(0.02)

    def _lines(self, name: str) -> list[dict[str, object]]:
        path = self.root / name
        if not path.is_file():
            return []
        return [json.loads(line) for line in path.read_text().splitlines()]


def played_mlx_audio(
    root: Path,
    model: str = "phonon-31m-en",
    voice_files: list[str] | None = None,
    spk_ids: list[str] | None = None,
    **behaviour: object,
) -> PlayedMlxAudio:
    """Make the folder. `voice_files` have no `.safetensors`; `spk_ids` go in the config.

    `behaviour` is the keyword list of the played program: error_status with error_body (and
    error_kind), breaks_off (the answer ends in the middle while the program runs and writes a
    line like `ValueError: Speaker 'Nobody' is not supported` to its log), ends_after_breaking,
    dies_on_every_ask, dies_on_the_first_start (it ends when the first one is asked and works
    after a restart), hangs (silent before any answer), hangs_after_headers (sends 200 and the
    headers, then stalls, as the real one does while the voice is made),
    hangs_on_the_first_start and hangs_after_headers_on_the_first_start (they work after a
    restart), no_sound, never_answers_models, dies_at_start, log_lines,
    body (a text sent as the 200 answer, as latin-1 bytes),
    quiet_log (breaks_off writes no error line).
    """
    folder = root / "mlx-audio"
    python = folder / ".venv" / "bin" / "python"
    python.parent.mkdir(parents=True)
    python.write_text(PROGRAM.replace("{python}", sys.executable), encoding="utf-8")
    python.chmod(0o755)

    model_folder = folder / "models" / model
    model_folder.mkdir(parents=True)
    config: dict[str, object] = {"model_type": "played"}
    if spk_ids is not None:
        config["talker_config"] = {"spk_id": {name: number for number, name in enumerate(spk_ids)}}
    (model_folder / "config.json").write_text(json.dumps(config))
    (model_folder / "model.safetensors").write_bytes(b"weights")
    if voice_files is not None:
        (model_folder / "voices").mkdir()
        for name in voice_files:
            (model_folder / "voices" / f"{name}.safetensors").write_bytes(b"voice")
    played = PlayedMlxAudio(root, folder, model)
    played.change_behaviour(**behaviour)
    return played
