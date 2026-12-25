"""Contract tests for the picture changer port: the fake, and with --real Draw Things."""

from pathlib import Path

import pytest
from PIL import Image

from reelfactory.adapters.drawthings import DrawThingsPictureChanger
from reelfactory.adapters.fakes import FakePictureChanger
from reelfactory.ports.picture_changer import PictureChanger


@pytest.fixture(
    params=[
        FakePictureChanger,
        pytest.param(DrawThingsPictureChanger, marks=pytest.mark.real),
    ],
    ids=["fake", "drawthings"],
)
def changer(request: pytest.FixtureRequest) -> PictureChanger:
    return request.param()


def test_134_change_writes_a_new_file_and_leaves_the_old_one(
    changer: PictureChanger, tmp_path: Path
) -> None:
    before = tmp_path / "before.png"
    Image.new("RGB", (270, 480), (90, 60, 40)).save(before)
    old = before.read_bytes()
    after = tmp_path / "pictures" / "after.png"

    assert changer.change(before, "A white cup stands in the middle.", after) is True

    assert after.is_file()
    assert before.read_bytes() == old


@pytest.mark.real
def test_134_a_real_change_keeps_the_size_of_the_picture(tmp_path: Path) -> None:
    before, after = tmp_path / "before.png", tmp_path / "after.png"
    Image.new("RGB", (270, 480), (90, 60, 40)).save(before)

    assert DrawThingsPictureChanger().change(before, "A white cup stands in the middle.", after)

    assert Image.open(after).size == (270, 480)
