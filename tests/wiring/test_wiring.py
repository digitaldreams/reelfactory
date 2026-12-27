"""The wiring picks adapters from the profile and builds the stations in running order."""

import inspect
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from threading import Thread

import pytest
from elevenlabs_server import PlayedElevenLabs
from openai_server import PlayedOpenAi
from PIL import Image
from sample_project import SAMPLE_PROFILE, all_fake_settings, build_project

from reelfactory.adapters.claude import ClaudeArtReviewer
from reelfactory.adapters.comfyui import ComfyUiImageGenerator, ComfyUiPictureChanger
from reelfactory.adapters.drawthings import DrawThingsImageGenerator
from reelfactory.adapters.elevenlabs import ElevenLabsSpeechSynthesizer
from reelfactory.adapters.fakes import FakeImageGenerator, FakeVideoInspector
from reelfactory.adapters.ffmpeg import FfmpegVideoInspector
from reelfactory.adapters.local_disk import LocalDiskJobStore
from reelfactory.adapters.mlx_audio import MlxAudioSpeechSynthesizer
from reelfactory.adapters.ollama import PhononSpeechSynthesizer
from reelfactory.adapters.openai import OpenAiImageGenerator
from reelfactory.adapters.pauses import PauseAligner
from reelfactory.adapters.pillow import PillowRenderer
from reelfactory.adapters.strata import StrataVisionModel
from reelfactory.adapters.system import SystemClock
from reelfactory.adapters.terminal import TerminalNotifier
from reelfactory.application.profile_loader import load_profile
from reelfactory.domain.errors import ProfileWrongError, ToolNotReadyError
from reelfactory.domain.picture_questions import QuestionKind
from reelfactory.domain.profile import PROFILE_FILES, SETTINGS_FILE, Profile, ToolPort
from reelfactory.wiring import prepare_run
from reelfactory.wiring.adapters import (
    ALIGNERS,
    IMAGE_GENERATORS,
    SPEECH_SYNTHESIZERS,
    build_tools,
    check_choices,
)

MAKES_NOTHING = "\n[adapters.image_generator.options]\nmake_nothing = true\n"


def profile_with(settings: str) -> Profile:
    texts = {path: (SAMPLE_PROFILE / path).read_text(encoding="utf-8") for path in PROFILE_FILES}
    return load_profile("sample", {**texts, SETTINGS_FILE: settings})


def test_an_unknown_adapter_name_names_the_port_and_the_known_names() -> None:
    settings = all_fake_settings().replace(
        '[adapters.aligner]\nuse = "fake"', '[adapters.aligner]\nuse = "magic"'
    )

    with pytest.raises(ProfileWrongError) as raised:
        build_tools(profile_with(settings))

    message = str(raised.value)
    assert "adapters.aligner" in message
    assert "unknown adapter 'magic'" in message
    assert "the known ones are: fake" in message


def test_an_unknown_option_names_the_port_the_adapter_and_the_option() -> None:
    settings = all_fake_settings() + "\n[adapters.renderer.options]\nspeed = 3\n"

    with pytest.raises(ProfileWrongError) as raised:
        build_tools(profile_with(settings))

    message = str(raised.value)
    assert "adapters.renderer" in message
    assert "adapter 'fake'" in message
    assert "no option 'speed'" in message


def test_an_option_of_the_wrong_kind_is_a_profile_error() -> None:
    settings = all_fake_settings() + '\n[adapters.image_generator.options]\nmake_nothing = "yes"\n'

    with pytest.raises(ProfileWrongError, match="must be true or false"):
        build_tools(profile_with(settings))


def test_the_make_nothing_option_reaches_the_fake() -> None:
    tools = build_tools(profile_with(all_fake_settings() + MAKES_NOTHING))

    assert tools.image_generator.generate("a ship", "style", Path("unused.png")) is False


def test_the_not_ready_option_reaches_the_fake() -> None:
    settings = all_fake_settings() + '\n[adapters.renderer.options]\nnot_ready = "install ffmpeg"\n'
    tools = build_tools(profile_with(settings))

    with pytest.raises(ToolNotReadyError) as raised:
        tools.renderer.check_ready()

    assert raised.value.fix_hint == "install ffmpeg"
    tools.image_generator.check_ready()


@pytest.mark.parametrize("port", list(ToolPort))
def test_every_port_accepts_the_not_ready_option(port: ToolPort) -> None:
    settings = all_fake_settings() + f'\n[adapters.{port.value}.options]\nnot_ready = "fix it"\n'
    tools = build_tools(profile_with(settings))

    with pytest.raises(ToolNotReadyError) as raised:
        tools.by_port()[port.value].check_ready()

    assert raised.value.fix_hint == "fix it"


def test_tools_are_listed_by_port_in_the_order_of_the_profiles_ports_then_the_inspector() -> None:
    tools = build_tools(profile_with(all_fake_settings()))

    assert list(tools.by_port()) == [*(port.value for port in ToolPort), "video_inspector"]


def test_decision_91_the_video_inspector_is_ffmpeg_with_a_real_finisher() -> None:
    settings = all_fake_settings().replace(
        '[adapters.video_finisher]\nuse = "fake"', '[adapters.video_finisher]\nuse = "ffmpeg"'
    )

    tools = build_tools(profile_with(settings))

    assert isinstance(tools.video_inspector, FfmpegVideoInspector)


def test_decision_91_the_video_inspector_is_a_fake_beside_the_fake_finisher() -> None:
    tools = build_tools(profile_with(all_fake_settings()))

    assert isinstance(tools.video_inspector, FakeVideoInspector)


def test_stations_come_in_running_order_with_the_profiles_adapters(tmp_path: Path) -> None:
    brief = build_project(tmp_path)

    prepared = prepare_run(brief)

    names = [type(station).__name__ for station in prepared.stations]
    assert names == [
        "ValidateStation",
        "PicturesStation",
        "ChangesStation",
        "VoiceStation",
        "MotionStation",
        "RenderStation",
        "CheckStation",
        "ReviewStation",
        "ReportStation",
    ]
    assert isinstance(prepared.stations[1].tools_used[0], FakeImageGenerator)
    assert isinstance(prepared.notifier, TerminalNotifier)


def test_the_fixed_adapters_are_the_real_ones(tmp_path: Path) -> None:
    prepared = prepare_run(build_project(tmp_path))

    assert isinstance(prepared.clock, SystemClock)
    assert isinstance(prepared.job_store, LocalDiskJobStore)


def test_the_project_folder_is_found_from_a_relative_brief_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    build_project(tmp_path)
    monkeypatch.chdir(tmp_path)

    prepared = prepare_run(Path("videos/demo/brief.md"))

    assert prepared.project.place.root == tmp_path.resolve()
    assert prepared.project.place.video_folder == tmp_path.resolve() / "videos" / "demo"


def test_b92_a_retry_uses_the_brief_text_read_at_the_start(tmp_path: Path) -> None:
    brief = build_project(tmp_path)
    prepared = prepare_run(brief)
    prepared.run_once()

    # The manager may wait hours before it retries; the human edits the brief meanwhile.
    edited = brief.read_text(encoding="utf-8").replace("Coffee hills", "Edited title")
    brief.write_text(edited, encoding="utf-8")
    retried = prepared.run_once()

    assert retried.brief.title == "Coffee hills"


@pytest.mark.parametrize("port", list(ToolPort))
def test_check_choices_builds_nothing_and_names_the_wrong_port(port: ToolPort) -> None:
    """A port missing from `check_choices` would let `reel check` pass where `reel make` fails."""
    before = f'[adapters.{port}]\nuse = "fake"'
    settings = all_fake_settings()
    assert before in settings
    settings = settings.replace(before, f'[adapters.{port}]\nuse = "magic"')

    with pytest.raises(ProfileWrongError, match=rf"adapters\.{port}"):
        check_choices(profile_with(settings))


def test_134_a_page_without_a_picture_changer_has_no_changes_station(tmp_path: Path) -> None:
    table = '[adapters.picture_changer]\nuse = "fake"\n'
    settings = all_fake_settings()
    assert table in settings

    prepared = prepare_run(build_project(tmp_path, settings=settings.replace(table, "")))

    assert "ChangesStation" not in [type(station).__name__ for station in prepared.stations]
    assert "picture_changer" not in prepared.tools


def english_settings(options: str = "") -> str:
    english = '[adapters.text_normalizer]\nuse = "english"'
    return all_fake_settings().replace(
        '[adapters.text_normalizer]\nuse = "fake"', english + options
    )


def test_the_english_normalizer_is_built_with_the_profile_pronunciation_list() -> None:
    settings = english_settings('\noptions.pronounce = ["Chittagong = Chit-ta-gong"]')

    tools = build_tools(profile_with(settings))

    assert tools.text_normalizer.to_spoken("Chittagong").text == "Chit-ta-gong"


def test_a_wrong_pronunciation_option_is_a_profile_error() -> None:
    settings = english_settings('\noptions.pronounce = "Chittagong"')

    with pytest.raises(ProfileWrongError, match="pronounce"):
        build_tools(profile_with(settings))


def test_the_phonon_voice_is_chosen_with_its_options_from_the_profile() -> None:
    settings = all_fake_settings().replace(
        '[adapters.speech_synthesizer]\nuse = "fake"',
        '[adapters.speech_synthesizer]\nuse = "phonon"\n\n'
        "[adapters.speech_synthesizer.options]\n"
        'url = "http://127.0.0.1:1234"\nmodel = "phonon"\nvoice = "Imogen"\n'
        'mood_voices = ["curious = Bryony"]\nnearest_moods = ["softly = curious"]\n'
        "timeout_seconds = 60\nready_timeout_seconds = 5\n",
    )

    tools = build_tools(profile_with(settings))

    assert isinstance(tools.speech_synthesizer, PhononSpeechSynthesizer)
    assert tools.speech_synthesizer.voice_for_mood("curious") == "Bryony"
    assert tools.speech_synthesizer.voice_for_mood(None) == "Imogen"
    assert tools.speech_synthesizer.voice_for_mood("softly") == "Bryony"


def test_the_phonon_recipe_offers_every_option_the_voice_takes() -> None:
    """Guards against a new constructor option the profile cannot set."""
    constructor_options = set(inspect.signature(PhononSpeechSynthesizer).parameters)

    assert set(SPEECH_SYNTHESIZERS["phonon"].option_names) == constructor_options


def test_a_bad_phonon_option_is_a_profile_error_naming_the_entry() -> None:
    settings = all_fake_settings().replace(
        '[adapters.speech_synthesizer]\nuse = "fake"',
        '[adapters.speech_synthesizer]\nuse = "phonon"\n\n'
        '[adapters.speech_synthesizer.options]\nmood_voices = ["curious"]\n',
    )

    with pytest.raises(ProfileWrongError, match="'curious' must look like"):
        build_tools(profile_with(settings))


MLX_AUDIO_SETTINGS = (
    '[adapters.speech_synthesizer]\nuse = "mlx-audio"\n\n[adapters.speech_synthesizer.options]\n'
)


def test_the_mlx_audio_voice_is_chosen_with_its_options_from_the_profile() -> None:
    settings = all_fake_settings().replace(
        '[adapters.speech_synthesizer]\nuse = "fake"',
        MLX_AUDIO_SETTINGS + 'model = "phonon-31m-en"\nvoice = "Imogen"\nseed = 7\n'
        'mood_voices = ["curious = Bryony"]\nnearest_moods = ["softly = curious"]\n',
    )

    tools = build_tools(profile_with(settings))

    assert isinstance(tools.speech_synthesizer, MlxAudioSpeechSynthesizer)
    assert tools.speech_synthesizer.voice_for_mood("softly") == "Bryony"
    assert tools.speech_synthesizer.voice_for_mood(None) == "Imogen"


def test_the_mlx_audio_recipe_offers_every_option_except_the_test_hook() -> None:
    constructor_options = set(inspect.signature(MlxAudioSpeechSynthesizer).parameters)

    assert set(SPEECH_SYNTHESIZERS["mlx-audio"].option_names) == constructor_options - {"sleep"}


@pytest.mark.parametrize(
    ("option_line", "name"),
    [
        ('model = "../x"\n', "model"),
        ("seed = -3\n", "seed"),
        ("timeout_seconds = 0\n", "timeout_seconds"),
        ('colour = "red"\n', "colour"),
    ],
)
def test_a_bad_mlx_audio_option_is_a_profile_error_naming_it(option_line: str, name: str) -> None:
    settings = all_fake_settings().replace(
        '[adapters.speech_synthesizer]\nuse = "fake"', MLX_AUDIO_SETTINGS + option_line
    )

    with pytest.raises(ProfileWrongError, match=name):
        build_tools(profile_with(settings))


ELEVENLABS_SETTINGS = (
    '[adapters.speech_synthesizer]\nuse = "elevenlabs"\n\n'
    "[adapters.speech_synthesizer.options]\n"
    'voice = "JBFqnCBsd6RMkjVDRZzb"\nmood_voices = ["excited = 2jEx4hVYePE2ZcBrZfqj"]\n'
    'mood_tags = ["excited = [excited]"]\nspeed = 0.9\n'
)


def test_the_elevenlabs_voice_is_chosen_with_its_options_and_given_the_key() -> None:
    settings = all_fake_settings().replace(
        '[adapters.speech_synthesizer]\nuse = "fake"', ELEVENLABS_SETTINGS
    )

    tools = build_tools(profile_with(settings), {"ELEVENLABS_API_KEY": "the-key"})

    voice = tools.speech_synthesizer
    assert isinstance(voice, ElevenLabsSpeechSynthesizer)
    assert voice.voice_for_mood("excited") == "2jEx4hVYePE2ZcBrZfqj"
    assert voice.tag_for_mood("excited") == "[excited]"


def test_b95_the_elevenlabs_voice_without_a_key_is_built_and_says_it_is_not_ready() -> None:
    settings = all_fake_settings().replace(
        '[adapters.speech_synthesizer]\nuse = "fake"', ELEVENLABS_SETTINGS
    )

    tools = build_tools(profile_with(settings))

    with pytest.raises(ToolNotReadyError, match="ELEVENLABS_API_KEY") as raised:
        tools.speech_synthesizer.check_ready()
    assert ".env" in raised.value.fix_hint


def test_the_key_in_the_projects_env_file_reaches_the_voice_through_prepare_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, elevenlabs: PlayedElevenLabs
) -> None:
    monkeypatch.delenv("ELEVENLABS_API_KEY", raising=False)
    settings = all_fake_settings().replace(
        '[adapters.speech_synthesizer]\nuse = "fake"',
        '[adapters.speech_synthesizer]\nuse = "elevenlabs"\n\n'
        "[adapters.speech_synthesizer.options]\n"
        f'voice = "JBFqnCBsd6RMkjVDRZzb"\nurl = "{elevenlabs.url}"\n',
    )
    brief = build_project(tmp_path, settings=settings)
    (tmp_path / ".env").write_text("ELEVENLABS_API_KEY=key-from-the-env-file\n", encoding="utf-8")

    prepared = prepare_run(brief)
    prepared.tools["speech_synthesizer"].check_ready()

    assert elevenlabs.requests[0].headers["xi-api-key"] == "key-from-the-env-file"


def test_the_key_is_not_an_option_of_the_profile() -> None:
    settings = all_fake_settings().replace(
        '[adapters.speech_synthesizer]\nuse = "fake"',
        ELEVENLABS_SETTINGS + 'api_key = "pasted-by-mistake"\n',
    )

    with pytest.raises(ProfileWrongError, match="no option 'api_key'"):
        build_tools(profile_with(settings))


def test_the_elevenlabs_recipe_offers_every_option_except_the_key() -> None:
    """Guards against a new constructor option the profile cannot set."""
    constructor_options = set(inspect.signature(ElevenLabsSpeechSynthesizer).parameters)

    assert set(SPEECH_SYNTHESIZERS["elevenlabs"].option_names) == constructor_options - {"api_key"}


def test_the_pause_aligner_is_chosen_with_its_options_from_the_profile() -> None:
    settings = all_fake_settings().replace(
        '[adapters.aligner]\nuse = "fake"',
        '[adapters.aligner]\nuse = "pauses"\n\n'
        "[adapters.aligner.options]\n"
        'sentence_punctuation = ";"\nloudness_level = 0.02\n'
        "shortest_pause_seconds = 0.2\nsnap_within_seconds = 1\n",
    )

    tools = build_tools(profile_with(settings))

    assert isinstance(tools.aligner, PauseAligner)


def test_the_pause_aligner_recipe_offers_every_option_the_aligner_takes() -> None:
    """Guards against a new constructor option the profile cannot set."""
    constructor_options = set(inspect.signature(PauseAligner).parameters)

    assert set(ALIGNERS["pauses"].option_names) == constructor_options


def test_a_bad_pause_aligner_option_is_a_profile_error_naming_the_option() -> None:
    settings = all_fake_settings().replace(
        '[adapters.aligner]\nuse = "fake"',
        '[adapters.aligner]\nuse = "pauses"\n\n[adapters.aligner.options]\nloudness_level = 5\n',
    )

    with pytest.raises(ProfileWrongError, match="'loudness_level' must be"):
        build_tools(profile_with(settings))


def test_the_pillow_renderer_is_chosen_from_the_profile() -> None:
    settings = all_fake_settings().replace(
        '[adapters.renderer]\nuse = "fake"', '[adapters.renderer]\nuse = "pillow"'
    )

    tools = build_tools(profile_with(settings))

    assert isinstance(tools.renderer, PillowRenderer)


def test_an_option_given_to_the_pillow_renderer_is_a_profile_error() -> None:
    settings = all_fake_settings().replace(
        '[adapters.renderer]\nuse = "fake"',
        '[adapters.renderer]\nuse = "pillow"\n\n[adapters.renderer.options]\nspeed = 3\n',
    )

    with pytest.raises(ProfileWrongError, match="no option 'speed'"):
        build_tools(profile_with(settings))


def drawthings_settings(options: str = "") -> str:
    return all_fake_settings().replace(
        '[adapters.image_generator]\nuse = "fake"',
        '[adapters.image_generator]\nuse = "drawthings"' + options,
    )


def test_use_drawthings_builds_the_draw_things_painter() -> None:
    settings = drawthings_settings("\noptions.width = 256\noptions.height = 448")

    tools = build_tools(profile_with(settings))

    assert isinstance(tools.image_generator, DrawThingsImageGenerator)


def test_an_unknown_drawthings_option_is_a_profile_error() -> None:
    with pytest.raises(ProfileWrongError, match="no option 'colour'"):
        build_tools(profile_with(drawthings_settings("\noptions.colour = 3")))


def test_a_wrong_drawthings_option_value_is_a_profile_error() -> None:
    with pytest.raises(ProfileWrongError, match="option 'tries'"):
        build_tools(profile_with(drawthings_settings("\noptions.tries = 0")))


def comfyui_settings(options: str = "") -> str:
    return all_fake_settings().replace(
        '[adapters.image_generator]\nuse = "fake"',
        '[adapters.image_generator]\nuse = "comfyui"' + options,
    )


def test_use_comfyui_builds_the_comfyui_painter() -> None:
    settings = comfyui_settings("\noptions.width = 256\noptions.height = 448")

    tools = build_tools(profile_with(settings))

    assert isinstance(tools.image_generator, ComfyUiImageGenerator)


def test_an_unknown_comfyui_option_is_a_profile_error() -> None:
    with pytest.raises(ProfileWrongError, match="no option 'colour'"):
        build_tools(profile_with(comfyui_settings("\noptions.colour = 3")))


def test_a_wrong_comfyui_option_value_is_a_profile_error() -> None:
    with pytest.raises(ProfileWrongError, match="width 450 must be a multiple of 16"):
        build_tools(profile_with(comfyui_settings("\noptions.width = 450")))


def test_b114_seed_is_no_comfyui_option_so_a_profile_cannot_set_it() -> None:
    """`made_from` is built from the profile's options: this keeps the seed out of it."""
    with pytest.raises(ProfileWrongError, match="no option 'seed'"):
        build_tools(profile_with(comfyui_settings("\noptions.seed = 1")))


def comfyui_changer_settings(options: str = "") -> str:
    return all_fake_settings().replace(
        '[adapters.picture_changer]\nuse = "fake"',
        '[adapters.picture_changer]\nuse = "comfyui"' + options,
    )


def test_a_page_may_have_drawthings_for_the_painter_and_comfyui_for_the_changer() -> None:
    settings = comfyui_changer_settings("\noptions.steps = 6").replace(
        '[adapters.image_generator]\nuse = "fake"',
        '[adapters.image_generator]\nuse = "drawthings"\noptions.width = 256\noptions.height = 448',
    )

    tools = build_tools(profile_with(settings))

    assert isinstance(tools.image_generator, DrawThingsImageGenerator)
    assert isinstance(tools.picture_changer, ComfyUiPictureChanger)


def test_the_comfyui_changer_has_no_size_option() -> None:
    with pytest.raises(ProfileWrongError, match="no option 'width'"):
        build_tools(profile_with(comfyui_changer_settings("\noptions.width = 256")))


def test_a_wrong_comfyui_changer_option_value_is_a_profile_error() -> None:
    with pytest.raises(ProfileWrongError, match="option 'steps'"):
        build_tools(profile_with(comfyui_changer_settings("\noptions.steps = 0")))


def strata_settings(options: str = "") -> str:
    return all_fake_settings().replace(
        '[adapters.vision_model]\nuse = "fake"',
        '[adapters.vision_model]\nuse = "strata"' + options,
    )


def test_b21_the_profiles_check_level_reaches_the_request_strata_receives(
    tmp_path: Path,
) -> None:
    """Profile option -> wiring -> adapter -> the request on the wire."""
    received: list[dict[str, object]] = []

    class PlayedStrata(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            received.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            body = json.dumps(
                {"choices": [{"message": {"content": '{"answers": [true]}'}}]}
            ).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format: str, *args: object) -> None:
            return

    server = HTTPServer(("127.0.0.1", 0), PlayedStrata)
    thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
    thread.start()
    picture = tmp_path / "a.png"
    Image.new("RGB", (64, 64)).save(picture)
    url = f"http://127.0.0.1:{server.server_port}/v1"
    settings = strata_settings(
        f'\noptions.url = "{url}"\noptions.check_effort = "minimal"\noptions.check_max_tokens = 77'
    )
    try:
        tools = build_tools(profile_with(settings))
        assert isinstance(tools.vision_model, StrataVisionModel)
        tools.vision_model.answer_yes_no(picture, ["Boat?"], "Judge.", "a boat", QuestionKind.CHECK)
    finally:
        server.shutdown()
        server.server_close()

    assert received[0]["reasoning_effort"] == "minimal"
    assert received[0]["max_tokens"] == 77


def test_an_unknown_strata_option_is_a_profile_error() -> None:
    with pytest.raises(ProfileWrongError, match="no option 'colour'"):
        build_tools(profile_with(strata_settings("\noptions.colour = 3")))


def test_a_wrong_strata_option_value_is_a_profile_error() -> None:
    with pytest.raises(ProfileWrongError, match="option 'check_effort'"):
        build_tools(profile_with(strata_settings('\noptions.check_effort = "extreme"')))


def test_125_drawthings_no_longer_makes_motion() -> None:
    settings = all_fake_settings().replace(
        '[adapters.motion_generator]\nuse = "fake"',
        '[adapters.motion_generator]\nuse = "drawthings"',
    )

    with pytest.raises(ProfileWrongError, match="drawthings"):
        build_tools(profile_with(settings))


def claude_reviewer_settings(options: str = "") -> str:
    claude = '[adapters.art_reviewer]\nuse = "claude"'
    return all_fake_settings().replace('[adapters.art_reviewer]\nuse = "fake"', claude + options)


def test_the_art_reviewer_is_claude_with_the_profile_options() -> None:
    settings = claude_reviewer_settings(
        '\noptions.command = "my-claude"\noptions.timeout_seconds = 60'
    )

    tools = build_tools(profile_with(settings))

    assert isinstance(tools.art_reviewer, ClaudeArtReviewer)
    with pytest.raises(ToolNotReadyError, match="my-claude"):
        tools.art_reviewer.check_ready()


def test_a_wrong_art_reviewer_option_is_a_profile_error() -> None:
    with pytest.raises(ProfileWrongError, match=r"adapters\.art_reviewer.*timeout_seconds"):
        build_tools(profile_with(claude_reviewer_settings('\noptions.timeout_seconds = "slow"')))
    with pytest.raises(ProfileWrongError, match=r"adapters\.art_reviewer.*no option 'effort'"):
        build_tools(profile_with(claude_reviewer_settings('\noptions.effort = "high"')))


def openai_settings(options: str = "") -> str:
    return all_fake_settings().replace(
        '[adapters.image_generator]\nuse = "fake"',
        '[adapters.image_generator]\nuse = "openai"' + options,
    )


def test_use_openai_builds_the_openai_painter_with_the_profiles_options() -> None:
    settings = openai_settings(
        '\n[adapters.image_generator.options]\nquality = "low"\nwidth = 640\nheight = 1024'
    )

    tools = build_tools(profile_with(settings), {"OPENAI_API_KEY": "the-key"})

    assert isinstance(tools.image_generator, OpenAiImageGenerator)


def test_b95_the_openai_painter_without_a_key_is_built_and_says_it_is_not_ready() -> None:
    tools = build_tools(profile_with(openai_settings()))

    with pytest.raises(ToolNotReadyError, match="OPENAI_API_KEY") as raised:
        tools.image_generator.check_ready()
    assert ".env" in raised.value.fix_hint


def test_a_wrong_openai_size_is_a_profile_error_naming_the_option() -> None:
    settings = openai_settings("\n[adapters.image_generator.options]\nwidth = 1000")

    with pytest.raises(ProfileWrongError, match=r"adapter 'openai'.*'width' must be a multiple"):
        build_tools(profile_with(settings))


def test_the_openai_key_is_not_an_option_of_the_profile() -> None:
    settings = openai_settings('\n[adapters.image_generator.options]\napi_key = "pasted"')

    with pytest.raises(ProfileWrongError, match="no option 'api_key'"):
        build_tools(profile_with(settings))


def test_the_key_in_the_projects_env_file_reaches_the_openai_painter(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, openai: PlayedOpenAi
) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    settings = openai_settings(f'\n[adapters.image_generator.options]\nurl = "{openai.url}"')
    brief = build_project(tmp_path, settings=settings)
    (tmp_path / ".env").write_text("OPENAI_API_KEY=key-from-the-env-file\n", encoding="utf-8")

    prepare_run(brief).tools["image_generator"].check_ready()

    assert openai.requests[0].headers["authorization"] == "Bearer key-from-the-env-file"


def test_the_openai_recipe_offers_every_option_except_the_key_and_the_test_hook() -> None:
    """Guards against a new constructor option the profile cannot set."""
    constructor_options = set(inspect.signature(OpenAiImageGenerator).parameters)

    assert set(IMAGE_GENERATORS["openai"].option_names) == constructor_options - {
        "api_key",
        "sleep",
    }
