"""Contract tests for the renderer port."""

from pathlib import Path

import pytest
from timeline_parts import entry_of, timeline_of

from reelfactory.adapters.fakes import FakeRenderer
from reelfactory.ports.renderer import Renderer


@pytest.fixture(params=[FakeRenderer], ids=["fake"])
def renderer(request: pytest.FixtureRequest) -> Renderer:
    return request.param()


def test_render_fills_the_frames_folder_and_writes_the_audio(
    renderer: Renderer, tmp_path: Path
) -> None:
    picture = tmp_path / "1.png"
    picture.write_bytes(b"picture")
    voice = tmp_path / "1.wav"
    voice.write_bytes(b"voice")
    timeline = timeline_of(entry_of(1, 0, 2, tmp_path))
    frames = tmp_path / "frames"
    audio = tmp_path / "audio.wav"
    renderer.render(timeline, frames, audio)
    assert any(frames.iterdir())
    assert audio.is_file()
