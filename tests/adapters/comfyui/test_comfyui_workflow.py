"""The workflow and the option checks of the ComfyUI painter (T18.4): no program is started."""

import inspect
import tempfile
from pathlib import Path
from typing import Any

import pytest

from reelfactory.adapters.comfyui import ComfyUiImageGenerator
from reelfactory.adapters.comfyui.workflow import SamplingOptions, painter_workflow


def options(**changes: Any) -> SamplingOptions:
    given: dict[str, Any] = {
        "model": "klein.gguf",
        "text_encoder": "encoder.safetensors",
        "vae": "vae.safetensors",
        "steps": 16,
        "guidance": 1,
        "sampler": "euler",
        "scheduler": "simple",
    }
    return SamplingOptions(**{**given, **changes})


def test_the_workflow_is_exactly_the_tested_one() -> None:
    workflow = painter_workflow(options(), "flat a boat", (896, 1600), seed=7)

    assert workflow == {
        "model": {"class_type": "UnetLoaderGGUF", "inputs": {"unet_name": "klein.gguf"}},
        "clip": {
            "class_type": "CLIPLoader",
            "inputs": {"clip_name": "encoder.safetensors", "type": "flux3"},
        },
        "vae": {"class_type": "VAELoader", "inputs": {"vae_name": "vae.safetensors"}},
        "words": {
            "class_type": "CLIPTextEncode",
            "inputs": {"clip": ["clip", 0], "text": "flat a boat"},
        },
        "nothing": {
            "class_type": "ConditioningZeroOut",
            "inputs": {"conditioning": ["words", 0]},
        },
        "latent": {
            "class_type": "EmptyFlux2LatentImage",
            "inputs": {"width": 896, "height": 1600, "batch_size": 1},
        },
        "sample": {
            "class_type": "KSampler",
            "inputs": {
                "model": ["model", 0],
                "positive": ["words", 0],
                "negative": ["nothing", 0],
                "latent_image": ["latent", 0],
                "seed": 7,
                "steps": 16,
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


@pytest.mark.parametrize(
    ("change", "words"),
    [
        ({"width": 100}, "width 100 is outside .*try 256"),
        ({"width": 8192}, "width 8192 is outside .*try 4096"),
        ({"height": 450}, "height 450 must be a multiple of 16"),
        ({"width": 256.0}, "option 'width' must be a whole number"),
        ({"width": True}, "option 'width' must be a whole number"),
        ({"model": "klein.safetensors"}, "option 'model' must be the name of a .gguf file"),
        ({"model": " "}, "option 'model' must be text"),
        ({"sampler": ""}, "option 'sampler' must be text"),
        ({"scheduler": 3}, "option 'scheduler' must be text"),
        ({"steps": 0}, "option 'steps'"),
        ({"guidance": 0}, "option 'guidance'"),
        ({"tries": 0}, "option 'tries'"),
        ({"wait_seconds": -1}, "option 'wait_seconds'"),
        ({"timeout_seconds": 0}, "option 'timeout_seconds'"),
        ({"start_timeout_seconds": 0}, "option 'start_timeout_seconds'"),
        ({"largest_blank_strip": 0.5}, "option 'largest_blank_strip'"),
        ({"folder": ""}, "option 'folder'"),
    ],
)
def test_a_wrong_option_is_refused_with_its_name(change: dict[str, Any], words: str) -> None:
    with pytest.raises(ValueError, match=words):
        ComfyUiImageGenerator(**change)


def test_the_defaults_are_those_of_the_task() -> None:
    parameters = inspect.signature(ComfyUiImageGenerator).parameters
    defaults = {name: parameter.default for name, parameter in parameters.items()}
    defaults.pop("sleep")  # only for tests

    assert defaults == {
        "folder": "~/ComfyUI-Installs/ComfyUI/ComfyUI",
        "models_folder": "~/ComfyUI-Shared/models",
        "model": "flux-3-image-klein-UD-Q4_K_XL.gguf",
        "text_encoder": "qwen3vl_4b_fp8_scaled.safetensors",
        "vae": "flux2-vae.safetensors",
        "width": 896,
        "height": 1600,
        "steps": 16,
        "guidance": 1,
        "sampler": "euler",
        "scheduler": "simple",
        "tries": 3,
        "wait_seconds": 30,
        "largest_blank_strip": 0.08,
        "timeout_seconds": 1200,
        "start_timeout_seconds": 180,
    }


def test_building_the_painter_with_the_defaults_starts_nothing_and_release_is_safe(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "temporary"
    root.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(root))

    painter = ComfyUiImageGenerator()
    painter.release()

    assert list(root.iterdir()) == []
