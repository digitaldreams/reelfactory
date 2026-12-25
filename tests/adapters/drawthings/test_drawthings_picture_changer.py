"""The Draw Things picture changer against a small local server that plays Draw Things (134)."""

import base64
import io
import json
from collections.abc import Iterator
from pathlib import Path

import pytest
from PIL import Image
from played_drawthings import EMPTY_REPLY, PlayedDrawThings

from reelfactory.adapters.drawthings import DrawThingsPictureChanger
from reelfactory.adapters.drawthings.changed_part import only_the_changed_part

SIZE = (270, 480)  # not a multiple of 64
TABLE, CUP = (150, 90, 50), (240, 240, 235)
CUP_BOX = (90, 200, 180, 300)


@pytest.fixture
def drawthings() -> Iterator[PlayedDrawThings]:
    server = PlayedDrawThings()
    yield server
    server.stop()


def striped_table(size: tuple[int, int] = SIZE, lighter: int = 0) -> Image.Image:
    """A table with a darker stripe, so the colours have something to be measured by."""
    red, green, blue = (level + lighter for level in TABLE)
    table = Image.new("RGB", size, (red, green, blue))
    table.paste((red - 60, green - 50, blue - 30), (0, 0, size[0], size[1] // 4))
    return table


def with_cup(table: Image.Image) -> Image.Image:
    table.paste(CUP, CUP_BOX)
    return table


def a_reply_with(picture: Image.Image) -> bytes:
    buffer = io.BytesIO()
    picture.save(buffer, format="PNG")
    return json.dumps({"images": [base64.b64encode(buffer.getvalue()).decode()]}).encode()


def test_134_only_the_changed_part_of_the_new_painting_is_used() -> None:
    before = striped_table()

    after = only_the_changed_part(before, with_cup(striped_table(lighter=12)))

    assert after.getpixel((135, 250)) != before.getpixel((135, 250))
    for far_from_the_cup in ((5, 5), (5, 250), (260, 470)):
        assert after.getpixel(far_from_the_cup) == before.getpixel(far_from_the_cup)


def test_134_a_painting_with_only_other_light_changes_nothing() -> None:
    before = striped_table()

    after = only_the_changed_part(before, striped_table(lighter=12))

    assert after.tobytes() == before.tobytes()


def test_134_the_picture_and_the_request_are_sent_and_the_size_is_kept(
    drawthings: PlayedDrawThings, tmp_path: Path
) -> None:
    before, after = tmp_path / "before.png", tmp_path / "new" / "after.png"
    striped_table().save(before)
    drawthings.replies = [a_reply_with(with_cup(striped_table()).resize((256, 512)))]

    assert DrawThingsPictureChanger(url=drawthings.url).change(before, "A cup stands here", after)

    (sent,) = drawthings.requests
    assert drawthings.paths == ["/sdapi/v1/img2img"]
    assert sent["prompt"] == "A cup stands here"
    assert (sent["width"], sent["height"]) == (256, 512)  # the nearest sizes the app accepts
    assert (sent["steps"], sent["strength"]) == (4, 1)
    pictures = sent["init_images"]
    assert isinstance(pictures, list)
    assert Image.open(io.BytesIO(base64.b64decode(pictures[0]))).size == (256, 512)
    assert Image.open(after).size == SIZE


def test_134_an_app_that_gives_nothing_makes_no_file(
    drawthings: PlayedDrawThings, tmp_path: Path
) -> None:
    before, after = tmp_path / "before.png", tmp_path / "after.png"
    striped_table().save(before)
    drawthings.replies = [EMPTY_REPLY] * 3
    waits: list[float] = []

    changer = DrawThingsPictureChanger(url=drawthings.url, sleep=waits.append)

    assert changer.change(before, "A cup stands here", after) is False
    assert waits == [30, 30]
    assert not after.exists()
