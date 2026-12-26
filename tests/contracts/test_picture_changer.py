"""Contract tests for the picture changer port: the fake, a played ComfyUI, and with --real
Draw Things and ComfyUI."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from comfyui_folder import MODEL, TEXT_ENCODER, VAE, played_comfyui
from PIL import Image, ImageChops
from table_pictures import SIZE, striped_table

from reelfactory.adapters.comfyui import ComfyUiPictureChanger
from reelfactory.adapters.drawthings import DrawThingsPictureChanger
from reelfactory.adapters.fakes import FakePictureChanger
from reelfactory.ports.picture_changer import PictureChanger


def played_changer(root: Path) -> ComfyUiPictureChanger:
    played = played_comfyui(root, real_picture=True)
    return ComfyUiPictureChanger(
        folder=str(played.folder),
        models_folder=str(played.models_folder),
        model=MODEL,
        text_encoder=TEXT_ENCODER,
        vae=VAE,
    )


@pytest.fixture(
    params=[
        "fake",
        "comfyui played",
        pytest.param("drawthings", marks=pytest.mark.real),
        pytest.param("comfyui", marks=pytest.mark.real),
    ],
)
def changer(request: pytest.FixtureRequest, tmp_path: Path) -> Iterator[PictureChanger]:
    made: PictureChanger
    match request.param:
        case "fake":
            made = FakePictureChanger()
        case "comfyui played":
            made = played_changer(tmp_path / "tool")
        case "drawthings":
            made = DrawThingsPictureChanger()
        case _:
            made = ComfyUiPictureChanger()
    try:
        yield made
    finally:
        made.release()  # a real ComfyUI must never stay running after a test


def test_134_change_writes_a_new_file_and_leaves_the_old_one(
    changer: PictureChanger, tmp_path: Path
) -> None:
    before = tmp_path / "before.png"
    striped_table().save(before)  # not one flat colour: a flat one has nothing to measure by
    old = before.read_bytes()
    after = tmp_path / "pictures" / "after.png"

    assert changer.change(before, "A white cup stands in the middle.", after) is True

    assert after.is_file()
    assert before.read_bytes() == old


@pytest.mark.real
@pytest.mark.parametrize("name", ["drawthings", "comfyui"])
def test_134_a_real_change_keeps_the_size_and_changes_a_visible_part(
    name: str, tmp_path: Path
) -> None:
    before, after = tmp_path / "before.png", tmp_path / "after.png"
    striped_table().save(before)
    real = DrawThingsPictureChanger() if name == "drawthings" else ComfyUiPictureChanger()
    try:
        assert real.change(before, "A white cup stands in the middle.", after)
    finally:
        real.release()

    old, new = Image.open(before).convert("L"), Image.open(after).convert("L")
    assert new.size == SIZE
    differences = ImageChops.difference(old, new)
    changed = sum(count for level, count in enumerate(differences.histogram()) if level > 40)
    assert changed > 0.01 * SIZE[0] * SIZE[1]
