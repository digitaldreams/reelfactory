"""The local IndicF5 voice against a stand-in program, so no model is loaded."""

import json
from pathlib import Path
from typing import cast

import pytest
from indicf5_folder import played_indicf5

from reelfactory.adapters.indicf5 import IndicF5SpeechSynthesizer
from reelfactory.domain.errors import TemporaryError, ToolNotReadyError, UnknownError


def test_it_runs_say_py_in_its_own_folder_with_the_moods_tag(tmp_path: Path) -> None:
    folder = played_indicf5(tmp_path)
    voice = IndicF5SpeechSynthesizer(str(folder), ["warm = warmly"])
    output = tmp_path / "voice" / "scene-1.wav"

    assert voice.speak("কফি", "Warm", output) is True

    called = json.loads((tmp_path / "called.json").read_text())
    assert called["arguments"] == ["say.py", "-o", str(output), "--", "[warmly] কফি"]
    assert Path(called["folder"]) == folder.resolve()
    assert output.read_text(encoding="utf-8") == "[warmly] কফি"


def test_a_mood_that_is_not_listed_gets_no_tag() -> None:
    voice = IndicF5SpeechSynthesizer("/anywhere", ["warm = warmly"])

    assert voice.text_to_send("কফি", "sleepy") == "কফি"
    assert voice.text_to_send("কফি", None) == "কফি"


def test_no_sound_is_a_weak_result_and_an_old_file_does_not_hide_it(tmp_path: Path) -> None:
    voice = IndicF5SpeechSynthesizer(str(played_indicf5(tmp_path, writes=False)))
    output = tmp_path / "scene-1.wav"
    output.write_text("the old line")

    assert voice.speak("কফি", None, output) is False
    assert not output.exists()


def test_a_failure_shows_the_programs_last_words(tmp_path: Path) -> None:
    voice = IndicF5SpeechSynthesizer(
        str(played_indicf5(tmp_path, code=1, err="unknown mood [sad]\n"))
    )

    with pytest.raises(UnknownError, match=r"unknown mood \[sad\]"):
        voice.speak("কফি", None, tmp_path / "scene-1.wav")


def test_a_voice_that_takes_too_long_is_a_temporary_error(tmp_path: Path) -> None:
    voice = IndicF5SpeechSynthesizer(str(played_indicf5(tmp_path, sleep=5)), timeout_seconds=0.5)

    with pytest.raises(TemporaryError, match=r"did not finish in 0\.5 seconds"):
        voice.speak("কফি", None, tmp_path / "scene-1.wav")


def test_a_missing_folder_is_not_ready_and_names_the_option(tmp_path: Path) -> None:
    voice = IndicF5SpeechSynthesizer(str(tmp_path / "nowhere"))

    with pytest.raises(ToolNotReadyError) as ready:
        voice.check_ready()
    with pytest.raises(ToolNotReadyError):
        voice.speak("কফি", None, tmp_path / "scene-1.wav")

    assert "nowhere" in str(ready.value)
    assert "'folder'" in ready.value.fix_hint


@pytest.mark.parametrize("folder", ["", " ", 3])
def test_a_wrong_folder_option_is_refused(folder: object) -> None:
    with pytest.raises(ValueError, match="'folder'"):
        IndicF5SpeechSynthesizer(cast(str, folder))  # a profile file can hold any value


@pytest.mark.parametrize("timeout", [0, -1, True, "long"])
def test_a_wrong_timeout_is_refused(timeout: object) -> None:
    with pytest.raises(ValueError, match="'timeout_seconds'"):
        IndicF5SpeechSynthesizer("/anywhere", timeout_seconds=cast(float, timeout))


@pytest.mark.parametrize(
    "tags", ["warm = warmly", ["warm"], ["= warmly"], [3], ["warm = a", "Warm = b"]]
)
def test_wrong_mood_tags_are_refused(tags: object) -> None:
    with pytest.raises(ValueError, match="'mood_tags'"):
        IndicF5SpeechSynthesizer("/anywhere", cast(list[str], tags))
