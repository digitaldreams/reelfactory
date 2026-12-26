"""T18.6 (README 147): with `when_painter_changes = "keep"`, a new painter keeps finished pictures.

The first tests run a whole reel on fakes, with a scene that changes in steps, save the job on
disk, and run it again with another painter or changer. "repaint" beside them shows that the same
change paints again, so "keep" cannot pass by accident.
"""

from pathlib import Path
from typing import Literal

import pytest
from factory_line import FACTS, FRONT, HOOK_PAINTS, SAMPLE, FactoryLine, sample_profile

from reelfactory.adapters.local_disk import LocalDiskJobStore
from reelfactory.application.brief_reader import read_brief
from reelfactory.application.made_from import same_apart_from
from reelfactory.application.profile_loader import load_profile
from reelfactory.domain.errors import ProfileWrongError
from reelfactory.domain.job import Job, Station
from reelfactory.domain.profile import PROFILE_FILES, Profile, ToolPort

LINE = "The grounds sink and soon clear coffee is left."
BRIEF = (
    FRONT
    + f"## Scene 1\n- Line: {LINE}\n- Picture: A bowl of cloudy coffee\n"
    + "- Change: The grounds lie at the bottom @ sink\n\n"
    + f"## Scene 2\n- Line: {LINE}\n- Picture: A cup on a table\n\n"
    + FACTS
)
RED = (200, 30, 30)
CHANGE_FILE = "pictures/scene-1-change-1-1.png"
Policy = Literal["repaint", "keep"]


def page(
    policy: Policy,
    painter: str = "fake",
    painter_options: dict[str, object] | None = None,
    changer: str = "fake",
    changer_options: dict[str, object] | None = None,
) -> Profile:
    """The sample page with this policy, painter and changer; the options are plain values."""
    base = sample_profile()
    adapters = dict(base.settings.adapters)
    adapters[ToolPort.IMAGE_GENERATOR] = adapters[ToolPort.IMAGE_GENERATOR].model_copy(
        update={"use": painter, "options": painter_options or {}}
    )
    adapters[ToolPort.PICTURE_CHANGER] = adapters[ToolPort.PICTURE_CHANGER].model_copy(
        update={"use": changer, "options": changer_options or {}}
    )
    pictures = base.settings.pictures.model_copy(update={"when_painter_changes": policy})
    settings = base.settings.model_copy(update={"adapters": adapters, "pictures": pictures})
    return base.model_copy(update={"settings": settings})


def line_on(root: Path, profile: Profile) -> FactoryLine:
    """A factory line on the same disk, with the job saved to `job.json` and the change visible."""
    line = FactoryLine(root, profile)
    line.job_store = LocalDiskJobStore()
    line.picture_inspector.paint_top(line.video_folder / CHANGE_FILE, RED)
    line.files.write_text(line.video_folder, line.brief_path, BRIEF)
    return line


def work_asked(line: FactoryLine) -> dict[str, int]:
    """How many times each tool that makes or draws was asked."""
    return {
        "painter": len(line.painter.calls),
        "changer": len(line.changer.calls),
        "checker": len(line.vision.calls),
        "voice": len(line.synthesizer.calls),
        "renderer": len(line.renders),
    }


NOTHING = {"painter": 0, "changer": 0, "checker": 0, "voice": 0, "renderer": 0}


def finished_reel(root: Path, policy: Policy = "keep") -> bytes:
    """Run the whole reel once with the first painter; the saved job's bytes."""
    first = line_on(root, page(policy, "painter-one", {"size": 1}, "changer-one"))
    first.run()
    assert work_asked(first)["painter"] > 0
    assert work_asked(first)["changer"] > 0
    return (first.video_folder / "job.json").read_bytes()


OTHER_PAINTERS = {
    "another painter": page("keep", "painter-two", {"size": 1}, "changer-one"),
    "one changed painter option": page("keep", "painter-one", {"size": 2}, "changer-one"),
    "another changer": page("keep", "painter-one", {"size": 1}, "changer-two"),
    "one changed changer option": page(
        "keep", "painter-one", {"size": 1}, "changer-one", {"steps": 9}
    ),
    "both changed": page("keep", "painter-two", {"size": 2}, "changer-two", {"steps": 9}),
}


@pytest.mark.parametrize("other", OTHER_PAINTERS.values(), ids=OTHER_PAINTERS.keys())
def test_147_a_finished_reel_run_again_with_other_painter_options_and_keep_makes_nothing(
    tmp_path: Path, other: Profile
) -> None:
    saved = finished_reel(tmp_path)
    again = line_on(tmp_path, other)

    again.run()

    assert work_asked(again) == NOTHING
    assert (again.video_folder / "job.json").read_bytes() == saved


def test_147_the_way_back_to_the_first_painter_also_makes_nothing(tmp_path: Path) -> None:
    saved = finished_reel(tmp_path)
    for other in (OTHER_PAINTERS["both changed"], page("keep", "painter-one", {"size": 1})):
        again = line_on(tmp_path, other)

        again.run()

        assert work_asked(again) == NOTHING
        assert (again.video_folder / "job.json").read_bytes() == saved


def test_147_with_repaint_the_same_other_painter_paints_everything_again(tmp_path: Path) -> None:
    finished_reel(tmp_path, "repaint")
    again = line_on(tmp_path, page("repaint", "painter-two", {"size": 1}, "changer-one"))

    again.run()

    assert work_asked(again)["painter"] > 0
    assert work_asked(again)["renderer"] > 0


def test_147_with_repaint_a_changed_changer_alone_makes_the_change_again(tmp_path: Path) -> None:
    finished_reel(tmp_path, "repaint")
    again = line_on(tmp_path, page("repaint", "painter-one", {"size": 1}, "changer-two"))

    again.run()

    assert work_asked(again)["painter"] == 0
    assert work_asked(again)["changer"] > 0


def test_147_the_setting_itself_is_in_no_made_from(tmp_path: Path) -> None:
    saved = finished_reel(tmp_path, "repaint")
    for policy in ("keep", "repaint"):
        again = line_on(tmp_path, page(policy, "painter-one", {"size": 1}, "changer-one"))

        again.run()

        assert work_asked(again) == NOTHING
        assert (again.video_folder / "job.json").read_bytes() == saved


# --- what still paints again with "keep" ---


def test_147_with_keep_changed_words_paint_again_with_the_new_painter(tmp_path: Path) -> None:
    finished_reel(tmp_path)
    again = line_on(tmp_path, page("keep", "painter-two", {"size": 1}, "changer-one"))
    again.files.write_text(
        again.video_folder, again.brief_path, BRIEF.replace("A cup on a table", "A teapot")
    )

    again.run()

    asked = [call.arguments[0] for call in again.painter.calls]
    assert asked == ["A teapot"]


def test_147_with_keep_a_changed_style_paints_again_with_the_new_painter(tmp_path: Path) -> None:
    finished_reel(tmp_path)
    other = page("keep", "painter-two", {"size": 1}, "changer-one")
    other = other.model_copy(update={"picture_style": "Oil paint, dark."})
    again = line_on(tmp_path, other)

    again.run()

    assert work_asked(again)["painter"] > 0


def test_147_a_deleted_picture_file_is_painted_again_by_the_new_painter(tmp_path: Path) -> None:
    finished_reel(tmp_path)
    again = line_on(tmp_path, page("keep", "painter-two", {"size": 1}, "changer-one"))
    (again.video_folder / "pictures" / "scene-2-1.png").unlink()

    again.run()

    assert [call.arguments[0] for call in again.painter.calls] == ["A cup on a table"]
    assert work_asked(again)["changer"] == 0
    saved = Job.model_validate_json((again.video_folder / "job.json").read_bytes())
    record = saved.record_for(2, Station.PICTURES)
    assert record is not None
    assert record.made_from["adapter.image_generator"].startswith("painter-two")


def test_147_a_deleted_pictures_folder_paints_every_picture_again_by_the_new_painter(
    tmp_path: Path,
) -> None:
    finished_reel(tmp_path)
    again = line_on(tmp_path, page("keep", "painter-two", {"size": 1}, "changer-one"))
    folder = again.video_folder / "pictures"
    for file in folder.iterdir():
        file.unlink()
    folder.rmdir()

    again.run()

    assert work_asked(again)["painter"] > 0
    assert work_asked(again)["changer"] > 0


def test_147_a_new_painter_and_changer_with_a_changed_checker_check_again_and_paint_nothing(
    tmp_path: Path,
) -> None:
    """Only the painter's keys are ignored: the vision model's keeps its meaning.

    The checker's change rewrites the Pictures record, so the changed pictures are kept by
    their notes, and these notes must ignore the new changer too.
    """
    finished_reel(tmp_path)
    other = page("keep", "painter-two", {"size": 2}, "changer-two", {"steps": 9})
    adapters = dict(other.settings.adapters)
    checker = adapters[ToolPort.VISION_MODEL]
    adapters[ToolPort.VISION_MODEL] = checker.model_copy(update={"options": {"effort": "high"}})
    other = other.model_copy(
        update={"settings": other.settings.model_copy(update={"adapters": adapters})}
    )
    again = line_on(tmp_path, other)

    again.run()

    assert work_asked(again)["painter"] == 0
    assert work_asked(again)["changer"] == 0
    assert work_asked(again)["checker"] > 0


def test_147_all_files_of_one_scene_deleted_are_painted_again_by_the_new_painter_only(
    tmp_path: Path,
) -> None:
    """Scene 1 has four options, a change and notes: `pictures/scene-1-*` covers all of them."""
    finished_reel(tmp_path)
    again = line_on(tmp_path, page("keep", "painter-two", {"size": 1}, "changer-one"))
    folder = again.video_folder / "pictures"
    (folder / "scene-10-1.png").write_bytes(b"another scene")  # never matched by scene-1-*
    scene_files = sorted(folder.glob("scene-1-*"))
    assert [file.name for file in scene_files if file.suffix == ".png"] != []
    assert (folder / "scene-1-1.png.json") in scene_files
    assert (folder / CHANGE_FILE.split("/")[1]) in scene_files
    assert (folder / "scene-10-1.png") not in scene_files
    for file in scene_files:
        file.unlink()

    again.run()

    asked = {call.arguments[0] for call in again.painter.calls}
    assert asked == {"A bowl of cloudy coffee"}
    assert len(again.painter.calls) == HOOK_PAINTS
    assert work_asked(again)["changer"] > 0
    saved = Job.model_validate_json((again.video_folder / "job.json").read_bytes())
    record = saved.record_for(1, Station.PICTURES)
    assert record is not None
    assert record.made_from["adapter.image_generator"].startswith("painter-two")


# --- a stopped run, an old job, a supplied image ---


def test_147_a_run_stopped_before_its_records_were_saved_keeps_its_pictures_by_their_notes(
    tmp_path: Path,
) -> None:
    first = line_on(tmp_path, page("keep", "painter-one", {"size": 1}, "changer-one"))
    job = first.pictures.run(Job(brief=read_brief(BRIEF)))
    assert job.records  # the pictures are painted; only their records are never saved
    again = line_on(tmp_path, page("keep", "painter-two", {"size": 1}, "changer-one"))

    new_job = again.pictures.run(Job(brief=read_brief(BRIEF)))

    assert again.painter.calls == []
    record = new_job.record_for(2, Station.PICTURES)
    assert record is not None
    assert "painter-two" in record.made_from["adapter.image_generator"]


def test_147_a_job_saved_before_this_task_makes_nothing_again(tmp_path: Path) -> None:
    """The setting adds no key, so a job with the old keys is the same job as today's."""
    saved = finished_reel(tmp_path, "repaint")
    first = Job.model_validate_json(saved)
    assert all("when_painter_changes" not in key for r in first.records for key in r.made_from)
    again = line_on(tmp_path, page("repaint", "painter-one", {"size": 1}, "changer-one"))

    again.run()

    assert work_asked(again) == NOTHING
    assert (again.video_folder / "job.json").read_bytes() == saved


def test_147_a_kept_run_with_a_supplied_image_scene_makes_nothing(tmp_path: Path) -> None:
    line = line_on(tmp_path, page("keep"))
    (line.video_folder / "ship.jpg").write_bytes(b"ship")
    text = BRIEF.replace("- Picture: A cup on a table", "- Image: ship.jpg")
    line.files.write_text(line.video_folder, line.brief_path, text)
    line.run()
    saved = (line.video_folder / "job.json").read_bytes()
    again = line_on(tmp_path, page("keep", "painter-two"))
    again.files.write_text(again.video_folder, again.brief_path, text)

    again.run()

    assert work_asked(again) == NOTHING
    assert (again.video_folder / "job.json").read_bytes() == saved


# --- the one comparison and the setting ---


def test_147_the_comparison_ignores_exactly_one_key_whether_different_or_missing() -> None:
    first = {"painter": "a", "words": "x"}

    assert same_apart_from(first, {"painter": "b", "words": "x"}, "painter")
    assert same_apart_from(first, {"words": "x"}, "painter")
    assert same_apart_from({"words": "x"}, first, "painter")
    assert not same_apart_from(first, {"painter": "a", "words": "y"}, "painter")
    assert not same_apart_from(first, {"painter": "a"}, "painter")
    assert not same_apart_from(first, {"painter": "b", "words": "x"}, None)
    assert not same_apart_from(first, {"painter": "a", "words": "x", "more": "1"}, "painter")


def test_147_the_setting_defaults_to_repaint() -> None:
    assert sample_profile().settings.pictures.when_painter_changes == "repaint"


def test_147_another_word_than_repaint_or_keep_is_a_clear_profile_error() -> None:
    texts = {path: (SAMPLE / path).read_text() for path in PROFILE_FILES}
    texts["settings.toml"] = texts["settings.toml"].replace(
        "[pictures]\noptions = 4", '[pictures]\noptions = 4\nwhen_painter_changes = "sometimes"'
    )

    with pytest.raises(ProfileWrongError, match="when_painter_changes"):
        load_profile("sample", texts)
