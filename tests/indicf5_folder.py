"""A stand-in for the folder of the local IndicF5 voice, so no model is loaded in a test."""

import sys
from pathlib import Path


def played_indicf5(
    tmp_path: Path, code: int = 0, err: str = "", sleep: float = 0, writes: bool = True
) -> Path:
    """A folder whose `.venv/bin/python` records how it was called and writes the text as sound."""
    folder = tmp_path / "tts"
    program = folder / ".venv" / "bin" / "python"
    program.parent.mkdir(parents=True)
    (folder / "say.py").write_text("# never read: the stand-in python ignores it\n")
    program.write_text(
        f"#!{sys.executable}\n"
        "import json, os, sys, time\n"
        "from pathlib import Path\n"
        "called = {'arguments': sys.argv[1:], 'folder': os.getcwd()}\n"
        f"Path({str(tmp_path / 'called.json')!r}).write_text(json.dumps(called))\n"
        f"time.sleep({sleep})\n"
        f"if {writes}:\n"
        "    output = Path(sys.argv[sys.argv.index('-o') + 1])\n"
        "    output.write_text(sys.argv[-1], encoding='utf-8')\n"
        f"sys.stderr.write({err!r})\n"
        f"sys.exit({code})\n",
        encoding="utf-8",
    )
    program.chmod(0o755)
    return folder
