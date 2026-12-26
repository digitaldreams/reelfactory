"""T18.7: coffee-bd paints with ComfyUI, the painted page still with Draw Things (README 146, 147).

The pages' real settings files are read. Building an adapter starts nothing, so no program runs.
The options shown as comments in coffee-bd's ComfyUI tables are read back and compared with the
adapters' real options, so the comments cannot go stale.
"""

import inspect
import re
import tomllib

from sample_project import SHARED_FONTS

from reelfactory.adapters.comfyui import ComfyUiImageGenerator, ComfyUiPictureChanger
from reelfactory.adapters.drawthings import DrawThingsImageGenerator
from reelfactory.application.profile_loader import load_profile
from reelfactory.domain.profile import PROFILE_FILES, Profile
from reelfactory.wiring.adapters import build_tools

REPO = SHARED_FONTS.parents[1]
COFFEE = REPO / "profiles" / "coffee-bd"
SETTINGS = COFFEE / "settings.toml"


def page_profile(page: str) -> Profile:
    folder = REPO / "profiles" / page
    files = {path: (folder / path).read_text(encoding="utf-8") for path in PROFILE_FILES}
    return load_profile(page, files)


def commented_options(table: str) -> dict[str, object]:
    """The `# key = value` lines under `# [adapters.<table>.options]`, read as TOML."""
    lines = SETTINGS.read_text(encoding="utf-8").splitlines()
    header = f"# [adapters.{table}.options]"
    assert header in lines, f"{header} is not in coffee-bd's settings"
    options: dict[str, object] = {}
    for line in lines[lines.index(header) + 1 :]:
        found = re.fullmatch(r"# (\w+ = .+)", line)
        if found is None:
            break
        options.update(tomllib.loads(found.group(1)))
    assert options, f"no commented options under {header}"
    return options


def real_defaults(adapter: type) -> dict[str, object]:
    """The adapter's options with their defaults; `sleep` is for tests only."""
    parameters = inspect.signature(adapter).parameters
    return {name: p.default for name, p in parameters.items() if name != "sleep"}


def test_t18_7_coffee_bd_builds_the_comfyui_painter_and_changer() -> None:
    tools = build_tools(page_profile("coffee-bd"))

    assert isinstance(tools.image_generator, ComfyUiImageGenerator)
    assert isinstance(tools.picture_changer, ComfyUiPictureChanger)


def test_147_coffee_bd_keeps_finished_pictures_when_the_painter_changes() -> None:
    profile = page_profile("coffee-bd")

    assert profile.settings.pictures.when_painter_changes == "keep"


def test_t18_7_the_painted_page_still_builds_draw_things_and_has_no_changer() -> None:
    """The page never had a picture changer (README 134), so there is none to build."""
    tools = build_tools(page_profile("painted"))

    assert isinstance(tools.image_generator, DrawThingsImageGenerator)
    assert tools.picture_changer is None


def test_t18_7_the_painted_page_does_not_keep_pictures_across_painters() -> None:
    assert page_profile("painted").settings.pictures.when_painter_changes == "repaint"


def test_t18_7_the_painters_commented_options_are_real_with_their_real_defaults() -> None:
    shown = commented_options("image_generator")

    assert shown == real_defaults(ComfyUiImageGenerator)


def test_t18_7_the_changers_commented_options_are_real_with_their_real_defaults() -> None:
    shown = commented_options("picture_changer")
    real = real_defaults(ComfyUiPictureChanger)

    assert shown == real
    assert "width" not in shown
