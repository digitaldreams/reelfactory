"""T7.1b: the openai-demo page makes a whole video with OpenAI's pictures played by a local server.

Everything reads the real `profiles/openai-demo` and `videos/openai-demo/brief.md`. Only the `url`
option is pointed at the played server, and the tools outside this test's scope (voice, aligner,
renderer, finisher) are fakes. No test here can reach api.openai.com: the key is a made-up one in
the environment (a real `.env` is never read, as the project root is a temporary folder), and
the settings the test writes hold no OpenAI address but the played server's.
"""

import json
import tomllib
from pathlib import Path
from shutil import copy2, copytree

import pytest
from openai_server import KEY, PlayedOpenAi, Reply, picture_reply
from sample_project import SHARED_FONTS
from typer.testing import CliRunner

from reelfactory.cli import app
from reelfactory.domain.exit_codes import ExitCode

REPO = SHARED_FONTS.parents[1]
PROFILE = REPO / "profiles" / "openai-demo"
ADAPTERS_START = "# One adapter for each tool port."
OTHER_TOOLS_MARK = "# The vision model, motion generator and art reviewer are fakes"
PROFILE_URL_LINE = 'url = "https://api.openai.com"'

# The tools this test does not cover. The text normalizer stays the real English one.
OTHER_TOOLS = """
[adapters.vision_model]
use = "fake"

[adapters.motion_generator]
use = "fake"

[adapters.art_reviewer]
use = "fake"

[adapters.text_normalizer]
use = "english"

[adapters.speech_synthesizer]
use = "fake"

[adapters.aligner]
use = "fake"

[adapters.renderer]
use = "fake"

[adapters.video_finisher]
use = "fake"

[adapters.notifier]
use = "terminal"
"""

runner = CliRunner()


def settings_with(url: str, extra_options: str = "") -> str:
    """The profile's own text, but OpenAI's `url` is the played server's, the rest fakes.

    The profile's image generator section (model, quality, size) stays as written, so a test
    that reads those values proves what is sent.
    """
    text = (PROFILE / "settings.toml").read_text(encoding="utf-8")
    start = text.index(ADAPTERS_START)
    end = text.index(OTHER_TOOLS_MARK)
    head, image_generator = text[:start], text[start:end]
    assert PROFILE_URL_LINE in image_generator  # else the test would call the real address
    played = image_generator.replace(PROFILE_URL_LINE, f'url = "{url}"')
    return head + played + extra_options + OTHER_TOOLS


def copy_openai_demo(root: Path, url: str, extra_options: str = "") -> Path:
    """Copy the real page and brief into `root`, point OpenAI at `url`, return the brief's path."""
    copytree(PROFILE, root / "profiles" / "openai-demo")
    copytree(SHARED_FONTS, root / "shared" / "fonts")
    video = root / "videos" / "openai-demo"
    video.mkdir(parents=True)
    copy2(REPO / "videos" / "openai-demo" / "brief.md", video / "brief.md")
    settings = settings_with(url, extra_options)
    (root / "profiles" / "openai-demo" / "settings.toml").write_text(settings, encoding="utf-8")
    return video / "brief.md"


@pytest.fixture(autouse=True)
def made_up_key(monkeypatch: pytest.MonkeyPatch) -> None:
    """The key is the played server's, so no real key is ever read or sent."""
    monkeypatch.setenv("OPENAI_API_KEY", KEY)


def test_the_page_names_its_openai_picture_settings() -> None:
    """The profile is honest about its price and its fakes, and waits for nobody (T7.1b)."""
    settings = tomllib.loads((PROFILE / "settings.toml").read_text(encoding="utf-8"))

    assert settings["adapters"]["image_generator"]["use"] == "openai"
    assert settings["pictures"]["options"] == 1
    assert settings["waiting"]["retries"] == 0
    assert settings["adapters"]["vision_model"]["use"] == "fake"
    assert settings["adapters"]["speech_synthesizer"]["use"] == "mlx-audio"


def test_check_passes_on_the_brief_with_no_warning(tmp_path: Path) -> None:
    brief = copy_openai_demo(tmp_path, "http://127.0.0.1:9")

    result = runner.invoke(app, ["check", str(brief)])

    assert result.exit_code == ExitCode.BUILT_CLEAN, result.output
    assert result.output.strip() == "The brief is ready."


def test_b10_make_asks_for_three_pictures_at_the_profiles_size_quality_and_model_and_makes_a_video(
    openai: PlayedOpenAi, tmp_path: Path
) -> None:
    brief = copy_openai_demo(tmp_path, openai.url)
    options = tomllib.loads((PROFILE / "settings.toml").read_text(encoding="utf-8"))["adapters"][
        "image_generator"
    ]["options"]

    result = runner.invoke(app, ["make", str(brief)])

    assert result.exit_code == ExitCode.BUILT_CLEAN, result.output
    pictures = [r for r in openai.requests if r.path == "/v1/images/generations"]
    assert len(pictures) == 3  # one option for each of the 3 scenes, no backup used
    for request in pictures:
        assert request.body["size"] == f"{options['width']}x{options['height']}"  # B10
        assert request.body["quality"] == options["quality"]
        assert request.body["model"] == options["model"]
        assert request.headers["authorization"] == f"Bearer {KEY}"
    assert (brief.parent / "output" / "openai-demo-1.mp4").is_file()
    job = json.loads((brief.parent / "job.json").read_text(encoding="utf-8"))
    assert "pictures" in {record["station"] for record in job["records"]}


def test_a_busy_openai_is_not_asked_again_by_the_manager_because_retries_is_0(
    openai: PlayedOpenAi, tmp_path: Path
) -> None:
    busy = Reply(503, b'{"error": {"message": "busy", "type": "server_error", "code": null}}')
    model_found = Reply(200, b'{"id": "gpt-image-2.6-flare"}')
    openai.reply(model_found, busy)  # the readiness look-up passes, then every picture is busy
    # One try inside the adapter, so the test does not wait. The manager's retries stay 0.
    one_try = "tries = 1\n"
    brief = copy_openai_demo(tmp_path, openai.url, one_try)

    result = runner.invoke(app, ["make", str(brief)])

    assert result.exit_code == ExitCode.STOPPED_BY_ERROR, result.output
    assert "Gave up after 0 retries" in result.output
    pictures = [r for r in openai.requests if r.method == "POST"]
    assert len(pictures) == 1  # asked once, never again


def test_114_after_a_stop_halfway_the_next_run_asks_only_for_the_missing_pictures(
    openai: PlayedOpenAi, tmp_path: Path
) -> None:
    busy = Reply(503, b'{"error": {"message": "busy", "type": "server_error", "code": null}}')
    model_found = Reply(200, b'{"id": "gpt-image-2.6-flare"}')
    openai.reply(model_found, picture_reply(), busy)  # picture 1 is made, picture 2 is busy
    brief = copy_openai_demo(tmp_path, openai.url, "tries = 1\n")

    stopped = runner.invoke(app, ["make", str(brief)])

    assert stopped.exit_code == ExitCode.STOPPED_BY_ERROR, stopped.output
    assert len([r for r in openai.requests if r.method == "POST"]) == 2
    openai.requests.clear()
    openai.reply()  # OpenAI is well again

    result = runner.invoke(app, ["make", str(brief)])

    assert result.exit_code == ExitCode.BUILT_CLEAN, result.output
    assert len([r for r in openai.requests if r.method == "POST"]) == 2  # 3 scenes, 1 kept
