"""The sample profile's files as text, shared by the tests that load a profile."""

from pathlib import Path

from reelfactory.domain.profile import PROFILE_FILES

SAMPLE_FOLDER = Path(__file__).parents[2] / "profiles" / "sample"


def sample_files() -> dict[str, str]:
    return {path: (SAMPLE_FOLDER / path).read_text(encoding="utf-8") for path in PROFILE_FILES}
