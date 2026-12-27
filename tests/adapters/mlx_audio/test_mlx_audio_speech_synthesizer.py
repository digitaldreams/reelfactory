"""The mlx-audio voice: options (B118), moods (B33), readiness (B118) and no start yet."""

import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import cast

import pytest
from mlx_audio_folder import PlayedMlxAudio, played_mlx_audio

from reelfactory.adapters.mlx_audio import MlxAudioSpeechSynthesizer
from reelfactory.domain.errors import ToolNotReadyError

# The tests below give wrong types on purpose, which the type checker would refuse.
build_loosely = cast("Callable[..., MlxAudioSpeechSynthesizer]", MlxAudioSpeechSynthesizer)


def voice_in(
    played: PlayedMlxAudio,
    voice: str = "Hugh",
    mood_voices: list[str] | None = None,
) -> MlxAudioSpeechSynthesizer:
    return MlxAudioSpeechSynthesizer(
        folder=str(played.folder), model=played.model, voice=voice, mood_voices=mood_voices
    )


# ---- B33: moods are mapped, never rejected -------------------------------------------------


@pytest.fixture
def moody() -> MlxAudioSpeechSynthesizer:
    return MlxAudioSpeechSynthesizer(
        voice="Hugh",
        mood_voices=["curious = Bryony", "warmly = Freya"],
        nearest_moods=["softly = warmly"],
    )


def test_b33_a_mood_with_its_own_voice_gets_it(moody: MlxAudioSpeechSynthesizer) -> None:
    assert moody.voice_for_mood("curious") == "Bryony"


def test_b33_a_mood_matches_without_regard_to_case_and_spaces(
    moody: MlxAudioSpeechSynthesizer,
) -> None:
    assert moody.voice_for_mood("  Curious ") == "Bryony"


def test_b33_a_mood_the_voice_lacks_borrows_its_nearest_mood(
    moody: MlxAudioSpeechSynthesizer,
) -> None:
    assert moody.voice_for_mood("softly") == "Freya"


@pytest.mark.parametrize("mood", [None, "furious"])
def test_b33_an_unknown_mood_or_no_mood_uses_the_default_voice(
    moody: MlxAudioSpeechSynthesizer, mood: str | None
) -> None:
    assert moody.voice_for_mood(mood) == "Hugh"


def test_b33_the_text_is_sent_as_it_is() -> None:
    voice = MlxAudioSpeechSynthesizer()

    assert voice.text_to_send("Hello there.", "curious") == "Hello there."


# ---- options: each one, and each wrong value -----------------------------------------------


def test_every_option_has_a_default_and_a_good_value_is_accepted() -> None:
    MlxAudioSpeechSynthesizer()
    MlxAudioSpeechSynthesizer(
        folder="~/elsewhere",
        model="qwen3-tts",
        voice="Ryan",
        mood_voices=["curious = Aiden"],
        nearest_moods=["softly = curious"],
        language="en",
        seed=0,
        timeout_seconds=1.5,
        start_timeout_seconds=5,
    )


def test_the_folder_may_start_with_a_tilde(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    voice = MlxAudioSpeechSynthesizer(folder="~/mlx-audio")

    with pytest.raises(ToolNotReadyError) as raised:
        voice.check_ready()

    assert "~" not in str(raised.value)
    assert str(tmp_path / "mlx-audio" / ".venv" / "bin" / "python") in str(raised.value)


def test_the_defaults_are_the_folder_model_and_voice_of_the_setup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    played_mlx_audio(tmp_path, voice_files=["Hugh"])

    MlxAudioSpeechSynthesizer().check_ready()


@pytest.mark.parametrize(
    ("options", "words"),
    [
        ({"folder": ""}, "option 'folder'"),
        ({"folder": 3}, "option 'folder'"),
        ({"model": " "}, "option 'model'"),
        ({"model": "a/b"}, "option 'model'"),
        ({"model": "a\\b"}, "option 'model'"),
        ({"model": ".."}, "option 'model'"),
        ({"model": "x..y"}, "option 'model'"),
        ({"voice": ""}, "option 'voice'"),
        ({"language": 5}, "option 'language'"),
        ({"seed": -1}, "option 'seed'"),
        ({"seed": 1.5}, "option 'seed'"),
        ({"seed": True}, "option 'seed'"),
        ({"timeout_seconds": 0}, "option 'timeout_seconds'"),
        ({"timeout_seconds": True}, "option 'timeout_seconds'"),
        ({"timeout_seconds": "9"}, "option 'timeout_seconds'"),
        ({"start_timeout_seconds": -2}, "option 'start_timeout_seconds'"),
        ({"start_timeout_seconds": False}, "option 'start_timeout_seconds'"),
        ({"mood_voices": ["curious"]}, "'curious' must look like"),
        ({"mood_voices": ["curious = "]}, "needs a mood and a value"),
        ({"mood_voices": ["a = X", "A = Y"]}, "'a' is listed more"),
        ({"mood_voices": "a = b"}, "must be a list"),
        ({"nearest_moods": ["a = b", "a = c"]}, "'a' is listed more"),
        (
            {"mood_voices": ["a = X"], "nearest_moods": ["b = warmy"]},
            "'b = warmy' points to a mood that has no voice",
        ),
    ],
)
def test_a_wrong_option_is_refused_with_a_message_naming_it(
    options: dict[str, object], words: str
) -> None:
    with pytest.raises(ValueError, match=words):
        build_loosely(**options)


# ---- B118: ready or not, in order, starting nothing ----------------------------------------


def test_b118_a_complete_folder_with_known_voices_is_ready(tmp_path: Path) -> None:
    played = played_mlx_audio(tmp_path, voice_files=["Hugh", "Bryony"])

    voice_in(played, mood_voices=["curious = Bryony"]).check_ready()


def test_b118_the_missing_parts_are_named_in_order_with_their_full_path(tmp_path: Path) -> None:
    played = played_mlx_audio(tmp_path, voice_files=["Hugh"])
    voice = voice_in(played)
    order = [
        (played.python, "its Python", "'folder'"),
        (played.model_folder / "config.json", "config.json", "'model'"),
        (played.model_folder / "model.safetensors", "weights", "'model'"),
    ]
    # Remove from the last to the first; each removal makes the earlier part the first missing.
    for part, name, option in reversed(order):
        part.unlink()
        with pytest.raises(ToolNotReadyError) as raised:
            voice.check_ready()
        assert name in str(raised.value)
        assert str(part) in str(raised.value)
        assert "docs/setup.md section 2" in raised.value.fix_hint
        assert option in raised.value.fix_hint


def test_b118_a_wrong_voice_is_named_with_the_voices_there_are_in_a_voices_folder(
    tmp_path: Path,
) -> None:
    played = played_mlx_audio(tmp_path, voice_files=["Hugh", "Captain Silas Blackwater", "Bryony"])

    with pytest.raises(ToolNotReadyError) as raised:
        voice_in(played, voice="Zed", mood_voices=["curious = Nobody"]).check_ready()

    message = str(raised.value)
    assert "'Zed', 'Nobody'" in message
    assert "Bryony, Captain Silas Blackwater, Hugh" in message


def test_b118_an_empty_voices_folder_says_so(tmp_path: Path) -> None:
    played = played_mlx_audio(tmp_path, voice_files=[])
    (played.model_folder / "voices").mkdir(exist_ok=True)

    with pytest.raises(ToolNotReadyError) as raised:
        voice_in(played).check_ready()

    assert f"no voice files in {played.model_folder / 'voices'}" in str(raised.value)
    assert "docs/setup.md section 2" in raised.value.fix_hint


def test_b118_voice_names_match_without_regard_to_case(tmp_path: Path) -> None:
    played = played_mlx_audio(tmp_path, voice_files=["Hugh", "Captain Silas Blackwater"])

    voice_in(played, voice="hugh", mood_voices=["curious = CAPTAIN SILAS BLACKWATER"]).check_ready()


def test_b118_without_a_voices_folder_the_spk_id_names_are_the_voices(tmp_path: Path) -> None:
    played = played_mlx_audio(tmp_path, model="qwen", spk_ids=["serena", "ryan", "aiden"])
    known = MlxAudioSpeechSynthesizer(folder=str(played.folder), model="qwen", voice="Ryan")

    known.check_ready()

    wrong = MlxAudioSpeechSynthesizer(folder=str(played.folder), model="qwen", voice="Hugh")
    with pytest.raises(ToolNotReadyError, match=r"'Hugh'.*aiden, ryan, serena"):
        wrong.check_ready()


def test_b118_a_voices_folder_wins_over_spk_id(tmp_path: Path) -> None:
    played = played_mlx_audio(tmp_path, voice_files=["Hugh"], spk_ids=["ryan"])

    voice_in(played, voice="Hugh").check_ready()
    with pytest.raises(ToolNotReadyError, match="'ryan'"):
        voice_in(played, voice="ryan").check_ready()


def test_b118_a_model_that_cannot_tell_its_voices_is_ready_with_any_voice(tmp_path: Path) -> None:
    played = played_mlx_audio(tmp_path, model="ming")

    voice_in(played, voice="Anyone").check_ready()


@pytest.mark.parametrize("content", ["not json {", "[1, 2]"])
def test_b118_a_config_that_is_not_a_json_object_is_named(tmp_path: Path, content: str) -> None:
    played = played_mlx_audio(tmp_path)
    config = played.model_folder / "config.json"
    config.write_text(content)

    with pytest.raises(ToolNotReadyError) as raised:
        voice_in(played).check_ready()

    assert str(config) in str(raised.value)


def test_b118_checking_starts_nothing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    played = played_mlx_audio(tmp_path, voice_files=["Hugh"])

    def refuse(*args: object, **kwargs: object) -> None:
        raise AssertionError("a process was started")

    monkeypatch.setattr(subprocess, "Popen", refuse)
    voice_in(played).check_ready()
    with pytest.raises(ToolNotReadyError):
        voice_in(played, voice="Zed").check_ready()

    assert not played.was_started()


def test_speaking_is_not_built_yet_and_release_is_safe(tmp_path: Path) -> None:
    voice = MlxAudioSpeechSynthesizer()

    with pytest.raises(ToolNotReadyError, match="cannot speak yet"):
        voice.speak("Hello", None, tmp_path / "line.wav")

    voice.release()
    voice.release()
