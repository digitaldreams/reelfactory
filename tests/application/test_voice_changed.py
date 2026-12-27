"""T19.3: a finished reel run again with another voice speaks again and paints nothing again.

A voice line notes which adapter and options made it, so a new voice speaks every line anew.
The pictures do not depend on the voice, so they stay (this is why switching the demo pages to
mlx-audio costs openai-demo nothing). The tests run on fakes and save the job on disk.
"""

from pathlib import Path

import pytest
from factory_line import FactoryLine
from test_painter_kept import BRIEF, CHANGE_FILE, RED, Policy, page

from reelfactory.adapters.local_disk import LocalDiskJobStore
from reelfactory.domain.profile import Profile, ToolPort


def with_voice(base: Profile, use: str, options: dict[str, object] | None = None) -> Profile:
    """The same page with another voice adapter (a name and plain option values)."""
    adapters = dict(base.settings.adapters)
    adapters[ToolPort.SPEECH_SYNTHESIZER] = adapters[ToolPort.SPEECH_SYNTHESIZER].model_copy(
        update={"use": use, "options": options or {}}
    )
    settings = base.settings.model_copy(update={"adapters": adapters})
    return base.model_copy(update={"settings": settings})


def line_on(root: Path, profile: Profile) -> FactoryLine:
    line = FactoryLine(root, profile)
    line.job_store = LocalDiskJobStore()
    line.picture_inspector.paint_top(line.video_folder / CHANGE_FILE, RED)
    line.files.write_text(line.video_folder, line.brief_path, BRIEF)
    return line


@pytest.mark.parametrize("policy", ["keep", "repaint"])
@pytest.mark.parametrize(
    ("use", "options"),
    [("voice-two", {}), ("voice-one", {"model": "another"})],
    ids=["another voice adapter", "another voice option"],
)
def test_a_finished_reel_with_another_voice_speaks_again_and_paints_nothing(
    tmp_path: Path, policy: Policy, use: str, options: dict[str, object]
) -> None:
    base = page(policy, "painter-one", {"size": 1}, "changer-one")
    first = line_on(tmp_path, with_voice(base, "voice-one"))
    first.run()
    assert len(first.painter.calls) > 0
    assert len(first.changer.calls) > 0

    again = line_on(tmp_path, with_voice(base, use, options))
    again.run()

    assert len(again.painter.calls) == 0
    assert len(again.changer.calls) == 0
    assert len(again.synthesizer.calls) == len(first.synthesizer.calls)
