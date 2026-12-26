"""A stand-in for the folder of ComfyUI, so no real program, model or painting is involved.

`.venv/bin/python` is a small real Python program (standard library only). It is started with
the real command line, notes what it was given in `notes.json` and serves the three addresses
the engine uses on the port it was given. `behaviour` says what it does.
"""

import json
import os
import sys
import time
from dataclasses import dataclass
from pathlib import Path

MODEL = "model.gguf"
TEXT_ENCODER = "encoder.safetensors"
VAE = "vae.safetensors"
ENVIRONMENT_KEYS = ["PYTORCH_MPS_HIGH_WATERMARK_RATIO", "PYTORCH_MPS_LOW_WATERMARK_RATIO"]

# What the played program does. Everything it needs to know is in `played.json` beside it.
PROGRAM = r"""#!{python}
import http.server, json, os, signal, struct, sys, threading, time, zlib
from pathlib import Path

HERE = Path(__file__).resolve().parents[3]
BEHAVIOUR = json.loads((HERE / "played.json").read_text())
ARGS = sys.argv[1:]


def option(name):
    return ARGS[ARGS.index(name) + 1]


def small_png(width, height, blank_rows):
    # A real PNG (standard library only): dark blue, with white rows along the top edge.
    dark = bytes((30, 60, 110)) * width
    white = bytes((255, 255, 255)) * width
    rows = b"".join(b"\0" + (white if row < blank_rows else dark) for row in range(height))

    def chunk(kind, data):
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b"")
    )


if BEHAVIOUR.get("log_lines"):
    for number in range(1, BEHAVIOUR["log_lines"] + 1):
        print("log line", number, flush=True)
if BEHAVIOUR.get("ignores_terminate"):
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
if BEHAVIOUR.get("dies_at_start"):
    sys.exit(3)
NOTES = {
    "pid": os.getpid(),
    "arguments": ARGS,
    "folder": os.getcwd(),
    "process_group": os.getpgid(0),
    "environment": {key: os.environ.get(key) for key in BEHAVIOUR["environment_keys"]},
    "requests": [],
    "workflow": None,
    "models_yaml": Path(option("--extra-model-paths-config")).read_text(),
}
history_asked = []


NOTES_LOCK = threading.Lock()


def write_notes():
    # Write, then replace, so a reader never sees half a file; one writer at a time.
    with NOTES_LOCK:
        temporary = HERE / "notes.tmp"
        temporary.write_text(json.dumps(NOTES))
        os.replace(temporary, HERE / "notes.json")


if BEHAVIOUR.get("never_starts"):
    write_notes()
    time.sleep(600)


def note_the_old_picture():
    # For a changer: the picture its LoadImage node names, as it is in the input folder now.
    node = NOTES["workflow"]["prompt"].get("old")
    if node is None:
        return
    found = Path(option("--input-directory")) / node["inputs"]["image"]
    if not found.is_file():
        NOTES["old_picture"] = None
        write_notes()
        return
    data = found.read_bytes()
    width, height = struct.unpack(">II", data[16:24])  # the IHDR chunk of a PNG
    NOTES["old_picture"] = {"bytes": len(data), "size": [width, height]}
    write_notes()


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def answer(self, body, status=200):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        NOTES["requests"].append("GET " + self.path)
        write_notes()
        if self.path == "/system_stats":
            return self.answer({"system": {}})
        history_asked.append(self.path)
        if BEHAVIOUR.get("silent"):
            time.sleep(600)
        if BEHAVIOUR.get("slow_first_answer") and len(history_asked) == 1:
            time.sleep(BEHAVIOUR["slow_first_answer"])
        if BEHAVIOUR.get("drops"):
            self.connection.close()
            return
        if BEHAVIOUR.get("history_500"):
            return self.answer({"error": "broken"}, 500)
        if BEHAVIOUR.get("not_json"):
            return self.answer(b"<html>nope</html>")
        if BEHAVIOUR.get("dies_after_first_history"):
            return self.answer_then_die()
        if len(history_asked) <= BEHAVIOUR.get("empty_answers", 0):
            return self.answer({})
        self.answer({"abc": self.history_entry()})

    def answer_then_die(self):
        self.answer({})
        os._exit(1)

    def history_entry(self):
        kind = BEHAVIOUR.get("painting", "picture")
        status = "error" if kind == "fails" else "success"
        entry = {"status": {"status_str": status}, "outputs": {}}
        if kind in ("picture", "missing_file"):
            image = {"filename": "reel_1.png", "subfolder": "sub"}
            entry["outputs"] = {"save": {"images": [image]}}
        return entry

    def refuse(self, kind):
        if kind == "cut_off":  # promises 100 bytes, sends 5, hangs up
            self.send_response(400)
            self.send_header("Content-Length", "100")
            self.end_headers()
            self.wfile.write(b"short")
            self.close_connection = True
            return
        long_list = "[" + ", ".join("'name%d'" % number for number in range(100)) + "]"
        details = "sampler_name: 'eulr' not in " + long_list
        error = {"type": "x", "message": "Value not in list", "details": details}
        answers = {
            "node_errors": {
                "error": {"type": "prompt_outputs_failed_validation", "message": "Failed"},
                "node_errors": {"sample": {"errors": [error], "class_type": "KSampler"}},
            },
            "error_only": {"error": error},
            "missing_node": {  # the add-on did not load: ComfyUI knows no such node
                "error": {
                    "type": "missing_node_type",
                    "message": (
                        "Node 'UnetLoaderGGUF' not found. The custom node may not be installed."
                    ),
                    "details": "Node ID '#model'",
                },
                "node_errors": {},
            },
            "error_string": {"error": "just words"},
            "raw": b"plain words, not json",
        }
        self.answer(answers[kind], 400)

    def do_POST(self):
        NOTES["requests"].append("POST " + self.path)
        body = self.rfile.read(int(self.headers["Content-Length"]))
        NOTES["workflow"] = json.loads(body)
        write_notes()
        if BEHAVIOUR.get("dies_on_prompt"):
            os._exit(1)
        if BEHAVIOUR.get("rejects"):
            return self.refuse(BEHAVIOUR["rejects"])
        note_the_old_picture()
        if BEHAVIOUR.get("painting", "picture") == "picture":
            picture = Path(option("--output-directory")) / "sub" / "reel_1.png"
            picture.parent.mkdir(exist_ok=True)
            if BEHAVIOUR.get("answer_with"):
                picture.write_bytes(Path(BEHAVIOUR["answer_with"]).read_bytes())
            elif BEHAVIOUR.get("real_picture"):
                latent = NOTES["workflow"]["prompt"]["latent"]["inputs"]
                picture.write_bytes(
                    small_png(latent["width"], latent["height"], BEHAVIOUR.get("blank_rows", 0))
                )
            else:
                picture.write_bytes(b"png of " + str(os.getpid()).encode())
        self.answer({"prompt_id": "abc"})


class Server(http.server.ThreadingHTTPServer):
    daemon_threads = True


server = Server((option("--listen"), int(option("--port"))), Handler)
NOTES["listening_on"] = list(server.server_address)
write_notes()
server.serve_forever()
"""


@dataclass(frozen=True)
class PlayedComfyUi:
    """The played folder, and what its program noted."""

    root: Path
    folder: Path
    models_folder: Path

    def notes(self) -> dict[str, object]:
        """What the program was given and asked, as it wrote it down."""
        return json.loads((self.root / "notes.json").read_text())

    def process_id(self) -> int:
        return int(str(self.notes()["pid"]))

    def arguments(self) -> list[str]:
        arguments = self.notes()["arguments"]
        assert isinstance(arguments, list)
        return [str(argument) for argument in arguments]

    def requests(self) -> list[str]:
        requests = self.notes()["requests"]
        assert isinstance(requests, list)
        return [str(request) for request in requests]

    def change_behaviour(self, **behaviour: object) -> None:
        """What the next start of the program does; one that runs already is not changed."""
        settings = {"environment_keys": ENVIRONMENT_KEYS}
        (self.root / "played.json").write_text(json.dumps({**settings, **behaviour}))

    def old_picture_found(self) -> dict[str, object] | None:
        """What the last workflow's old picture looked like in the input folder, or None."""
        found = self.notes()["old_picture"]
        assert found is None or isinstance(found, dict)
        return found

    def has_started(self) -> bool:
        return (self.root / "notes.json").is_file()

    def wait_for_notes(self) -> dict[str, object]:
        """For a program that was started by a test, not yet answered."""
        end = time.monotonic() + 5
        while not self.has_started() and time.monotonic() < end:
            time.sleep(0.02)
        return self.notes()


def played_comfyui(root: Path, **behaviour: object) -> PlayedComfyUi:
    """Make the folder, its add-on and the three model files. `behaviour` is the keyword list.

    Behaviours: painting ("picture", "fails", "no_picture", "missing_file"), rejects,
    dies_on_prompt,
    dies_at_start, never_starts, log_lines, silent, slow_first_answer (seconds), drops, not_json,
    empty_answers (how many history answers are empty first), ignores_terminate,
    real_picture (a real PNG of the size the workflow asks for) with blank_rows (white rows
    along its top edge), answer_with (the path of a ready PNG to give as the painting). A
    workflow with an `old` node (a changer) is noted as `old_picture`: its size and byte count as
    found in the program's input folder when the workflow came, or None when it was not there.
    """
    folder = root / "ComfyUI"
    models_folder = root / "models"
    program = folder / ".venv" / "bin" / "python"
    program.parent.mkdir(parents=True)
    (folder / "main.py").write_text("# never read: the stand-in python ignores it\n")
    (folder / "custom_nodes" / "ComfyUI-GGUF").mkdir(parents=True)
    for part, name in (
        ("diffusion_models", MODEL),
        ("text_encoders", TEXT_ENCODER),
        ("vae", VAE),
    ):
        (models_folder / part).mkdir(parents=True)
        (models_folder / part / name).write_text("not a model")
    program.write_text(PROGRAM.replace("{python}", sys.executable), encoding="utf-8")
    program.chmod(0o755)
    played = PlayedComfyUi(root, folder, models_folder)
    played.change_behaviour(**behaviour)
    return played


def is_running(process_id: int) -> bool:
    """True while a process with this id exists (signal 0 only asks)."""
    try:
        os.kill(process_id, 0)
    except ProcessLookupError:
        return False
    return True
