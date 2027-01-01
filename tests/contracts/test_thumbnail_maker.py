"""Contract tests for the thumbnail maker port: the fake and Pillow."""

from pathlib import Path

import pytest
from PIL import Image
from timeline_parts import style_of

from reelfactory.adapters.fakes import FakeThumbnailMaker
from reelfactory.adapters.pillow import PillowThumbnailMaker
from reelfactory.domain.errors import UnknownError
from reelfactory.domain.thumbnail import NumberedThumbnail
from reelfactory.ports.thumbnail_maker import ThumbnailMaker


@pytest.fixture(params=[FakeThumbnailMaker, PillowThumbnailMaker], ids=["fake", "pillow"])
def maker(request: pytest.FixtureRequest) -> ThumbnailMaker:
    return request.param()


def request_in(folder: Path, source_name: str = "scene.png") -> NumberedThumbnail:
    return NumberedThumbnail(
        source=folder / source_name,
        output=folder / "output" / "7-demo-thumbnail.png",
        text="#7",
        style=style_of(),
        frame_width=270,
        frame_height=480,
        from_right=15,
        from_top=15,
    )


def test_b135_the_made_file_is_written_and_the_source_is_not_changed(
    maker: ThumbnailMaker, tmp_path: Path
) -> None:
    Image.new("RGB", (300, 500), (90, 60, 40)).save(tmp_path / "scene.png")
    before = (tmp_path / "scene.png").read_bytes()
    request = request_in(tmp_path)

    maker.make(request)

    assert request.output.is_file()
    assert (tmp_path / "scene.png").read_bytes() == before


def test_b135_making_it_again_writes_it_again(maker: ThumbnailMaker, tmp_path: Path) -> None:
    Image.new("RGB", (300, 500), (90, 60, 40)).save(tmp_path / "scene.png")
    request = request_in(tmp_path)
    maker.make(request)
    request.output.write_bytes(b"old")

    maker.make(request)

    assert request.output.read_bytes() != b"old"


def test_b135_a_missing_picture_is_an_unknown_error_and_writes_nothing(
    maker: ThumbnailMaker, tmp_path: Path
) -> None:
    request = request_in(tmp_path, "gone.png")

    with pytest.raises(UnknownError, match=r"gone\.png"):
        maker.make(request)

    assert not request.output.exists()
