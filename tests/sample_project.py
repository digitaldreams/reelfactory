"""A small real project on disk for the CLI and wiring tests: the sample profile and one brief.

Tests import this module by its plain name: pytest puts the `tests` folder on the path.
"""

from pathlib import Path
from shutil import copytree

SAMPLE_PROFILE = Path(__file__).parents[1] / "profiles" / "sample"
SHARED_FONTS = Path(__file__).parents[1] / "shared" / "fonts"

# Eight to twenty-two words, so the sample profile's voice-line check has nothing to say.
GOOD_LINE = "The morning mist lies over the quiet green hills of the coffee farm."
SHORT_LINE = "Too short."

FRONT = '+++\nschema = 1\nid = "demo"\nprofile = "sample"\ntitle = "Coffee hills"\n+++\n\n'
FACTS = (
    "## Facts and sources\n| Claim | Source | Sure? |\n|---|---|---|\n"
    "| Coffee grows in hills. | https://example.com/coffee | yes |\n"
)


def all_fake_settings() -> str:
    """The sample profile's settings with every port on its fake.

    Then a test can add fake-only options, such as `not_ready`, to any port.
    """
    text = (SAMPLE_PROFILE / "settings.toml").read_text(encoding="utf-8")
    for port, real in (("notifier", "terminal"), ("text_normalizer", "english")):
        real_choice = f'[adapters.{port}]\nuse = "{real}"'
        assert real_choice in text  # the replace finds its place, or this helper does nothing
        text = text.replace(real_choice, f'[adapters.{port}]\nuse = "fake"')
    return text


def brief_text(lines: list[str], front: str = FRONT) -> str:
    """A brief with one scene per line: the first has a supplied image, the others a picture."""
    text = front
    for number, line in enumerate(lines, start=1):
        text += f"## Scene {number}\n- Line: {line}\n"
        text += "- Image: input/ship.png\n" if number == 1 else f"- Picture: Hills, view {number}\n"
        text += "\n"
    return text + FACTS


def build_project(
    root: Path,
    lines: list[str] | None = None,
    settings: str | None = None,
    front: str = FRONT,
) -> Path:
    """Make a project under `root` and return the path of its brief, `videos/demo/brief.md`."""
    copytree(SAMPLE_PROFILE, root / "profiles" / "sample")
    copytree(SHARED_FONTS, root / "shared" / "fonts")
    if settings is not None:
        (root / "profiles" / "sample" / "settings.toml").write_text(settings, encoding="utf-8")
    video_folder = root / "videos" / "demo"
    (video_folder / "input").mkdir(parents=True)
    (video_folder / "input" / "ship.png").write_bytes(b"a picture")
    brief = video_folder / "brief.md"
    brief.write_text(brief_text([GOOD_LINE] if lines is None else lines, front), encoding="utf-8")
    return brief
