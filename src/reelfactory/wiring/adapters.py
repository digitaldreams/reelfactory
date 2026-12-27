"""The adapters the engine has, one table per tool port, and the code that picks from them.

This is the only place that knows which concrete adapter a name in the profile means. A new
adapter is one new line in its port's table.
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path

from reelfactory.adapters.bangla import BanglaTextNormalizer
from reelfactory.adapters.claude import ClaudeArtReviewer
from reelfactory.adapters.comfyui import ComfyUiImageGenerator, ComfyUiPictureChanger
from reelfactory.adapters.drawthings import DrawThingsImageGenerator, DrawThingsPictureChanger
from reelfactory.adapters.elevenlabs import ElevenLabsSpeechSynthesizer
from reelfactory.adapters.english import EnglishTextNormalizer
from reelfactory.adapters.fakes import (
    FakeAligner,
    FakeArtReviewer,
    FakeImageGenerator,
    FakeMotionGenerator,
    FakeNotifier,
    FakePictureChanger,
    FakePictureInspector,
    FakeRenderer,
    FakeSpeechSynthesizer,
    FakeTakeCutter,
    FakeTextNormalizer,
    FakeVideoFinisher,
    FakeVideoInspector,
    FakeVisionModel,
)
from reelfactory.adapters.ffmpeg import FfmpegTakeCutter, FfmpegVideoFinisher, FfmpegVideoInspector
from reelfactory.adapters.indicf5 import IndicF5SpeechSynthesizer
from reelfactory.adapters.mlx_audio import MlxAudioSpeechSynthesizer
from reelfactory.adapters.ollama import MolmoVisionModel, PhononSpeechSynthesizer
from reelfactory.adapters.openai import OpenAiImageGenerator
from reelfactory.adapters.pauses import PauseAligner
from reelfactory.adapters.pillow import PillowPictureInspector, PillowRenderer
from reelfactory.adapters.strata import StrataVisionModel
from reelfactory.adapters.terminal import TerminalNotifier
from reelfactory.domain.errors import ProfileWrongError
from reelfactory.domain.profile import Profile, ToolPort
from reelfactory.ports.aligner import Aligner
from reelfactory.ports.art_reviewer import ArtReviewer
from reelfactory.ports.image_generator import ImageGenerator
from reelfactory.ports.motion_generator import MotionGenerator
from reelfactory.ports.notifier import Notifier
from reelfactory.ports.picture_changer import PictureChanger
from reelfactory.ports.picture_inspector import PictureInspector
from reelfactory.ports.renderer import Renderer
from reelfactory.ports.speech_synthesizer import SpeechSynthesizer
from reelfactory.ports.take_cutter import TakeCutter
from reelfactory.ports.text_normalizer import TextNormalizer
from reelfactory.ports.tool import Tool
from reelfactory.ports.video_finisher import VideoFinisher
from reelfactory.ports.video_inspector import VideoInspector
from reelfactory.ports.vision_model import VisionModel


@dataclass(frozen=True)
class AdapterRecipe[Adapter]:
    """How to build one adapter: what to call, and the option names the profile may give it."""

    build: Callable[..., Adapter]
    option_names: tuple[str, ...] = ()
    # The secret (an API key) the adapter needs, by its name in `.env`. It is handed to the
    # adapter's `api_key` and is never an option of the profile.
    secret_name: str | None = None


# `not_ready = "fix hint"` makes a fake say it is not ready, to show `reel doctor` a stopped tool.
NOT_READY = ("not_ready",)
# `make_nothing = true` makes the fake produce nothing, to force a failure (README 32).
MAKER_OPTIONS = ("make_nothing", *NOT_READY)

IMAGE_GENERATORS: dict[str, AdapterRecipe[ImageGenerator]] = {
    "fake": AdapterRecipe(FakeImageGenerator, MAKER_OPTIONS),
    "drawthings": AdapterRecipe(
        DrawThingsImageGenerator,
        (
            "url",
            "width",
            "height",
            "model",
            "steps",
            "guidance",
            "sampler",
            "tries",
            "wait_seconds",
            "largest_blank_strip",
            "timeout_seconds",
            "ready_timeout_seconds",
        ),
    ),
    "comfyui": AdapterRecipe(
        ComfyUiImageGenerator,
        (
            "folder",
            "models_folder",
            "model",
            "text_encoder",
            "vae",
            "width",
            "height",
            "steps",
            "guidance",
            "sampler",
            "scheduler",
            "tries",
            "wait_seconds",
            "largest_blank_strip",
            "timeout_seconds",
            "start_timeout_seconds",
        ),
    ),
    "openai": AdapterRecipe(
        OpenAiImageGenerator,
        (
            "model",
            "quality",
            "width",
            "height",
            "url",
            "tries",
            "wait_seconds",
            "timeout_seconds",
            "ready_timeout_seconds",
        ),
        secret_name="OPENAI_API_KEY",
    ),
}
PICTURE_CHANGERS: dict[str, AdapterRecipe[PictureChanger]] = {
    "fake": AdapterRecipe(FakePictureChanger, MAKER_OPTIONS),
    "drawthings": AdapterRecipe(
        DrawThingsPictureChanger,
        (
            "url",
            "model",
            "steps",
            "guidance",
            "sampler",
            "tries",
            "wait_seconds",
            "timeout_seconds",
            "ready_timeout_seconds",
        ),
    ),
    "comfyui": AdapterRecipe(
        ComfyUiPictureChanger,
        (
            "folder",
            "models_folder",
            "model",
            "text_encoder",
            "vae",
            "steps",
            "guidance",
            "sampler",
            "scheduler",
            "tries",
            "wait_seconds",
            "timeout_seconds",
            "start_timeout_seconds",
        ),
    ),
}
VISION_MODELS: dict[str, AdapterRecipe[VisionModel]] = {
    "fake": AdapterRecipe(FakeVisionModel, NOT_READY),
    "molmo": AdapterRecipe(
        MolmoVisionModel,
        (
            "url",
            "model",
            "picture_size",
            "context_tokens",
            "pictures_per_load",
            "idle_seconds",
            "timeout_seconds",
            "ready_timeout_seconds",
        ),
    ),
    "strata": AdapterRecipe(
        StrataVisionModel,
        (
            "url",
            "model",
            "check_effort",
            "fact_effort",
            "check_max_tokens",
            "fact_max_tokens",
            "picture_size",
            "timeout_seconds",
            "ready_timeout_seconds",
            "release_wait_seconds",
            "release_check_seconds",
        ),
    ),
}
ART_REVIEWERS: dict[str, AdapterRecipe[ArtReviewer]] = {
    "fake": AdapterRecipe(FakeArtReviewer, NOT_READY),
    "claude": AdapterRecipe(ClaudeArtReviewer, ("command", "timeout_seconds")),
}
TEXT_NORMALIZERS: dict[str, AdapterRecipe[TextNormalizer]] = {
    "fake": AdapterRecipe(FakeTextNormalizer, NOT_READY),
    "english": AdapterRecipe(EnglishTextNormalizer, ("pronounce",)),
    "bangla": AdapterRecipe(BanglaTextNormalizer, ("pronounce",)),
}
SPEECH_SYNTHESIZERS: dict[str, AdapterRecipe[SpeechSynthesizer]] = {
    "fake": AdapterRecipe(FakeSpeechSynthesizer, MAKER_OPTIONS),
    "phonon": AdapterRecipe(
        PhononSpeechSynthesizer,
        (
            "url",
            "model",
            "voice",
            "mood_voices",
            "nearest_moods",
            "timeout_seconds",
            "ready_timeout_seconds",
        ),
    ),
    "mlx-audio": AdapterRecipe(
        MlxAudioSpeechSynthesizer,
        (
            "folder",
            "model",
            "voice",
            "mood_voices",
            "nearest_moods",
            "language",
            "seed",
            "timeout_seconds",
            "start_timeout_seconds",
        ),
    ),
    "elevenlabs": AdapterRecipe(
        ElevenLabsSpeechSynthesizer,
        (
            "voice",
            "url",
            "mood_voices",
            "mood_tags",
            "nearest_moods",
            "model",
            "language",
            "stability",
            "similarity_boost",
            "style",
            "speed",
            "output_format",
            "timeout_seconds",
            "ready_timeout_seconds",
        ),
        secret_name="ELEVENLABS_API_KEY",
    ),
    "indicf5": AdapterRecipe(IndicF5SpeechSynthesizer, ("folder", "mood_tags", "timeout_seconds")),
}
ALIGNERS: dict[str, AdapterRecipe[Aligner]] = {
    "fake": AdapterRecipe(FakeAligner, NOT_READY),
    "pauses": AdapterRecipe(
        PauseAligner,
        (
            "sentence_punctuation",
            "loudness_level",
            "shortest_pause_seconds",
            "snap_within_seconds",
        ),
    ),
}
MOTION_GENERATORS: dict[str, AdapterRecipe[MotionGenerator]] = {
    "fake": AdapterRecipe(FakeMotionGenerator, MAKER_OPTIONS),
}
RENDERERS: dict[str, AdapterRecipe[Renderer]] = {
    "fake": AdapterRecipe(FakeRenderer, NOT_READY),
    "pillow": AdapterRecipe(PillowRenderer),
}
VIDEO_FINISHERS: dict[str, AdapterRecipe[VideoFinisher]] = {
    "fake": AdapterRecipe(FakeVideoFinisher, NOT_READY),
    "ffmpeg": AdapterRecipe(FfmpegVideoFinisher, ("crf", "audio_bitrate", "timeout_seconds")),
}
NOTIFIERS: dict[str, AdapterRecipe[Notifier]] = {
    "fake": AdapterRecipe(FakeNotifier, NOT_READY),
    "terminal": AdapterRecipe(TerminalNotifier),
}


# Every secret some adapter needs, so the wiring reads exactly those from `.env`.
SECRET_NAMES = tuple(
    {
        recipe.secret_name
        for table in (
            IMAGE_GENERATORS,
            PICTURE_CHANGERS,
            VISION_MODELS,
            ART_REVIEWERS,
            TEXT_NORMALIZERS,
            SPEECH_SYNTHESIZERS,
            ALIGNERS,
            MOTION_GENERATORS,
            RENDERERS,
            VIDEO_FINISHERS,
            NOTIFIERS,
        )
        for recipe in table.values()
        if recipe.secret_name is not None
    }
)


# The inspector is not a profile port; `reel doctor` names it by this.
VIDEO_INSPECTOR_NAME = "video_inspector"


@dataclass(frozen=True)
class Tools:
    """One adapter for each tool port, as the profile chose them.

    The video inspector is the exception: the profile does not choose it (README 91). It is
    ffmpeg, except beside the fake finisher, whose placeholder file is no video ffmpeg can read.
    The picture changer is None on a page that has none (README 134).
    """

    image_generator: ImageGenerator
    vision_model: VisionModel
    art_reviewer: ArtReviewer
    text_normalizer: TextNormalizer
    speech_synthesizer: SpeechSynthesizer
    aligner: Aligner
    motion_generator: MotionGenerator
    renderer: Renderer
    video_finisher: VideoFinisher
    notifier: Notifier
    video_inspector: VideoInspector
    picture_changer: PictureChanger | None = None

    def by_port(self) -> dict[str, Tool]:
        """Every tool by the name of its port: the profile's ports in order, then the inspector."""
        changer: dict[str, Tool] = (
            {}
            if self.picture_changer is None
            else {ToolPort.PICTURE_CHANGER.value: self.picture_changer}
        )
        return {
            ToolPort.IMAGE_GENERATOR.value: self.image_generator,
            **changer,
            ToolPort.VISION_MODEL.value: self.vision_model,
            ToolPort.ART_REVIEWER.value: self.art_reviewer,
            ToolPort.TEXT_NORMALIZER.value: self.text_normalizer,
            ToolPort.SPEECH_SYNTHESIZER.value: self.speech_synthesizer,
            ToolPort.ALIGNER.value: self.aligner,
            ToolPort.MOTION_GENERATOR.value: self.motion_generator,
            ToolPort.RENDERER.value: self.renderer,
            ToolPort.VIDEO_FINISHER.value: self.video_finisher,
            ToolPort.NOTIFIER.value: self.notifier,
            VIDEO_INSPECTOR_NAME: self.video_inspector,
        }


def build_tools(profile: Profile, secrets: Mapping[str, str] | None = None) -> Tools:
    """Build the adapter the profile names for every tool port.

    `secrets` are the API keys read from the project's `.env` (see `read_secrets`); an adapter
    whose key is missing is still built and says so when asked if it is ready.

    Raises ProfileWrongError for an unknown adapter name or option.
    """
    return Tools(
        image_generator=_build(profile, ToolPort.IMAGE_GENERATOR, IMAGE_GENERATORS, secrets),
        vision_model=_build(profile, ToolPort.VISION_MODEL, VISION_MODELS, secrets),
        art_reviewer=_build(profile, ToolPort.ART_REVIEWER, ART_REVIEWERS, secrets),
        text_normalizer=_build(profile, ToolPort.TEXT_NORMALIZER, TEXT_NORMALIZERS, secrets),
        speech_synthesizer=_build(
            profile, ToolPort.SPEECH_SYNTHESIZER, SPEECH_SYNTHESIZERS, secrets
        ),
        aligner=_build(profile, ToolPort.ALIGNER, ALIGNERS, secrets),
        motion_generator=_build(profile, ToolPort.MOTION_GENERATOR, MOTION_GENERATORS, secrets),
        renderer=_build(profile, ToolPort.RENDERER, RENDERERS, secrets),
        video_finisher=_build(profile, ToolPort.VIDEO_FINISHER, VIDEO_FINISHERS, secrets),
        notifier=_build(profile, ToolPort.NOTIFIER, NOTIFIERS, secrets),
        video_inspector=_build_video_inspector(profile),
        picture_changer=_build(profile, ToolPort.PICTURE_CHANGER, PICTURE_CHANGERS, secrets)
        if ToolPort.PICTURE_CHANGER in profile.settings.adapters
        else None,
    )


def _build_video_inspector(profile: Profile) -> VideoInspector:
    """ffmpeg, unless the finisher is the fake: it writes a placeholder, not a video."""
    if profile.settings.adapters[ToolPort.VIDEO_FINISHER].use == "fake":
        return FakeVideoInspector()
    return FfmpegVideoInspector()


def build_take_cutter(profile: Profile, take: Path) -> TakeCutter:
    """ffmpeg, unless the finisher is the fake: then no tool of the page reads real sound."""
    if profile.settings.adapters[ToolPort.VIDEO_FINISHER].use == "fake":
        return FakeTakeCutter(take)
    return FfmpegTakeCutter(take)


def build_picture_inspector(profile: Profile) -> PictureInspector:
    """Pillow, unless the painter is the fake: it writes a placeholder, not a picture."""
    if profile.settings.adapters[ToolPort.IMAGE_GENERATOR].use == "fake":
        return FakePictureInspector()
    return PillowPictureInspector()


def build_renderer(profile: Profile) -> Renderer:
    """Build only the renderer the profile names, for `reel check` (README 60).

    Validate asks it which characters the font cannot draw. No readiness check is called.
    Raises ProfileWrongError for an unknown adapter name or option.
    """
    return _build(profile, ToolPort.RENDERER, RENDERERS)


def build_script_tools(profile: Profile) -> tuple[TextNormalizer, SpeechSynthesizer]:
    """Build only what `reel script` needs: the number words and the voice's way to write a mood.

    The voice gets no API key, so it cannot speak and cannot spend credits.
    Raises ProfileWrongError for an unknown adapter name or option.
    """
    return (
        _build(profile, ToolPort.TEXT_NORMALIZER, TEXT_NORMALIZERS),
        _build(profile, ToolPort.SPEECH_SYNTHESIZER, SPEECH_SYNTHESIZERS),
    )


def check_choices(profile: Profile) -> None:
    """Check that every adapter name and option in the profile is one the engine knows.

    Builds nothing, so `reel check` can promise `reel make` will not call the profile wrong.
    Raises ProfileWrongError for the first port that is wrong.
    """
    _find_recipe(profile, ToolPort.IMAGE_GENERATOR, IMAGE_GENERATORS)
    if ToolPort.PICTURE_CHANGER in profile.settings.adapters:
        _find_recipe(profile, ToolPort.PICTURE_CHANGER, PICTURE_CHANGERS)
    _find_recipe(profile, ToolPort.VISION_MODEL, VISION_MODELS)
    _find_recipe(profile, ToolPort.ART_REVIEWER, ART_REVIEWERS)
    _find_recipe(profile, ToolPort.TEXT_NORMALIZER, TEXT_NORMALIZERS)
    _find_recipe(profile, ToolPort.SPEECH_SYNTHESIZER, SPEECH_SYNTHESIZERS)
    _find_recipe(profile, ToolPort.ALIGNER, ALIGNERS)
    _find_recipe(profile, ToolPort.MOTION_GENERATOR, MOTION_GENERATORS)
    _find_recipe(profile, ToolPort.RENDERER, RENDERERS)
    _find_recipe(profile, ToolPort.VIDEO_FINISHER, VIDEO_FINISHERS)
    _find_recipe(profile, ToolPort.NOTIFIER, NOTIFIERS)


def _find_recipe[Adapter](
    profile: Profile, port: ToolPort, table: Mapping[str, AdapterRecipe[Adapter]]
) -> AdapterRecipe[Adapter]:
    """The recipe the profile names for this port, once its adapter name and options are known."""
    chosen = profile.settings.adapters[port]
    where = _where(profile, port)
    recipe = table.get(chosen.use)
    if recipe is None:
        known = ", ".join(table)
        raise ProfileWrongError(
            [f"{where}: unknown adapter '{chosen.use}', the known ones are: {known}"]
        )
    unknown_options = [name for name in chosen.options if name not in recipe.option_names]
    if unknown_options:
        allowed = ", ".join(recipe.option_names) or "none"
        raise ProfileWrongError(
            [
                f"{where}: adapter '{chosen.use}' has no option '{name}', "
                f"its options are: {allowed}"
                for name in unknown_options
            ]
        )
    return recipe


def _build[Adapter](
    profile: Profile,
    port: ToolPort,
    table: Mapping[str, AdapterRecipe[Adapter]],
    secrets: Mapping[str, str] | None = None,
) -> Adapter:
    recipe = _find_recipe(profile, port, table)
    chosen = profile.settings.adapters[port]
    options: dict[str, object] = dict(chosen.options)
    if recipe.secret_name is not None:
        options["api_key"] = (secrets or {}).get(recipe.secret_name)
    try:
        return recipe.build(**options)
    except ValueError as error:
        raise ProfileWrongError(
            [f"{_where(profile, port)}: adapter '{chosen.use}': {error}"]
        ) from error


def _where(profile: Profile, port: ToolPort) -> str:
    return f"profile '{profile.name}': settings.toml: adapters.{port.value}"
