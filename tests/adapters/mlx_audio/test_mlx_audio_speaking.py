"""The mlx-audio voice speaks (B117, B112, B93, B94) on a played program: no real model.

Every test leaves no process and no temporary folder: the fixture releases each voice at its
end, also when the test failed, and the root of the temporary folders must then be empty.
"""

import os
import tempfile
import time
import wave
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import cast

import pytest
from mlx_audio_folder import PlayedMlxAudio, played_mlx_audio

from reelfactory.adapters.mlx_audio import MlxAudioSpeechSynthesizer
from reelfactory.domain.errors import TemporaryError, ToolNotReadyError

MakeVoice = Callable[..., MlxAudioSpeechSynthesizer]

# Options come as a keyword list, which the type checker cannot match one by one.
build_loosely = cast("MakeVoice", MlxAudioSpeechSynthesizer)


def no_wait(_: float) -> None:
    """The adapter's short waits need not really happen."""


def is_running(process_id: int) -> bool:
    try:
        os.kill(process_id, 0)
    except ProcessLookupError:
        return False
    return True


@pytest.fixture
def temp_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Where the temporary folders go: empty again means nothing is left."""
    root = tmp_path / "temporary"
    root.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(root))
    return root


@pytest.fixture
def make_voice(temp_root: Path) -> Iterator[MakeVoice]:
    """Make voices on a played folder; every one is released at the end of the test."""
    made: list[MlxAudioSpeechSynthesizer] = []

    def make(played: PlayedMlxAudio, **options: object) -> MlxAudioSpeechSynthesizer:
        settings: dict[str, object] = {
            "folder": str(played.folder),
            "model": played.model,
            "voice": "Hugh",
            "timeout_seconds": 20,
            "start_timeout_seconds": 20,
            "sleep": no_wait,
        }
        voice = build_loosely(**{**settings, **options})
        made.append(voice)
        return voice

    yield make
    for voice in made:
        voice.release()
    assert list(temp_root.iterdir()) == []  # no folder is left, failure paths included


@pytest.fixture
def played(tmp_path: Path) -> PlayedMlxAudio:
    return played_mlx_audio(tmp_path / "play", voice_files=["Hugh", "Bryony"])


def say(voice: MlxAudioSpeechSynthesizer, tmp_path: Path, mood: str | None = None) -> bool:
    return voice.speak("Hello there.", mood, tmp_path / "out" / "line.wav")


# ---- B117: the engine starts it at the first line, in a safe way, and leaves nothing -------


def test_b117_nothing_is_started_before_the_first_line(
    played: PlayedMlxAudio, make_voice: MakeVoice, temp_root: Path
) -> None:
    voice = make_voice(played)

    voice.check_ready()
    voice.release()

    assert not played.was_started()
    assert list(temp_root.iterdir()) == []


def test_b117_the_start_command_environment_and_folders(
    played: PlayedMlxAudio, make_voice: MakeVoice, tmp_path: Path, temp_root: Path
) -> None:
    say(make_voice(played), tmp_path)

    (start,) = played.starts()
    arguments = start["arguments"]
    assert isinstance(arguments, list)
    port = arguments[arguments.index("--port") + 1]
    (temp,) = temp_root.iterdir()
    assert arguments[:2] == ["-m", "mlx_audio.server"]
    assert arguments[arguments.index("--host") + 1] == "127.0.0.1"
    assert arguments[arguments.index("--log-dir") + 1] == str(temp / "logs")
    assert arguments[arguments.index("--allowed-origins") + 1] == f"http://127.0.0.1:{port}"
    assert start["environment"] == {"HF_HUB_OFFLINE": "1"}
    assert Path(str(start["folder"])).resolve() == temp.resolve()
    assert [r["path"] for r in played.requests() if r["method"] == "GET"] == ["/v1/models"]


def test_b117_it_starts_once_for_many_lines_and_stops_on_release(
    played: PlayedMlxAudio, make_voice: MakeVoice, tmp_path: Path, temp_root: Path
) -> None:
    voice = make_voice(played)

    assert say(voice, tmp_path)
    assert say(voice, tmp_path)
    (process_id,) = played.process_ids()
    assert is_running(process_id)
    voice.release()

    assert not is_running(process_id)
    assert list(temp_root.iterdir()) == []


def test_b117_release_is_safe_twice_and_the_next_line_starts_it_again(
    played: PlayedMlxAudio, make_voice: MakeVoice, tmp_path: Path, temp_root: Path
) -> None:
    voice = make_voice(played)
    voice.release()
    say(voice, tmp_path)
    voice.release()
    voice.release()

    assert say(voice, tmp_path)

    first, second = played.process_ids()
    assert first != second
    assert not is_running(first)
    assert is_running(second)
    voice.release()
    assert list(temp_root.iterdir()) == []


def test_b117_a_program_that_ended_between_two_lines_is_started_again(
    played: PlayedMlxAudio, make_voice: MakeVoice, tmp_path: Path
) -> None:
    voice = make_voice(played)
    say(voice, tmp_path)
    os.kill(played.process_ids()[0], 9)

    assert say(voice, tmp_path)
    assert len(played.process_ids()) == 2


# ---- the request ----------------------------------------------------------------------------


def test_the_request_holds_the_model_path_line_voice_and_wav_and_nothing_more(
    played: PlayedMlxAudio, make_voice: MakeVoice, tmp_path: Path
) -> None:
    say(make_voice(played), tmp_path)

    (request,) = [r for r in played.requests() if r["method"] == "POST"]
    assert request["path"] == "/v1/audio/speech"
    assert request["content_type"] == "application/json"
    assert request["body"] == {
        "model": str(played.model_folder),
        "input": "Hello there.",
        "voice": "Hugh",
        "response_format": "wav",
    }


def test_the_language_and_the_seed_are_sent_only_when_set(
    played: PlayedMlxAudio, make_voice: MakeVoice, tmp_path: Path
) -> None:
    say(make_voice(played, language="en", seed=0), tmp_path)

    (body,) = played.asked_to_speak()
    assert body["lang_code"] == "en"
    assert body["seed"] == 0
    assert not {"temperature", "instruct", "speed"} & set(body)


def test_a_mood_chooses_the_voice(
    played: PlayedMlxAudio, make_voice: MakeVoice, tmp_path: Path
) -> None:
    voice = make_voice(played, mood_voices=["curious = Bryony"])

    say(voice, tmp_path, "curious")
    say(voice, tmp_path, "furious")

    assert [body["voice"] for body in played.asked_to_speak()] == ["Bryony", "Hugh"]


def test_the_line_is_sent_as_it_is(
    played: PlayedMlxAudio, make_voice: MakeVoice, tmp_path: Path
) -> None:
    """The station turns numbers into words first (tests/application/test_voice.py)."""
    line = "It was twenty twenty-eight, and three hundred and fifty."

    make_voice(played).speak(line, "curious", tmp_path / "line.wav")

    (body,) = played.asked_to_speak()
    assert body["input"] == line


# ---- the sound -------------------------------------------------------------------------------


def test_the_sound_is_written_as_a_wav_and_the_folder_is_made(
    played: PlayedMlxAudio, make_voice: MakeVoice, tmp_path: Path
) -> None:
    assert say(make_voice(played), tmp_path)

    with wave.open(str(tmp_path / "out" / "line.wav")) as sound:
        assert sound.getframerate() == 24000
        assert sound.getnframes() > 0


NOT_SOUND_BODIES = [
    "",
    "<html>not audio</html>",
    "RIFF\x00\x00\x00\x00WAVEfmt \x00\x00\x00\x00",
]


@pytest.mark.parametrize("body", NOT_SOUND_BODIES, ids=["empty body", "html body", "no data chunk"])
def test_b94_a_200_answer_that_is_not_a_wav_gives_false_and_writes_nothing(
    tmp_path: Path, make_voice: MakeVoice, body: str
) -> None:
    played = played_mlx_audio(tmp_path / "play", body=body)

    assert say(make_voice(played), tmp_path) is False

    assert not (tmp_path / "out").exists()


def test_b94_a_wav_with_an_empty_data_chunk_gives_false_and_writes_nothing(
    tmp_path: Path, make_voice: MakeVoice
) -> None:
    played = played_mlx_audio(tmp_path / "play", no_sound=True)

    assert say(make_voice(played), tmp_path) is False

    assert not (tmp_path / "out").exists()


# ---- refusals are never asked again ----------------------------------------------------------


def test_a_400_is_not_ready_with_the_servers_words_cut_to_200_characters(
    tmp_path: Path, make_voice: MakeVoice
) -> None:
    words = "Voice 'Zed' not found. Available: " + ", ".join(f"v{n}" for n in range(200))
    played = played_mlx_audio(
        tmp_path / "play",
        error_status=400,
        error_body='{"detail": "' + words + '"}',
        error_kind="application/json",
    )

    with pytest.raises(ToolNotReadyError) as raised:
        say(make_voice(played), tmp_path)

    assert "Voice 'Zed' not found. Available: v0, v1" in str(raised.value)
    assert words[:200] in str(raised.value)
    assert words[:201] not in str(raised.value)
    assert "reel doctor" in raised.value.fix_hint
    assert len(played.asked_to_speak()) == 1
    assert len(played.process_ids()) == 1
    assert not (tmp_path / "out").exists()


def test_a_500_that_failed_to_load_the_model_is_not_ready_with_a_hint_on_the_model(
    tmp_path: Path, make_voice: MakeVoice
) -> None:
    played = played_mlx_audio(
        tmp_path / "play", error_status=500, error_body="Failed to load model: no such folder"
    )

    with pytest.raises(ToolNotReadyError) as raised:
        say(make_voice(played), tmp_path)

    assert "Failed to load model: no such folder" in str(raised.value)
    assert "option 'model'" in raised.value.fix_hint
    assert len(played.asked_to_speak()) == 1


def test_another_4xx_is_not_ready_and_another_5xx_is_temporary(
    tmp_path: Path, make_voice: MakeVoice
) -> None:
    refused = played_mlx_audio(tmp_path / "a", error_status=422, error_body="bad field")
    busy = played_mlx_audio(tmp_path / "b", error_status=503, error_body="busy")

    with pytest.raises(ToolNotReadyError, match="bad field"):
        say(make_voice(refused), tmp_path)
    with pytest.raises(TemporaryError, match="busy"):
        say(make_voice(busy), tmp_path)

    assert len(refused.asked_to_speak()) == 1
    assert len(busy.asked_to_speak()) == 1  # a server that answers is not asked again


def test_an_answer_that_breaks_off_while_the_program_runs_is_a_refusal_with_its_log_line(
    tmp_path: Path, make_voice: MakeVoice
) -> None:
    """Found by trying: a wrong voice in Qwen is HTTP 200 and a body that breaks off (B112)."""
    played = played_mlx_audio(tmp_path / "play", breaks_off=True)
    voice = make_voice(played, voice="Nobody")

    with pytest.raises(ToolNotReadyError) as raised:
        say(voice, tmp_path)

    assert "ValueError: Speaker 'Nobody' is not supported" in str(raised.value)
    assert "voice 'Nobody'" in str(raised.value)
    assert "'voice' and 'model'" in raised.value.fix_hint
    assert len(played.asked_to_speak()) == 1
    assert len(played.process_ids()) == 1  # not a lost connection: no new start, no second ask
    assert not (tmp_path / "out").exists()


def test_a_broken_answer_whose_log_has_no_error_line_shows_the_last_log_lines(
    tmp_path: Path, make_voice: MakeVoice
) -> None:
    played = played_mlx_audio(tmp_path / "play", breaks_off=True, quiet_log=True, log_lines=30)

    with pytest.raises(ToolNotReadyError) as raised:
        say(make_voice(played), tmp_path)

    assert "log line 30" in str(raised.value)
    assert "log line 18" not in str(raised.value)  # only the last twelve lines


# ---- trouble that starts the program again once ---------------------------------------------


def test_b93_a_program_that_ends_on_the_first_line_is_started_again_and_asked_once_more(
    tmp_path: Path, make_voice: MakeVoice
) -> None:
    played = played_mlx_audio(tmp_path / "play", dies_on_the_first_start=True)

    assert say(make_voice(played), tmp_path) is True

    first, second = played.process_ids()
    assert not is_running(first)
    assert is_running(second)
    assert len(played.asked_to_speak()) == 2


def test_b93_a_program_that_ends_twice_is_a_temporary_error(
    tmp_path: Path, make_voice: MakeVoice, temp_root: Path
) -> None:
    played = played_mlx_audio(tmp_path / "play", dies_on_every_ask=True)
    voice = make_voice(played)

    with pytest.raises(TemporaryError, match="stopped twice"):
        say(voice, tmp_path)

    assert len(played.process_ids()) == 2
    assert not any(is_running(process_id) for process_id in played.process_ids())
    assert list(temp_root.iterdir()) == []
    assert not (tmp_path / "out").exists()


def test_b93_a_line_that_takes_longer_than_the_time_is_asked_again_once_then_temporary(
    tmp_path: Path, make_voice: MakeVoice
) -> None:
    """The program is silent: no headers come before the time is up."""
    played = played_mlx_audio(tmp_path / "play", hangs=True)
    voice = make_voice(played, timeout_seconds=0.5)

    with pytest.raises(TemporaryError, match="stopped twice"):
        say(voice, tmp_path)

    assert len(played.asked_to_speak()) == 2
    assert not any(is_running(process_id) for process_id in played.process_ids())


def test_b93_b112_time_up_while_the_sound_is_read_is_asked_again_once_then_temporary(
    tmp_path: Path, make_voice: MakeVoice
) -> None:
    """The real server sends 200 and headers first, then makes the voice: not a refusal."""
    played = played_mlx_audio(tmp_path / "play", hangs_after_headers=True)
    voice = make_voice(played, timeout_seconds=0.5)

    with pytest.raises(TemporaryError, match="stopped twice"):
        say(voice, tmp_path)

    assert len(played.asked_to_speak()) == 2
    assert len(played.process_ids()) == 2
    assert not any(is_running(process_id) for process_id in played.process_ids())
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize(
    "behaviour",
    ["hangs_on_the_first_start", "hangs_after_headers_on_the_first_start"],
)
def test_b93_a_hang_that_does_not_come_again_after_a_restart_gives_the_line(
    tmp_path: Path, make_voice: MakeVoice, behaviour: str
) -> None:
    played = played_mlx_audio(tmp_path / "play")
    played.change_behaviour(**{behaviour: True})
    voice = make_voice(played, timeout_seconds=0.5)

    assert say(voice, tmp_path) is True

    first, second = played.process_ids()
    assert not is_running(first)
    assert is_running(second)
    assert len(played.asked_to_speak()) == 2


def test_b112_a_broken_answer_from_a_program_that_ended_is_started_again_once(
    tmp_path: Path, make_voice: MakeVoice
) -> None:
    """The real wait for the ending: the program may look alive a moment after its socket closes."""
    played = played_mlx_audio(tmp_path / "play", breaks_off=True, ends_after_breaking=True)

    with pytest.raises(TemporaryError, match="stopped twice"):
        say(make_voice(played, sleep=time.sleep), tmp_path)

    assert len(played.process_ids()) == 2


# ---- a start that fails is not ready, with a hint --------------------------------------------


def test_a_program_that_never_answers_its_address_is_not_ready_and_leaves_nothing(
    tmp_path: Path, make_voice: MakeVoice, temp_root: Path
) -> None:
    played = played_mlx_audio(tmp_path / "play", never_answers_models=True)

    with pytest.raises(ToolNotReadyError) as raised:
        say(make_voice(played, start_timeout_seconds=0.5), tmp_path)

    assert "did not answer in 0.5 seconds" in str(raised.value)
    assert "docs/setup.md section 2" in raised.value.fix_hint
    assert not any(is_running(process_id) for process_id in played.process_ids())
    assert list(temp_root.iterdir()) == []


def test_a_program_that_ends_at_the_start_is_not_ready_with_its_log(
    tmp_path: Path, make_voice: MakeVoice, temp_root: Path
) -> None:
    played = played_mlx_audio(tmp_path / "play", dies_at_start=True, log_lines=3)

    with pytest.raises(ToolNotReadyError) as raised:
        say(make_voice(played), tmp_path)

    assert "ended before it answered" in str(raised.value)
    assert "log line 3" in str(raised.value)
    assert list(temp_root.iterdir()) == []


def test_a_python_that_cannot_be_started_is_not_ready_naming_the_folder(
    tmp_path: Path, make_voice: MakeVoice, temp_root: Path
) -> None:
    played = played_mlx_audio(tmp_path / "play")
    played.python.unlink()

    with pytest.raises(ToolNotReadyError, match="cannot be started") as raised:
        say(make_voice(played), tmp_path)

    assert str(played.folder) in str(raised.value)
    assert "option 'folder'" in raised.value.fix_hint
    assert list(temp_root.iterdir()) == []
