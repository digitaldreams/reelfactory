"""T5.1: every profile in `profiles/` loads, and the coffee-bd page takes a Bangla brief.

The Bangla brief is a fixture written here, not a video under `videos/`. The test works on a copy
of the profile and the fonts under `tmp_path`, with the real Pillow renderer, so the label's font
check is a real one.
"""

import tomllib
from pathlib import Path
from shutil import copytree

import pytest
from sample_project import SHARED_FONTS
from typer.testing import CliRunner

from reelfactory.application.checks import CHECKS
from reelfactory.application.profile_loader import load_profile
from reelfactory.cli import app
from reelfactory.domain.exit_codes import ExitCode
from reelfactory.domain.profile import PROFILE_FILES

REPO = SHARED_FONTS.parents[1]
PROFILES = REPO / "profiles"
COFFEE = PROFILES / "coffee-bd"

BANGLA_BRIEF = """+++
schema = 1
id = "bangla-test"
profile = "coffee-bd"
title = "পাহাড়ের কফি"
+++

## Scene 1
- Line: পাহাড়ের কোলে কফির লাল ফল এখন পাকা, আর সকালের কুয়াশা এখনো নামেনি।
- Picture: A coffee branch heavy with ripe red cherries, big in front, misty hills behind
- Backup: Red coffee cherries on one green branch
- Must show: Is there a coffee branch with red cherries?
- Text: কফির ফল @ ফল

## Facts and sources
| Claim | Source | Sure? |
|---|---|---|
| Coffee beans are the seeds of red cherries | https://en.wikipedia.org/wiki/Coffee_bean | yes |
"""


def profile_text_files(folder: Path) -> dict[str, str]:
    return {path: (folder / path).read_text(encoding="utf-8") for path in PROFILE_FILES}


PROFILE_FOLDERS = sorted(folder for folder in PROFILES.iterdir() if folder.is_dir())


@pytest.mark.parametrize("folder", PROFILE_FOLDERS, ids=lambda folder: folder.name)
def test_every_profile_loads(folder: Path) -> None:
    profile = load_profile(folder.name, profile_text_files(folder))

    assert profile.name == folder.name


def test_the_coffee_profile_is_bangla_with_the_bangla_font() -> None:
    settings = load_profile("coffee-bd", profile_text_files(COFFEE)).settings

    assert settings.language == "bn"
    assert settings.text.font == "fonts/HindSiliguri-Bold.ttf"


def test_b07_the_coffee_profile_has_every_check_on_with_coffees_limits() -> None:
    checks = load_profile("coffee-bd", profile_text_files(COFFEE)).settings.checks

    expected_max = {
        "words_per_voice_line": 22,
        "words_in_title": 5,
        "shots_per_video": 12,
        "labels_per_scene": 3,
        "picture_seconds": 7,
        "still_seconds": 4.5,
        "same_picture_per_video": 3,
        "same_picture_in_a_row": 2,
        "camera_moves_per_video": 11,
        "moving_scenes_per_video": 0,
        "sound_effects_per_scene": 3,
        "loudest_sound_effect": 0.6,
        "must_show_per_picture": 3,
        "library_pictures": 3,
        "scenes_with_changes": 2,
        "changing_scenes_in_a_row": 1,
        "changes_per_scene": 2,
    }
    for name, limit in expected_max.items():
        assert checks[name].on, name
        assert checks[name].max == limit, name
    assert (checks["words_per_voice_line"].min, checks["shots_per_video"].min) == (8, 10)
    assert (checks["label_seconds"].min, checks["label_before_line_end"].min) == (2, 0.5)
    assert checks["short_scene_dissolve"].min == 3
    assert checks["change_picture_seconds"].min == 1
    assert checks["flagged_words"].words == ["coffee tree"]
    assert {name for name in CHECKS if not checks[name].on} == set()


def test_b120_the_coffee_profile_exports_in_bangla_with_the_ai_label_and_its_channel() -> None:
    settings = load_profile("coffee-bd", profile_text_files(COFFEE)).settings
    export = settings.export

    assert export is not None
    assert export.ai_label is True
    assert export.made_for_kids is False
    assert export.youtube_category == 27
    assert settings.language == "bn"  # YouTube's video language (B126)
    assert export.youtube_channel_id.startswith("UC")


def test_the_coffee_reference_video_is_named_and_matched_by_the_ignore_rule() -> None:
    settings = tomllib.loads((COFFEE / "settings.toml").read_text(encoding="utf-8"))

    assert settings["review"]["reference"] == "reference/coffee-reference.mp4"
    ignore = (REPO / ".gitignore").read_text(encoding="utf-8")
    assert "profiles/*/theme/reference/*.mp4" in ignore


def test_b05_a_bangla_brief_on_the_coffee_profile_passes_check_with_no_font_warning(
    tmp_path: Path,
) -> None:
    copytree(COFFEE, tmp_path / "profiles" / "coffee-bd", ignore=lambda *_: ["reference"])
    copytree(SHARED_FONTS, tmp_path / "shared" / "fonts")
    copytree(COFFEE.parent.parent / "styles", tmp_path / "styles")
    video = tmp_path / "videos" / "bangla-test"
    video.mkdir(parents=True)
    brief = video / "brief.md"
    brief.write_text(BANGLA_BRIEF, encoding="utf-8")

    result = CliRunner().invoke(app, ["check", str(brief)])

    assert result.exit_code == ExitCode.BUILT_WITH_THINGS_TO_LOOK_AT, result.output
    assert result.output.startswith("The brief is ready")
    assert "font_cannot_draw" not in result.output
    # The one-scene brief misses coffee's 10 to 12 shots, and is calm (README 135).
    assert "shots_per_video" in result.output
    assert "no_effect_change_or_sound" in result.output
    warning_lines = [line for line in result.output.splitlines() if line.startswith("- ")]
    assert len(warning_lines) == 2, result.output


def test_coffee_has_the_slides_and_keeps_its_push_in_and_still() -> None:
    camera = load_profile("coffee-bd", profile_text_files(COFFEE)).settings.camera

    assert camera.default == "slow push in"
    assert set(camera.moves) == {
        "slow push in",
        "still",
        "pull back",
        "pan right",
        "pan left",
        "tilt up",
        "tilt down",
        "crane",
    }
    push = camera.moves["slow push in"]
    assert (push.zoom_from, push.zoom_to, push.seconds) == (1.1, 1.2, 3)
    assert (push.across_from, push.across_to, push.down_from, push.down_to) == (0.5,) * 4
    assert camera.still_move_name() == "still"
    for name in ("pull back", "pan right", "pan left", "tilt up", "tilt down", "crane"):
        assert not camera.moves[name].is_still, name
    assert camera.moves["pan right"].across_to > camera.moves["pan right"].across_from
    assert camera.moves["pan left"].across_to < camera.moves["pan left"].across_from
    assert camera.moves["tilt up"].down_to < camera.moves["tilt up"].down_from
    assert camera.moves["tilt down"].down_to > camera.moves["tilt down"].down_from


def test_b135_the_coffee_profile_numbers_its_thumbnails_at_the_top_right() -> None:
    numbered = load_profile("coffee-bd", profile_text_files(COFFEE)).settings.thumbnail_number

    assert numbered is not None
    assert (numbered.size, numbered.from_right, numbered.from_top) == (140, 60, 60)
