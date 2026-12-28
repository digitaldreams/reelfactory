"""Reads the project's secrets (API keys) from its `.env` file and the environment (README 104).

Only the wiring reads them; an adapter that needs a key is handed it. The keys never go into a
profile, a job or a message.
"""

import os
import tempfile
from collections.abc import Iterable, Mapping
from pathlib import Path

from reelfactory.domain.errors import ProfileWrongError


def read_secrets(
    project_root: Path, names: Iterable[str], environment: Mapping[str, str] | None = None
) -> dict[str, str]:
    """The secrets called `names` that are set: from the environment, else the `.env` file.

    Supported in the file: `KEY=VALUE` lines, an optional leading `export `, blank lines, lines
    starting with `#`, matching quotes around a value (removed), and ` # comment` after an
    unquoted value (a `#` with no space before it stays part of the value). Nothing else:
    no variable expansion, no multi-line values.

    A secret that is set nowhere is left out, and a missing `.env` is not an error: the adapter
    that lacks its key says so when `reel doctor` asks it. A `.env` that cannot be read as UTF-8
    text raises ProfileWrongError naming the file.
    """
    environment = os.environ if environment is None else environment
    from_file = _read_env_file(project_root / ".env")
    found: dict[str, str] = {}
    for name in names:
        value = environment.get(name) or from_file.get(name)
        if value:
            found[name] = value
    return found


def _read_env_file(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise ProfileWrongError(
            [f"cannot read {path}: it must be a plain UTF-8 text file ({type(error).__name__})"]
        ) from error
    secrets: dict[str, str] = {}
    for line in text.splitlines():
        stripped = line.strip().removeprefix("export ").strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        name, _, value = stripped.partition("=")
        secrets[name.strip()] = _clean_value(value.strip())
    return secrets


def _clean_value(value: str) -> str:
    """Take the text inside the quotes, or cut a ` # comment` after an unquoted value."""
    if value[:1] in ("'", '"'):
        closing = value.find(value[0], 1)
        if closing > 0:
            return value[1:closing]
    comment_at = value.find(" #")
    return value if comment_at < 0 else value[:comment_at].rstrip()


def save_secret(project_root: Path, name: str, value: str) -> None:
    """Set `name` in the project's `.env`, keeping every other line exactly as it was.

    Every existing `NAME=` or `export NAME=` line is replaced where it stands (the reader keeps
    the last one, so a copy left behind would win over the new value); otherwise the line goes
    at the end; a missing file is made. The file is written beside the old one and moved
    over it, so it is never half written, and it ends readable by its owner only (0o600),
    whatever it was before.
    """
    if not name or "=" in name or any(mark in value for mark in "\r\n"):
        raise ValueError("a secret needs a plain name and a one-line value")
    path = project_root / ".env"
    try:
        lines = path.read_text(encoding="utf-8").splitlines(keepends=True) if path.exists() else []
    except (OSError, UnicodeDecodeError) as error:
        raise ProfileWrongError(
            [f"cannot read {path}: it must be a plain UTF-8 text file ({type(error).__name__})"]
        ) from error
    new_line = _setting_line(name, value)
    found = False
    for index, line in enumerate(lines):
        if _name_of(line) == name:
            export = "export " if line.strip().startswith("export ") else ""
            lines[index] = export + new_line
            found = True
    if not found:
        if lines and not lines[-1].endswith("\n"):
            lines[-1] += "\n"
        lines.append(new_line)
    _write_private(path, "".join(lines))


def _name_of(line: str) -> str | None:
    stripped = line.strip().removeprefix("export ").strip()
    if not stripped or stripped.startswith("#") or "=" not in stripped:
        return None
    return stripped.partition("=")[0].strip()


def _setting_line(name: str, value: str) -> str:
    """`NAME=value`, quoted only when the reader would otherwise cut or trim the value."""
    needs_quotes = value != value.strip() or " " in value or "\t" in value or value[:1] in "'\""
    if needs_quotes:
        quote = "'" if '"' in value else '"'
        return f"{name}={quote}{value}{quote}\n"
    return f"{name}={value}\n"


def _write_private(path: Path, text: str) -> None:
    """Write beside `path` into a brand new 0o600 file, then replace `path` with it.

    `mkstemp` always makes a new file with a unique name and mode 0o600, so a stale temporary
    file left by a crash can never lend its looser mode to the `.env`.
    """
    descriptor, temporary_name = tempfile.mkstemp(dir=path.parent, prefix=f"{path.name}.")
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(text)
        os.replace(temporary, path)
    except OSError:
        temporary.unlink(missing_ok=True)
        raise
