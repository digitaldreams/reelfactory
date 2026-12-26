"""The ComfyUI workflows of the painter and the changer: the nodes, and the options that fill them.

It fits FLUX 3 Klein as a `.gguf` file (decision 146). Another family of models needs its own
workflow, so that is a later decision. The numbers are options of the profile; only the shape
of the graph is code. A node is `{"class_type": ..., "inputs": {...}}` and `[name, 0]` means
the first output of the node of that name.
"""

from collections.abc import Mapping
from dataclasses import dataclass

from reelfactory.adapters.comfyui.options import is_number

SMALLEST_SIDE = 256
LARGEST_SIDE = 4096
SIDE_STEP = 16  # the latent picture of FLUX 3 needs a side that is a multiple of 16


@dataclass(frozen=True)
class SamplingOptions:
    """The options that say how a picture is painted. The changer shares them."""

    model: str
    text_encoder: str
    vae: str
    steps: int
    guidance: float
    sampler: str
    scheduler: str

    def __post_init__(self) -> None:
        for option, text in (
            ("model", self.model),
            ("text_encoder", self.text_encoder),
            ("vae", self.vae),
            ("sampler", self.sampler),
            ("scheduler", self.scheduler),
        ):
            if not isinstance(text, str) or not text.strip():
                raise ValueError(f"option '{option}' must be text that is not empty")
        if not self.model.endswith(".gguf"):
            raise ValueError("option 'model' must be the name of a .gguf file")
        if not isinstance(self.steps, int) or isinstance(self.steps, bool) or self.steps < 1:
            raise ValueError("option 'steps' must be a whole number, 1 or more")
        if not is_number(self.guidance) or self.guidance <= 0:
            raise ValueError("option 'guidance' must be a number above zero")


def require_a_side_the_workflow_accepts(option: str, side: object) -> None:
    """A side is a multiple of 16 from 256 to 4096; else the file would not have the asked size."""
    if not isinstance(side, int) or isinstance(side, bool):
        raise ValueError(f"option '{option}' must be a whole number")
    if not SMALLEST_SIDE <= side <= LARGEST_SIDE:
        nearest_inside = SMALLEST_SIDE if side < SMALLEST_SIDE else LARGEST_SIDE
        raise ValueError(
            f"{option} {side} is outside what ComfyUI is used for here: "
            f"{SMALLEST_SIDE} to {LARGEST_SIDE} (try {nearest_inside})"
        )
    if side % SIDE_STEP:
        nearest = round(side / SIDE_STEP) * SIDE_STEP
        raise ValueError(f"{option} {side} must be a multiple of {SIDE_STEP} (try {nearest})")


def _node(class_type: str, **inputs: object) -> dict[str, object]:
    return {"class_type": class_type, "inputs": inputs}


def _graph(
    options: SamplingOptions,
    prompt: str,
    size: tuple[int, int],
    seed: int,
    conditioning: str,
    extra_nodes: Mapping[str, object],
) -> dict[str, object]:
    """The nodes the painter and the changer share.

    `conditioning` names the node whose output steers the sampling (and is zeroed for the
    negative side); `extra_nodes` are the nodes only one of them has. `size` is the latent size.
    """
    width, height = size
    return {
        "model": _node("UnetLoaderGGUF", unet_name=options.model),
        "clip": _node("CLIPLoader", clip_name=options.text_encoder, type="flux3"),
        "vae": _node("VAELoader", vae_name=options.vae),
        "words": _node("CLIPTextEncode", clip=["clip", 0], text=prompt),
        **extra_nodes,
        "nothing": _node("ConditioningZeroOut", conditioning=[conditioning, 0]),
        "latent": _node("EmptyFlux2LatentImage", width=width, height=height, batch_size=1),
        "sample": _node(
            "KSampler",
            model=["model", 0],
            positive=[conditioning, 0],
            negative=["nothing", 0],
            latent_image=["latent", 0],
            seed=seed,
            steps=options.steps,
            cfg=options.guidance,
            sampler_name=options.sampler,
            scheduler=options.scheduler,
            denoise=1.0,
        ),
        "decode": _node("VAEDecode", samples=["sample", 0], vae=["vae", 0]),
        "save": _node("SaveImage", images=["decode", 0], filename_prefix="reel"),
    }


def painter_workflow(
    options: SamplingOptions, prompt: str, size: tuple[int, int], seed: int
) -> dict[str, object]:
    """The workflow for one try; the seed is new every time, so a try is never a repeat."""
    return _graph(options, prompt, size, seed, conditioning="words", extra_nodes={})


def changer_workflow(
    options: SamplingOptions, request: str, old_picture: str, size: tuple[int, int], seed: int
) -> dict[str, object]:
    """The painter's workflow with the old picture added as a reference.

    `old_picture` is the name `put_picture` gave; `size` is the size of the picture that is put in
    (the old one's sides at the nearest multiple of 16), which the latent must have. The old
    picture is encoded, and the words are given together with it.
    """
    old_nodes = {
        "old": _node("LoadImage", image=old_picture),
        "old_latent": _node("VAEEncode", pixels=["old", 0], vae=["vae", 0]),
        "with_old": _node("ReferenceLatent", conditioning=["words", 0], latent=["old_latent", 0]),
    }
    return _graph(options, request, size, seed, conditioning="with_old", extra_nodes=old_nodes)
