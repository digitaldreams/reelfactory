"""The project's fixed folder names and the lookup order built from them (architecture section 3).

This is the one place that knows where things live, so the profile loader's messages and
every project files adapter agree, and the order is written once.
"""

from pathlib import Path

PROFILES_FOLDER = "profiles"
THEME_FOLDER = "theme"
SHARED_FOLDER = "shared"


def profile_folder(profile_name: str) -> Path:
    """The profile's folder, relative to the project's root."""
    return Path(PROFILES_FOLDER) / profile_name


def asset_places(root: Path, video_folder: Path, profile_name: str) -> tuple[Path, ...]:
    """The folders to look in for an asset, best first: video, page theme, then `shared/`.

    The first match wins, so a video or a page can override a global asset.
    """
    return (
        video_folder,
        root / profile_folder(profile_name) / THEME_FOLDER,
        root / SHARED_FOLDER,
    )
