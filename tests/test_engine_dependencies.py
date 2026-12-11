"""B35: voice and model libraries run as separate programs, never as engine dependencies.

The engine's dependencies are listed in full. A new one needs a decision in the README first,
then its name added here. No HTTP library either (decision 47): local servers are reached with
Python's built-in web client.
"""

import re
import tomllib
from pathlib import Path

PYPROJECT = Path(__file__).parents[1] / "pyproject.toml"
# Decision 88 added numpy and opencv-python-headless, for the motion adapter only.
ALLOWED_DEPENDENCIES = {
    "numpy",
    "opencv-python-headless",
    "pillow",
    "pydantic",
    "pydantic-settings",
    "typer",
}


def dependency_names() -> set[str]:
    project = tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))["project"]
    names = set()
    for entry in project["dependencies"]:
        leading_name = re.match(r"[A-Za-z0-9._-]+", entry)
        assert leading_name is not None, f"cannot read the dependency '{entry}'"
        names.add(leading_name.group().lower())
    return names


def test_b35_the_engine_depends_on_nothing_beyond_the_decided_list() -> None:
    assert dependency_names() == ALLOWED_DEPENDENCIES
