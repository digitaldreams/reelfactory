"""The ComfyUI painter against the played program, and its tries against a stand-in program (T18.4).

The played program is started only where a test needs a real one. The tries are proved with a
small stand-in for the program that records each workflow, so they need no process.
"""

import tempfile
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from comfyui_folder import MODEL, TEXT_ENCODER, VAE, PlayedComfyUi, is_running, played_comfyui
from PIL import Image

from reelfactory.adapters.comfyui import ComfyUiImageGenerator
from reelfactory.adapters.comfyui.painting import ComfyUiPainting
from reelfactory.domain.errors import ToolNotReadyError

TRY_WAIT = 7  # a wait between tries, told apart from the program's own short polling waits


def short_wait(_: float) -> None:
    return None


class Waits:
    """A `sleep` that notes the waits between tries and really waits only for the polling."""

    def __init__(self, on_try_wait: Callable[[], None] = lambda: None) -> None:
        self.between_tries: list[float] = []
        self._on_try_wait = on_try_wait

    def __call__(self, seconds: float) -> None:
        if seconds == TRY_WAIT:
            self.between_tries.append(seconds)
            self._on_try_wait()
        else:
            time.sleep(0.01)


@pytest.fixture
def made_painters(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[list[ComfyUiImageGenerator]]:
    """Every painter made in a test is released at its end, also when the test fails."""
    root = tmp_path / "temporary"
    root.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(root))
    made: list[ComfyUiImageGenerator] = []
    yield made
    for painter in made:
        painter.release()


@pytest.fixture
def painter_for(
    made_painters: list[ComfyUiImageGenerator],
) -> Callable[..., ComfyUiImageGenerator]:
    def make(
        played: PlayedComfyUi,
        sleep: Callable[[float], None] = short_wait,
        **options: Any,
    ) -> ComfyUiImageGenerator:
        given: dict[str, Any] = {"width": 256, "height": 448, "tries": 3, "wait_seconds": TRY_WAIT}
        painter = ComfyUiImageGenerator(
            folder=str(played.folder),
            models_folder=str(played.models_folder),
            model=MODEL,
            text_encoder=TEXT_ENCODER,
            vae=VAE,
            sleep=sleep,
            **{**given, **options},
        )
        made_painters.append(painter)
        return painter

    return make


def sent_workflow(played: PlayedComfyUi) -> dict[str, dict[str, dict[str, object]]]:
    posted = played.notes()["workflow"]
    assert isinstance(posted, dict)
    return posted["prompt"]


def test_b10_the_picture_has_the_size_the_options_ask_for(
    tmp_path: Path, painter_for: Callable[..., ComfyUiImageGenerator]
) -> None:
    played = played_comfyui(tmp_path / "tool", real_picture=True)
    output = tmp_path / "pictures" / "a.png"

    assert painter_for(played).generate("a boat", "flat colours", output) is True

    assert Image.open(output).size == (256, 448)
    latent = sent_workflow(played)["latent"]["inputs"]
    assert (latent["width"], latent["height"]) == (256, 448)


def test_the_prompt_is_the_style_followed_by_the_description(
    tmp_path: Path, painter_for: Callable[..., ComfyUiImageGenerator]
) -> None:
    played = played_comfyui(tmp_path / "tool", real_picture=True)

    painter_for(played).generate("a boat", "flat colours", tmp_path / "a.png")

    assert sent_workflow(played)["words"]["inputs"]["text"] == "flat colours a boat"


def test_b18_a_blank_top_strip_is_cut_off_inside_generate(
    tmp_path: Path, painter_for: Callable[..., ComfyUiImageGenerator]
) -> None:
    played = played_comfyui(tmp_path / "tool", real_picture=True, blank_rows=12)
    saved = tmp_path / "a.png"

    painter_for(played).generate("a", "b", saved)
    assert Image.open(saved).size == (256, 448)
    assert Image.open(saved).getpixel((100, 0)) == (30, 60, 110)

    narrow = painter_for(played, largest_blank_strip=0.01)  # the strip is wider: left alone
    narrow.generate("a", "b", saved)
    assert Image.open(saved).getpixel((100, 0)) == (255, 255, 255)


def test_b19_a_crash_on_the_first_try_then_a_good_second_one_gives_true(
    tmp_path: Path, painter_for: Callable[..., ComfyUiImageGenerator]
) -> None:
    played = played_comfyui(tmp_path / "tool", real_picture=True, dies_on_prompt=True)
    waits = Waits(lambda: played.change_behaviour(real_picture=True))  # the next start is good

    result = painter_for(played, sleep=waits).generate("a", "b", tmp_path / "a.png")

    assert result is True
    assert waits.between_tries == [TRY_WAIT]
    assert Image.open(tmp_path / "a.png").size == (256, 448)


def test_b19_a_painting_that_fails_every_time_gives_false_after_three_tries_and_two_waits(
    tmp_path: Path, painter_for: Callable[..., ComfyUiImageGenerator]
) -> None:
    played = played_comfyui(tmp_path / "tool", painting="fails")
    waits = Waits()

    result = painter_for(played, sleep=waits).generate("a", "b", tmp_path / "a.png")

    assert result is False
    assert waits.between_tries == [TRY_WAIT, TRY_WAIT]
    assert not (tmp_path / "a.png").exists()


def test_b114_a_wrong_option_name_or_value_is_a_not_ready_error_and_is_not_tried_again(
    tmp_path: Path, painter_for: Callable[..., ComfyUiImageGenerator]
) -> None:
    played = played_comfyui(tmp_path / "tool", rejects="node_errors")
    waits = Waits()

    with pytest.raises(ToolNotReadyError) as refused:
        painter_for(played, sleep=waits).generate("a", "b", tmp_path / "a.png")

    assert "sampler_name" in str(refused.value)
    assert "(model, sampler, scheduler)" in refused.value.fix_hint
    assert waits.between_tries == []
    assert played.requests().count("POST /prompt") == 1


def test_b115_a_missing_part_is_named_before_any_work(
    tmp_path: Path, painter_for: Callable[..., ComfyUiImageGenerator]
) -> None:
    played = played_comfyui(tmp_path / "tool")
    (played.models_folder / "vae" / VAE).unlink()
    painter = painter_for(played)

    with pytest.raises(ToolNotReadyError, match="the VAE file is missing") as missing:
        painter.check_ready()

    assert str(played.models_folder / "vae" / VAE) in str(missing.value)
    assert not played.has_started()


def test_b114_release_leaves_nothing_running_and_the_next_picture_starts_it_again(
    tmp_path: Path, painter_for: Callable[..., ComfyUiImageGenerator]
) -> None:
    played = played_comfyui(tmp_path / "tool", real_picture=True)
    painter = painter_for(played)
    painter.generate("a", "b", tmp_path / "a.png")
    first = played.process_id()
    assert is_running(first)

    painter.release()

    assert not is_running(first)
    assert list((tmp_path / "temporary").iterdir()) == []
    painter.generate("a", "b", tmp_path / "b.png")
    assert played.process_id() != first
    assert (tmp_path / "b.png").is_file()


def test_b114_two_pictures_from_one_painter_are_posted_with_different_whole_seeds(
    tmp_path: Path, painter_for: Callable[..., ComfyUiImageGenerator]
) -> None:
    played = played_comfyui(tmp_path / "tool", real_picture=True)
    painter = painter_for(played)

    painter.generate("a", "b", tmp_path / "a.png")
    first = sent_workflow(played)["sample"]["inputs"]["seed"]
    painter.generate("a", "b", tmp_path / "b.png")
    second = sent_workflow(played)["sample"]["inputs"]["seed"]

    assert isinstance(first, int)
    assert isinstance(second, int)
    assert first != second


# --- the tries, with a stand-in program ----------------------------------------------------


class RecordingProgram:
    """Gives a picture file from the second run; records every workflow it is given."""

    def __init__(self, picture: Path | None) -> None:
        self.picture = picture
        self.workflows: list[dict[str, object]] = []

    def run(self, workflow: dict[str, object], timeout_seconds: float) -> Path | None:
        self.workflows.append(workflow)
        return self.picture if len(self.workflows) >= 2 else None


def test_b114_a_new_seed_is_built_into_the_workflow_of_every_try(tmp_path: Path) -> None:
    picture = tmp_path / "p.png"
    Image.new("RGB", (16, 16), (1, 2, 3)).save(picture)
    program = RecordingProgram(picture)
    painting = ComfyUiPainting(program, 5, 0, 10, short_wait)
    built: list[int] = []

    def build(seed: int) -> dict[str, object]:
        built.append(seed)
        return {"seed": seed}

    assert painting.paint(build) is not None

    assert len(built) == 2
    assert built[0] != built[1]
    assert [workflow["seed"] for workflow in program.workflows] == built


def test_a_picture_file_that_is_no_picture_counts_as_nothing(tmp_path: Path) -> None:
    broken = tmp_path / "p.png"
    broken.write_bytes(b"not a picture")
    program = RecordingProgram(broken)
    painting = ComfyUiPainting(program, 3, 0, 10, short_wait)

    assert painting.paint(lambda seed: {"seed": seed}) is None
    assert len(program.workflows) == 3
