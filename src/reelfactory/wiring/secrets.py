"""Reads the project's secrets (API keys) from its `.env` file and the environment (README 104).

Only the wiring reads them; an adapter that needs a key is handed it. The keys never go into a
profile, a job or a message.
"""

import os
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
