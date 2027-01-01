"""Making the numbered thumbnail between the check and the send (B135)."""

from pathlib import Path

import pytest
from test_export_check import FOLDER, NUMBERED_FOLDER, PICTURE, Setup, numbered_setup

from reelfactory.adapters.fakes import FakeThumbnailMaker
from reelfactory.application.export_thumbnail import make_thumbnail
from reelfactory.domain.errors import UnknownError


def test_b135_a_plan_that_asks_for_a_number_has_the_picture_made(tmp_path: Path) -> None:
    plan = numbered_setup().check(video_id="06-third-cup")
    assert plan.numbered is not None
    source = tmp_path / "scene.png"
    source.write_bytes(b"picture")
    request = plan.numbered.model_copy(update={"source": source, "output": tmp_path / "out.png"})
    maker = FakeThumbnailMaker()

    make_thumbnail(plan.model_copy(update={"numbered": request}), maker)

    assert maker.made == [request]
    assert request.output.is_file()


def test_b135_a_plan_that_asks_for_none_makes_nothing() -> None:
    plan = Setup().check()
    maker = FakeThumbnailMaker()

    make_thumbnail(plan, maker)

    assert maker.made == []
    assert plan.thumbnail == FOLDER / PICTURE


def test_b135_a_picture_that_cannot_be_made_raises_for_the_manager() -> None:
    plan = numbered_setup().check(video_id="06-third-cup")  # its source is only in the fake files

    with pytest.raises(UnknownError, match="cannot be read"):
        make_thumbnail(plan, FakeThumbnailMaker())

    assert plan.numbered is not None
    assert plan.numbered.source == NUMBERED_FOLDER / PICTURE
