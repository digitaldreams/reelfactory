"""Contract tests for the renderer port."""

from pathlib import Path

import pytest

from reelfactory.adapters.fakes import FakeRenderer
from reelfactory.domain.media import Timeline, TimelineEntry
from reelfactory.ports.renderer import Renderer


@pytest.fixture(params=[FakeRenderer], ids=["fake"])
def renderer(request: pytest.FixtureRequest) -> Renderer:
    return request.param()


def test_render_fills_the_frames_folder_and_writes_the_audio(
    renderer: Renderer, tmp_path: Path
) -> None:
    picture = tmp_path / "a.png"
    picture.write_bytes(b"picture")
    voice = tmp_path / "a.wav"
    voice.write_bytes(b"voice")
    timeline = Timeline(
        entries=(
            TimelineEntry(
                scene_number=1, start=0, length=2, picture_path=picture, voice_path=voice
            ),
        )
    )
    frames = tmp_path / "frames"
    audio = tmp_path / "audio.wav"
    renderer.render(timeline, frames, audio)
    assert any(frames.iterdir())
    assert audio.is_file()
