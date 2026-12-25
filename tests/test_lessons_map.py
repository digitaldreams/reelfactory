"""T5.2: the coffee-bd studio guide and the lesson map (B100, B101).

The files are read from this repository only. The old coffee project's own `LESSONS.md` is not read
here: its numbers are written down once, below, as the ranges it uses.
"""

import re
from pathlib import Path

from sample_project import SHARED_FONTS

from reelfactory.adapters.fakes.project_files import FakeProjectFiles
from reelfactory.adapters.fakes.renderer import FakeRenderer
from reelfactory.application.brief_reader import read_brief
from reelfactory.application.checks import CHECKS
from reelfactory.application.profile_loader import load_profile
from reelfactory.application.validate import run_validate
from reelfactory.domain.profile import PROFILE_FILES

REPO = SHARED_FONTS.parents[1]
COFFEE = REPO / "profiles" / "coffee-bd"

# The coffee project numbered its lessons in sections and left the numbers between sections free.
LESSON_RANGES = (range(1, 21), range(30, 35), range(50, 86))
EXPECTED_LESSONS = [f"L{number:02d}" for numbers in LESSON_RANGES for number in numbers]

TEMPLATE_START = "<!-- brief-template:start -->"
TEMPLATE_END = "<!-- brief-template:end -->"
VERDICT_HEADER = "| Date | Video | Owner's verdict | What the next brief does differently |"


def guide_text() -> str:
    return (COFFEE / "guide.md").read_text(encoding="utf-8")


def lesson_rows() -> dict[str, tuple[str, str]]:
    """Each L number of the map with its rule and its `where` cell."""
    rows: dict[str, tuple[str, str]] = {}
    for line in (COFFEE / "lessons.md").read_text(encoding="utf-8").splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) == 3 and re.fullmatch(r"L\d\d", cells[0]):
            assert cells[0] not in rows, f"{cells[0]} is in the map twice"
            rows[cells[0]] = (cells[1], cells[2])
    return rows


def heading_text(line: str) -> str:
    """A heading without its # marks and its section number ("## 4. Spoken Bangla")."""
    return re.sub(r"^\d+\.\s*", "", line.lstrip("#").strip())


def guide_headings() -> set[str]:
    return {heading_text(line) for line in guide_text().splitlines() if line.startswith("#")}


def lesson_homes(where: str) -> list[tuple[str, str]]:
    """The (kind, value) pairs of a `where` cell such as "check: label_seconds; guide: Sound"."""
    homes: list[tuple[str, str]] = []
    for part in where.split(";"):
        kind, separator, value = part.partition(":")
        assert separator, f"'{part}' is not 'kind: value'"
        homes.append((kind.strip(), value.strip()))
    return homes


def guide_rule_lines(lesson: str) -> dict[str, str]:
    """The guide's text under each heading, for the headings whose text names the lesson."""
    headings: dict[str, list[str]] = {}
    heading = ""
    for line in guide_text().splitlines():
        if line.startswith("#"):
            heading = heading_text(line)
            headings[heading] = []
        elif heading:
            headings[heading].append(line)
    texts = {name: "\n".join(lines) for name, lines in headings.items()}
    return {name: text for name, text in texts.items() if lesson in text}


def test_b100_every_lesson_number_is_in_the_map_with_no_gap() -> None:
    """B100: L01 to L20, L30 to L34 and L50 to L85 each have one row."""
    assert sorted(lesson_rows()) == EXPECTED_LESSONS


def test_b100_every_lesson_has_a_rule_and_a_home() -> None:
    """B100: no row has an empty rule or an empty where."""
    for lesson, (rule, where) in lesson_rows().items():
        assert rule, f"{lesson} has no rule"
        assert where, f"{lesson} has no where"
        for kind, value in lesson_homes(where):
            assert value, f"{lesson}: '{kind}' names nothing"


def test_b100_every_named_check_is_known_and_on_in_coffee() -> None:
    """B100: a lesson that says "check" names an engine check that coffee-bd switches on."""
    files = {name: (COFFEE / name).read_text(encoding="utf-8") for name in PROFILE_FILES}
    profile_checks = load_profile("coffee-bd", files).settings.checks
    for lesson, (_, where) in lesson_rows().items():
        for kind, value in lesson_homes(where):
            if kind == "check":
                assert value in CHECKS, f"{lesson}: '{value}' is not an engine check"
                assert value in profile_checks, f"{lesson}: coffee-bd has no '{value}'"
                assert profile_checks[value].on, f"{lesson}: '{value}' is off in coffee-bd"


def test_b100_every_named_guide_rule_is_in_the_guide_with_its_number() -> None:
    """B100: a lesson that says "guide" names a heading that holds the L number."""
    for lesson, (_, where) in lesson_rows().items():
        for kind, value in lesson_homes(where):
            if kind != "guide":
                continue
            assert value in guide_headings(), f"{lesson}: the guide has no heading '{value}'"
            named = guide_rule_lines(lesson)
            assert value in named, f"{lesson} is not under '{value}' in the guide"


def test_b100_every_named_prompt_exists_and_the_other_homes_are_known() -> None:
    """B100: a prompt is a file of the profile; an engine home is a B number that exists."""
    behaviour = (REPO / "docs" / "behaviour.md").read_text(encoding="utf-8")
    for lesson, (_, where) in lesson_rows().items():
        for kind, value in lesson_homes(where):
            if kind == "prompt":
                assert (COFFEE / "prompts" / value).is_file(), f"{lesson}: no prompt '{value}'"
            elif kind == "engine":
                assert re.fullmatch(r"B\d\d\d?", value), f"{lesson}: '{value}' is not a B number"
                assert f"| {value} |" in behaviour, f"{lesson}: {value} is not in docs/behaviour.md"
            else:
                assert kind in {"check", "guide", "not taken"}, f"{lesson}: unknown home '{kind}'"


def test_b101_the_guide_has_the_verdict_table() -> None:
    """B101: the guide holds the verdict table, with its header, ready to grow."""
    lines = guide_text().splitlines()

    assert VERDICT_HEADER in lines
    assert lines[lines.index(VERDICT_HEADER) + 1].startswith("|---")


def template_text() -> str:
    """The brief inside the guide, without its two code fence lines."""
    between = guide_text().split(TEMPLATE_START)[1].split(TEMPLATE_END)[0].strip()
    return "\n".join(between.splitlines()[1:-1]) + "\n"


def test_the_guide_template_reads_with_the_real_brief_reader() -> None:
    """The brief template in the guide is a brief the engine reads without error."""
    brief = read_brief(template_text())

    assert brief.profile == "coffee-bd"
    assert len(brief.scenes) >= 3


def test_the_guide_template_passes_the_real_validator_with_two_known_warnings() -> None:
    """The template has no error. It has fewer than 10 shots, and it is a calm reel."""
    root = Path("/project")
    project = {
        root / "profiles" / "coffee-bd" / name: (COFFEE / name).read_bytes()
        for name in PROFILE_FILES
    }
    project[root / "shared" / "fonts" / "HindSiliguri-Bold.ttf"] = b"font"
    files = FakeProjectFiles(root, project)
    profile = load_profile("coffee-bd", files.read_profile("coffee-bd"))
    video_folder = root / "videos" / "12-hill-coffee"

    warnings = run_validate(
        read_brief(template_text()), profile, video_folder, files, FakeRenderer()
    )

    assert {warning.check for warning in warnings} == {
        "shots_per_video",
        "no_effect_change_or_sound",
    }


def test_the_limits_in_the_guide_match_the_profile() -> None:
    """Each numbered limit the guide's tables state is the one in `settings.toml`."""
    files = {name: (COFFEE / name).read_text(encoding="utf-8") for name in PROFILE_FILES}
    checks = load_profile("coffee-bd", files).settings.checks
    guide = guide_text()
    stated = [
        "| Words in one voice line | 8 to 22",
        "| Words in the title | at most 5",
        "| Scenes (shots) in the video | 10 to 12",
        "| Labels in one scene | at most 3",
        "| Must show questions in one scene | at most 3",
        "| Scenes with a Motion line | none",
        "| Library pictures (`Image` from theme or shared) | at most 3",
        "| Scenes with a special move (pull back, pan, tilt, crane) | at most 4",
        "| Scenes with a crane | at most 1",
        "| A pan or tilt straight after its opposite (pan left, pan right; tilt up, tilt down)",
        "| Scenes whose camera moves (zoom or slide) | at most 11",
        "| One picture held over scenes | at most 7 seconds",
        "| Nothing changing (no camera move, no Motion) | at most 4.5 seconds",
        "| A label on screen | at least 2 seconds, and it starts at least 0.5",
        "| A scene under 3 seconds",
        "| Sound effects in one scene / loudest | at most 3 / level 0.6",
        "| The video's length | at most 80 seconds",
    ]
    for text in stated:
        assert text in guide, text
    assert (checks["words_per_voice_line"].min, checks["words_per_voice_line"].max) == (8, 22)
    assert checks["words_in_title"].max == 5
    assert (checks["shots_per_video"].min, checks["shots_per_video"].max) == (10, 12)
    assert checks["labels_per_scene"].max == 3
    assert checks["must_show_per_picture"].max == 3
    assert checks["moving_scenes_per_video"].max == 0
    assert checks["library_pictures"].max == 3
    assert checks["camera_moves_per_video"].max == 11
    assert checks["special_moves_per_video"].max == 4
    assert checks["cranes_per_video"].max == 1
    assert checks["opposite_moves_in_a_row"].words == ["pan left, pan right", "tilt up, tilt down"]
    assert checks["picture_seconds"].max == 7
    assert checks["still_seconds"].max == 4.5
    assert (checks["label_seconds"].min, checks["label_before_line_end"].min) == (2, 0.5)
    assert checks["short_scene_dissolve"].min == 3
    assert (checks["sound_effects_per_scene"].max, checks["loudest_sound_effect"].max) == (3, 0.6)
    assert checks["video_seconds"].max == 80


def test_the_guide_names_every_camera_move_in_the_settings() -> None:
    """The guide's Camera field row and the profile's camera moves name the same moves (T13.3)."""
    files = {name: (COFFEE / name).read_text(encoding="utf-8") for name in PROFILE_FILES}
    moves = set(load_profile("coffee-bd", files).settings.camera.moves)
    row = next(line for line in guide_text().splitlines() if line.startswith("| `Camera` | `"))
    names_in_row = set(re.findall(r"`([^`]+)`", row)) - {"Camera"}
    assert names_in_row == moves
