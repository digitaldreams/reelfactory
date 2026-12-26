"""The ComfyUI picture changer against the played program (T18.5, README 134 and 146)."""

import tempfile
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from comfyui_folder import MODEL, TEXT_ENCODER, VAE, PlayedComfyUi, is_running, played_comfyui
from PIL import Image
from table_pictures import SIZE, striped_table, with_cup

from reelfactory.adapters.comfyui import ComfyUiImageGenerator, ComfyUiPictureChanger
from reelfactory.adapters.comfyui.workflow import SamplingOptions, changer_workflow
from reelfactory.domain.errors import ToolNotReadyError

TRY_WAIT = 7  # a wait between tries, told apart from the program's own short polling waits


def no_wait(_: float) -> None:
    return None


class Waits:
    """A `sleep` that notes the waits between tries and really waits only for the polling."""

    def __init__(self) -> None:
        self.between_tries: list[float] = []

    def __call__(self, seconds: float) -> None:
        if seconds == TRY_WAIT:
            self.between_tries.append(seconds)


@pytest.fixture
def made_changers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[list[ComfyUiPictureChanger]]:
    """Every changer made in a test is released at its end, also when the test fails."""
    root = tmp_path / "temporary"
    root.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(root))
    made: list[ComfyUiPictureChanger] = []
    yield made
    for changer in made:
        changer.release()


@pytest.fixture
def changer_for(
    made_changers: list[ComfyUiPictureChanger],
) -> Callable[..., ComfyUiPictureChanger]:
    def make(
        played: PlayedComfyUi,
        sleep: Callable[[float], None] = no_wait,
        **options: Any,
    ) -> ComfyUiPictureChanger:
        given: dict[str, Any] = {"tries": 3, "wait_seconds": TRY_WAIT}
        changer = ComfyUiPictureChanger(
            folder=str(played.folder),
            models_folder=str(played.models_folder),
            model=MODEL,
            text_encoder=TEXT_ENCODER,
            vae=VAE,
            sleep=sleep,
            **{**given, **options},
        )
        made_changers.append(changer)
        return changer

    return make


def sent_workflow(played: PlayedComfyUi) -> dict[str, dict[str, dict[str, object]]]:
    posted = played.notes()["workflow"]
    assert isinstance(posted, dict)
    return posted["prompt"]


def sampling() -> SamplingOptions:
    return SamplingOptions(
        model="klein.gguf",
        text_encoder="encoder.safetensors",
        vae="vae.safetensors",
        steps=4,
        guidance=1,
        sampler="euler",
        scheduler="simple",
    )


def test_the_changer_workflow_is_exactly_the_tested_one() -> None:
    workflow = changer_workflow(sampling(), "A cup", "old.png", (256, 480), seed=7)

    assert workflow == {
        "model": {"class_type": "UnetLoaderGGUF", "inputs": {"unet_name": "klein.gguf"}},
        "clip": {
            "class_type": "CLIPLoader",
            "inputs": {"clip_name": "encoder.safetensors", "type": "flux3"},
        },
        "vae": {"class_type": "VAELoader", "inputs": {"vae_name": "vae.safetensors"}},
        "words": {
            "class_type": "CLIPTextEncode",
            "inputs": {"clip": ["clip", 0], "text": "A cup"},
        },
        "old": {"class_type": "LoadImage", "inputs": {"image": "old.png"}},
        "old_latent": {
            "class_type": "VAEEncode",
            "inputs": {"pixels": ["old", 0], "vae": ["vae", 0]},
        },
        "with_old": {
            "class_type": "ReferenceLatent",
            "inputs": {"conditioning": ["words", 0], "latent": ["old_latent", 0]},
        },
        "nothing": {
            "class_type": "ConditioningZeroOut",
            "inputs": {"conditioning": ["with_old", 0]},
        },
        "latent": {
            "class_type": "EmptyFlux2LatentImage",
            "inputs": {"width": 256, "height": 480, "batch_size": 1},
        },
        "sample": {
            "class_type": "KSampler",
            "inputs": {
                "model": ["model", 0],
                "positive": ["with_old", 0],
                "negative": ["nothing", 0],
                "latent_image": ["latent", 0],
                "seed": 7,
                "steps": 4,
                "cfg": 1,
                "sampler_name": "euler",
                "scheduler": "simple",
                "denoise": 1.0,
            },
        },
        "decode": {
            "class_type": "VAEDecode",
            "inputs": {"samples": ["sample", 0], "vae": ["vae", 0]},
        },
        "save": {
            "class_type": "SaveImage",
            "inputs": {"images": ["decode", 0], "filename_prefix": "reel"},
        },
    }


def test_134_the_request_goes_in_as_it_comes_with_four_steps_by_default(
    tmp_path: Path, changer_for: Callable[..., ComfyUiPictureChanger]
) -> None:
    played = played_comfyui(tmp_path / "tool", real_picture=True)
    before = tmp_path / "before.png"
    striped_table().save(before)

    assert changer_for(played).change(before, "A cup stands here", tmp_path / "after.png")

    workflow = sent_workflow(played)
    assert workflow["words"]["inputs"]["text"] == "A cup stands here"
    assert workflow["sample"]["inputs"]["steps"] == 4


def test_134_the_old_picture_is_put_in_resized_to_sides_of_16_and_comes_back_at_its_size(
    tmp_path: Path, changer_for: Callable[..., ComfyUiPictureChanger]
) -> None:
    played = played_comfyui(tmp_path / "tool", real_picture=True)
    before, after = tmp_path / "before.png", tmp_path / "new" / "after.png"
    striped_table().save(before)  # 270 x 480

    assert changer_for(played).change(before, "A cup", after) is True

    latent = sent_workflow(played)["latent"]["inputs"]
    assert (latent["width"], latent["height"]) == (272, 480)
    old = played.old_picture_found()
    assert old is not None
    assert old["size"] == [272, 480]
    assert Image.open(after).size == SIZE


@pytest.mark.parametrize(
    ("old_size", "put_in_size"),
    [((100, 100), (256, 256)), ((5000, 300), (4096, 304))],
)
def test_134_a_side_outside_the_limits_is_moved_inside_them(
    tmp_path: Path,
    changer_for: Callable[..., ComfyUiPictureChanger],
    old_size: tuple[int, int],
    put_in_size: tuple[int, int],
) -> None:
    played = played_comfyui(tmp_path / "tool", real_picture=True)
    before, after = tmp_path / "before.png", tmp_path / "after.png"
    Image.new("RGB", old_size, (90, 60, 40)).save(before)

    assert changer_for(played).change(before, "A cup", after) is True

    old = played.old_picture_found()
    assert old is not None
    assert old["size"] == list(put_in_size)
    assert Image.open(after).size == old_size


def test_134_what_did_not_change_is_the_old_picture_dot_for_dot_and_the_old_file_stays(
    tmp_path: Path, changer_for: Callable[..., ComfyUiPictureChanger]
) -> None:
    painting = tmp_path / "painting.png"
    # what ComfyUI really gives for 270x480: sides of 16, so the resize back is part of the proof
    with_cup(striped_table((272, 480), lighter=12)).save(painting)
    played = played_comfyui(tmp_path / "tool", answer_with=str(painting))
    before, after = tmp_path / "before.png", tmp_path / "after.png"
    striped_table().save(before)
    old_bytes = before.read_bytes()

    assert changer_for(played).change(before, "A cup", after) is True

    old, new = Image.open(before).convert("RGB"), Image.open(after).convert("RGB")
    assert new.size == SIZE
    assert new.getpixel((135, 250)) != old.getpixel((135, 250))  # the cup is there
    for far_from_the_cup in ((5, 5), (5, 250), (260, 470)):
        assert new.getpixel(far_from_the_cup) == old.getpixel(far_from_the_cup)
    assert before.read_bytes() == old_bytes


def test_134_the_old_picture_is_put_in_again_inside_each_try(
    tmp_path: Path, changer_for: Callable[..., ComfyUiPictureChanger]
) -> None:
    """The first try crashes; the second program starts with an empty input folder."""
    played = played_comfyui(tmp_path / "tool", real_picture=True, dies_on_prompt=True)
    before, after = tmp_path / "before.png", tmp_path / "after.png"
    striped_table().save(before)
    waits = Waits()

    def next_start_is_good(seconds: float) -> None:
        if seconds == TRY_WAIT:
            played.change_behaviour(real_picture=True)
        waits(seconds)

    changer = changer_for(played, sleep=next_start_is_good)

    assert changer.change(before, "A cup", after) is True

    assert waits.between_tries == [TRY_WAIT]
    assert played.old_picture_found() is not None  # the second program had it in its own folder
    assert Image.open(after).size == SIZE


def test_134_a_program_that_gives_nothing_makes_no_file(
    tmp_path: Path, changer_for: Callable[..., ComfyUiPictureChanger]
) -> None:
    played = played_comfyui(tmp_path / "tool", painting="fails")
    before, after = tmp_path / "before.png", tmp_path / "after.png"
    striped_table().save(before)
    waits = Waits()

    assert changer_for(played, sleep=waits).change(before, "A cup", after) is False

    assert waits.between_tries == [TRY_WAIT, TRY_WAIT]
    assert not after.exists()


def test_b114_a_wrong_option_is_a_not_ready_error_and_is_not_tried_again(
    tmp_path: Path, changer_for: Callable[..., ComfyUiPictureChanger]
) -> None:
    played = played_comfyui(tmp_path / "tool", rejects="node_errors")
    before = tmp_path / "before.png"
    striped_table().save(before)
    waits = Waits()

    with pytest.raises(ToolNotReadyError, match="sampler_name"):
        changer_for(played, sleep=waits).change(before, "A cup", tmp_path / "after.png")

    assert waits.between_tries == []


def test_b114_release_stops_the_program_and_leaves_no_folder(
    tmp_path: Path, changer_for: Callable[..., ComfyUiPictureChanger]
) -> None:
    played = played_comfyui(tmp_path / "tool", real_picture=True)
    changer = changer_for(played)
    before = tmp_path / "before.png"
    striped_table().save(before)
    changer.change(before, "A cup", tmp_path / "after.png")
    running = played.process_id()
    assert is_running(running)

    changer.release()

    assert not is_running(running)
    assert list((tmp_path / "temporary").iterdir()) == []


def test_b115_a_missing_part_is_named_before_any_work(
    tmp_path: Path, changer_for: Callable[..., ComfyUiPictureChanger]
) -> None:
    played = played_comfyui(tmp_path / "tool")
    (played.models_folder / "vae" / VAE).unlink()

    with pytest.raises(ToolNotReadyError, match="the VAE file is missing"):
        changer_for(played).check_ready()

    assert not played.has_started()


def test_the_changer_and_the_painter_own_two_programs(
    tmp_path: Path, changer_for: Callable[..., ComfyUiPictureChanger]
) -> None:
    played = played_comfyui(tmp_path / "tool", real_picture=True)
    before = tmp_path / "before.png"
    striped_table().save(before)
    painter = ComfyUiImageGenerator(
        folder=str(played.folder),
        models_folder=str(played.models_folder),
        model=MODEL,
        text_encoder=TEXT_ENCODER,
        vae=VAE,
        width=256,
        height=448,
        sleep=no_wait,
    )
    changer = changer_for(played)
    try:
        painter.generate("a boat", "flat", tmp_path / "boat.png")
        painters_program = played.process_id()
        changer.change(before, "A cup", tmp_path / "after.png")
        changers_program = played.process_id()

        painter.release()

        assert painters_program != changers_program
        assert not is_running(painters_program)
        assert is_running(changers_program)
    finally:
        painter.release()
        changer.release()
