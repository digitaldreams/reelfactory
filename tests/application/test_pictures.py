"""Tests for the Pictures station: B23 and B90 (station side)."""

from pathlib import Path

import pytest

from reelfactory.adapters.fakes import FakeImageGenerator, FakeProjectFiles
from reelfactory.adapters.local_disk.project_files import LocalDiskProjectFiles
from reelfactory.application.brief_reader import read_brief
from reelfactory.application.intake import run_intake
from reelfactory.application.pictures import PicturesStation
from reelfactory.application.profile_loader import load_profile
from reelfactory.application.station import StationRunner
from reelfactory.domain.errors import BriefWrongError, NothingUsableError
from reelfactory.domain.job import Job, Station
from reelfactory.domain.profile import PROFILE_FILES, Profile

SAMPLE = Path(__file__).parents[2] / "profiles" / "sample"
FRONT = '+++\nschema = 1\nid = "demo"\nprofile = "sample"\ntitle = "T"\n+++\n\n'


def scenes(*picture_lines: str) -> str:
    return FRONT + "".join(
        f"## Scene {number}\n- Line: Line {number}.\n{picture_line}\n"
        for number, picture_line in enumerate(picture_lines, start=1)
    )


class Setup:
    """A project in a temporary folder, a profile and the fake painter the station uses."""

    def __init__(self, root: Path) -> None:
        project = {
            root / "profiles" / "sample" / path: (SAMPLE / path).read_bytes()
            for path in PROFILE_FILES
        }
        project[root / "videos" / "demo" / "ship.jpg"] = b"ship"
        self.files = FakeProjectFiles(root, project)
        self.video_folder = root / "videos" / "demo"
        self.profile = load_profile("sample", self.files.read_profile("sample"))
        self.painter = FakeImageGenerator()

    def station(self, profile: Profile | None = None) -> PicturesStation:
        return PicturesStation(self.painter, profile or self.profile, self.video_folder, self.files)


@pytest.fixture
def setup(tmp_path: Path) -> Setup:
    return Setup(tmp_path)


def test_b23_a_brief_with_only_supplied_images_makes_no_image_generator_call(
    setup: Setup,
) -> None:
    job = run_intake(scenes("- Image: ship.jpg", "- Image: ship.jpg"))

    result = setup.station().run(job)

    assert setup.painter.calls == []
    record = result.record_for(1, Station.PICTURES)
    assert record is not None
    assert record.result == "ship.jpg"
    assert "file.ship.jpg" in record.made_from


def test_a_description_makes_one_picture_the_asset_lookup_finds(
    setup: Setup, tmp_path: Path
) -> None:
    result = setup.station().run(run_intake(scenes("- Picture: A ship")))

    assert len(setup.painter.calls) == 1
    call = setup.painter.calls[0]
    assert call.arguments == (
        "A ship",
        setup.profile.picture_style,
        setup.video_folder / "pictures" / "scene-1.png",
    )
    record = result.record_for(1, Station.PICTURES)
    assert record is not None
    assert record.result == "pictures/scene-1.png"
    on_disk = LocalDiskProjectFiles(tmp_path)
    found = on_disk.find_asset(record.result, setup.video_folder, "sample")
    assert found == setup.video_folder / record.result


def test_b90_station_side_the_second_run_on_the_same_job_calls_no_tool(setup: Setup) -> None:
    job = run_intake(scenes("- Picture: A ship", "- Image: ship.jpg"))
    first = setup.station().run(job)
    calls_after_first = len(setup.painter.calls)

    second = setup.station().run(first)

    assert len(setup.painter.calls) == calls_after_first == 1
    assert second == first


def test_b90_station_side_a_changed_description_makes_only_that_picture_again(
    setup: Setup,
) -> None:
    first = setup.station().run(run_intake(scenes("- Picture: A ship", "- Picture: A boat")))
    changed = Job(brief=read_brief(scenes("- Picture: A ship", "- Picture: A big boat")))
    changed = changed.model_copy(update={"records": first.records})

    setup.station().run(changed)

    assert [call.arguments[0] for call in setup.painter.calls] == ["A ship", "A boat", "A big boat"]


def test_b90_station_side_a_changed_style_prompt_makes_the_picture_again(setup: Setup) -> None:
    job = setup.station().run(run_intake(scenes("- Picture: A ship")))
    new_style = setup.profile.model_copy(update={"picture_style": "Oil paint, dark."})

    setup.station(new_style).run(job)

    assert [call.arguments[1] for call in setup.painter.calls] == [
        setup.profile.picture_style,
        "Oil paint, dark.",
    ]


def test_b90_station_side_a_changed_supplied_file_is_seen(setup: Setup) -> None:
    first = setup.station().run(run_intake(scenes("- Image: ship.jpg")))
    setup.files.files[setup.video_folder / "ship.jpg"] = b"a new ship"

    second = setup.station().run(first)

    assert second != first
    assert second.record_for(1, Station.PICTURES) != first.record_for(1, Station.PICTURES)


def test_a_painter_that_makes_nothing_leaves_the_scene_with_nothing_usable(
    setup: Setup,
) -> None:
    setup.painter.make_nothing_next()
    with pytest.raises(NothingUsableError, match="scene 1"):
        setup.station().run(run_intake(scenes("- Picture: A ship")))


def test_a_supplied_image_that_is_nowhere_is_a_wrong_brief_like_validate_says(
    setup: Setup,
) -> None:
    with pytest.raises(BriefWrongError, match=r"scene 1: image 'gone\.jpg' was not found"):
        setup.station().run(run_intake(scenes("- Image: gone.jpg")))


def test_the_station_names_the_tools_it_used_and_releases_none(setup: Setup) -> None:
    station: StationRunner = setup.station()
    station.run(run_intake(scenes("- Picture: A ship")))

    assert station.tools_used == (setup.painter,)
    assert setup.painter.release_count == 0
