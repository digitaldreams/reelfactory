"""A stand-in for the folder of mlx-audio, so no real program or model is involved.

`played_mlx_audio(root)` makes, inside `root`, the parts the engine looks for: `.venv/bin/python`
(for now a small program that writes `started.txt` beside the folder when anything runs it, so
a test can prove that nothing was started) and `models/<model>/` with `config.json` and
`model.safetensors`. A model's voices are told in one of two ways: files in `voices/`, or
`talker_config.spk_id` in `config.json`. Give neither and the model cannot tell (like Ming).
"""

import json
import stat
from dataclasses import dataclass
from pathlib import Path

PROGRAM = """#!/bin/sh
echo started > "{marker}"
"""


@dataclass(frozen=True)
class PlayedMlxAudio:
    folder: Path
    model: str
    started_marker: Path

    @property
    def python(self) -> Path:
        return self.folder / ".venv" / "bin" / "python"

    @property
    def model_folder(self) -> Path:
        return self.folder / "models" / self.model

    def was_started(self) -> bool:
        return self.started_marker.exists()


def played_mlx_audio(
    root: Path,
    model: str = "phonon-31m-en",
    voice_files: list[str] | None = None,
    spk_ids: list[str] | None = None,
) -> PlayedMlxAudio:
    """Make the folder. `voice_files` have no `.safetensors`; `spk_ids` go in the config."""
    folder = root / "mlx-audio"
    marker = root / "started.txt"
    python = folder / ".venv" / "bin" / "python"
    python.parent.mkdir(parents=True)
    python.write_text(PROGRAM.format(marker=marker))
    python.chmod(python.stat().st_mode | stat.S_IEXEC)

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
    return PlayedMlxAudio(folder, model, marker)
