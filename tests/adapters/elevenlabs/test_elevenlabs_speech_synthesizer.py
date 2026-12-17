"""The ElevenLabs voice against a played ElevenLabs (tests/elevenlabs_server.py).

No test here calls the real API: it costs credits (owner rule). The one real test is in
`test_elevenlabs_real.py` and runs only when the owner asks.
"""

import json
import wave
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import cast
from urllib.parse import parse_qs, urlsplit

import pytest
from elevenlabs_server import KEY, SOUND, PlayedElevenLabs

from reelfactory.adapters.elevenlabs import ElevenLabsSpeechSynthesizer
from reelfactory.domain.errors import TemporaryError, ToolNotReadyError

GEORGE = "JBFqnCBsd6RMkjVDRZzb"
RAHAT = "2jEx4hVYePE2ZcBrZfqj"
CAFE = "কফি"


def voice_at(
    server: PlayedElevenLabs,
    voice: str = GEORGE,
    api_key: str | None = KEY,
    mood_voices: list[str] | None = None,
    mood_tags: list[str] | None = None,
    nearest_moods: list[str] | None = None,
    speed: float | None = None,
) -> ElevenLabsSpeechSynthesizer:
    return ElevenLabsSpeechSynthesizer(
        voice=voice,
        api_key=api_key,
        url=server.url,
        mood_voices=mood_voices,
        mood_tags=mood_tags,
        nearest_moods=nearest_moods,
        speed=speed,
    )


# ---- B33: moods are mapped, never rejected -------------------------------------------------


@pytest.fixture
def moody() -> ElevenLabsSpeechSynthesizer:
    return ElevenLabsSpeechSynthesizer(
        voice=GEORGE,
        mood_voices=["curious = AAA", "warmly = BBB"],
        mood_tags=["curious = [curious]", "warmly = [warmly]"],
        nearest_moods=["softly = warmly"],
    )


def test_b33_a_mood_with_its_own_voice_and_tag_gets_them(
    moody: ElevenLabsSpeechSynthesizer,
) -> None:
    assert moody.voice_for_mood("  Curious ") == "AAA"
    assert moody.tag_for_mood("curious") == "[curious]"


def test_b33_a_mood_the_profile_lacks_borrows_its_nearest_mood(
    moody: ElevenLabsSpeechSynthesizer,
) -> None:
    assert moody.voice_for_mood("softly") == "BBB"
    assert moody.tag_for_mood("softly") == "[warmly]"


@pytest.mark.parametrize("mood", [None, "furious"])
def test_b33_an_unknown_mood_or_none_uses_the_default_voice_and_no_tag(
    moody: ElevenLabsSpeechSynthesizer, mood: str | None
) -> None:
    assert moody.voice_for_mood(mood) == GEORGE
    assert moody.tag_for_mood(mood) is None


@pytest.mark.parametrize(
    ("build", "message"),
    [
        (lambda: ElevenLabsSpeechSynthesizer(voice=" "), "'voice' must be text that is not empty"),
        (lambda: ElevenLabsSpeechSynthesizer(voice="a", model=""), "'model' must be text"),
        (lambda: ElevenLabsSpeechSynthesizer(voice="a", language=" "), "'language' must be text"),
        (lambda: ElevenLabsSpeechSynthesizer(voice="a", url="ftp://x"), "must start with http"),
        (lambda: ElevenLabsSpeechSynthesizer(voice="a", timeout_seconds=0), "'timeout_seconds'"),
        (lambda: ElevenLabsSpeechSynthesizer(voice="a", timeout_seconds=True), "'timeout_seconds'"),
        (lambda: ElevenLabsSpeechSynthesizer(voice="a", ready_timeout_seconds=0), "'ready_time"),
        (lambda: ElevenLabsSpeechSynthesizer(voice="a", stability=True), "'stability' must be"),
        (
            lambda: ElevenLabsSpeechSynthesizer(voice="a", speed=cast("float", "fast")),
            "'speed' must be a number",
        ),
        (lambda: ElevenLabsSpeechSynthesizer(voice="a", output_format="mp3_44100_128"), "pcm_"),
        (lambda: ElevenLabsSpeechSynthesizer(voice="a", mood_tags=["x"]), "'x' must look like"),
        (lambda: ElevenLabsSpeechSynthesizer(voice="a", mood_voices=["a = X", "A = Y"]), "'a' is"),
        (
            lambda: ElevenLabsSpeechSynthesizer(voice="a", nearest_moods=["b = warmy"]),
            "'b = warmy' points to a mood",
        ),
    ],
)
def test_a_bad_option_is_refused_with_a_message_naming_it(
    build: Callable[[], ElevenLabsSpeechSynthesizer], message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        build()


# ---- speaking -----------------------------------------------------------------------------


def test_speak_posts_to_the_voice_with_the_key_and_writes_a_wav(
    elevenlabs: PlayedElevenLabs, tmp_path: Path
) -> None:
    output = tmp_path / "voice" / "scene-1.wav"

    assert voice_at(elevenlabs).speak(CAFE, None, output) is True

    (request,) = elevenlabs.requests
    assert request.method == "POST"
    assert urlsplit(request.path).path == f"/v1/text-to-speech/{GEORGE}"
    assert parse_qs(urlsplit(request.path).query) == {"output_format": ["pcm_24000"]}
    assert request.headers["xi-api-key"] == KEY
    assert request.body == {"text": CAFE, "model_id": "eleven_v3", "language_code": "bn"}
    with wave.open(str(output)) as audio:
        assert audio.getframerate() == 24000
        assert audio.getnchannels() == 1
        assert audio.getsampwidth() == 2
        assert audio.readframes(audio.getnframes()) == SOUND


def test_the_rate_of_the_output_format_is_the_rate_of_the_wav(
    elevenlabs: PlayedElevenLabs, tmp_path: Path
) -> None:
    voice = ElevenLabsSpeechSynthesizer(
        voice=GEORGE, api_key=KEY, url=elevenlabs.url, output_format="pcm_16000"
    )
    voice.speak(CAFE, None, tmp_path / "a.wav")

    assert "output_format=pcm_16000" in elevenlabs.requests[0].path
    with wave.open(str(tmp_path / "a.wav")) as audio:
        assert audio.getframerate() == 16000


def test_the_mood_picks_the_voice_and_puts_its_tag_before_the_text_sent(
    elevenlabs: PlayedElevenLabs, tmp_path: Path
) -> None:
    voice = voice_at(
        elevenlabs, mood_voices=[f"excited = {RAHAT}"], mood_tags=["excited = [excited]"]
    )

    voice.speak(CAFE, "excited", tmp_path / "a.wav")

    (request,) = elevenlabs.requests
    assert urlsplit(request.path).path.endswith(RAHAT)
    assert request.body["text"] == f"[excited] {CAFE}"


def test_only_the_voice_settings_that_are_set_are_sent(
    elevenlabs: PlayedElevenLabs, tmp_path: Path
) -> None:
    voice_at(elevenlabs, speed=0.9).speak(CAFE, None, tmp_path / "a.wav")

    assert elevenlabs.requests[0].body["voice_settings"] == {"speed": 0.9}


def test_a_voice_never_receives_digits(elevenlabs: PlayedElevenLabs, tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="never receives digits"):
        voice_at(elevenlabs).speak("২০২৮", None, tmp_path / "a.wav")
    with pytest.raises(ValueError, match="never receives digits"):
        voice_at(elevenlabs).speak("2028", None, tmp_path / "a.wav")
    assert elevenlabs.requests == []


def test_an_empty_answer_is_a_weak_result_and_writes_nothing(
    elevenlabs: PlayedElevenLabs, tmp_path: Path
) -> None:
    elevenlabs.reply(200, b"")

    assert voice_at(elevenlabs).speak(CAFE, None, tmp_path / "a.wav") is False
    assert not (tmp_path / "a.wav").exists()


def error_body(code: str, message: str, status: int) -> bytes:
    detail = {"type": "x", "code": code, "message": message, "status": status}
    return json.dumps({"detail": detail}).encode()


def test_a_voice_that_needs_a_paid_plan_stops_with_the_fix(
    elevenlabs: PlayedElevenLabs, tmp_path: Path
) -> None:
    body = error_body("paid_plan_required", "Free users cannot use library voices", 402)
    elevenlabs.reply(402, body)

    with pytest.raises(ToolNotReadyError, match="Free users cannot use library voices") as raised:
        voice_at(elevenlabs, voice=RAHAT).speak(CAFE, None, tmp_path / "a.wav")

    assert "needs a paid ElevenLabs plan" in raised.value.fix_hint
    assert GEORGE in raised.value.fix_hint


def older_error_body(code: str, message: str) -> bytes:
    """The older shape: the code sits in `status`."""
    return json.dumps({"detail": {"status": code, "message": message}}).encode()


@pytest.mark.parametrize("status", [400, 401, 429])
@pytest.mark.parametrize(
    "shape", [error_body, lambda code, message, _: older_error_body(code, message)]
)
def test_credits_used_up_is_a_stop_whatever_the_status_and_shape(
    elevenlabs: PlayedElevenLabs,
    tmp_path: Path,
    status: int,
    shape: Callable[[str, str, int], bytes],
) -> None:
    elevenlabs.reply(status, shape("quota_exceeded", "insufficient quota", status))

    with pytest.raises(ToolNotReadyError, match="insufficient quota") as raised:
        voice_at(elevenlabs).speak(CAFE, None, tmp_path / "a.wav")

    assert "credits are used up: wait for the monthly reset or upgrade" in raised.value.fix_hint


@pytest.mark.parametrize("status", [401, 403])
def test_unusual_activity_is_a_stop_naming_the_code(
    elevenlabs: PlayedElevenLabs, tmp_path: Path, status: int
) -> None:
    elevenlabs.reply(status, error_body("detected_unusual_activity", "Free tier disabled", status))

    with pytest.raises(ToolNotReadyError, match=r"detected_unusual_activity.*Free tier disabled"):
        voice_at(elevenlabs).speak(CAFE, None, tmp_path / "a.wav")


def test_a_paid_plan_refusal_in_the_older_shape_gets_the_same_fix(
    elevenlabs: PlayedElevenLabs, tmp_path: Path
) -> None:
    elevenlabs.reply(402, older_error_body("paid_plan_required", "library voices"))

    with pytest.raises(ToolNotReadyError) as raised:
        voice_at(elevenlabs, voice=RAHAT).speak(CAFE, None, tmp_path / "a.wav")

    assert "needs a paid ElevenLabs plan" in raised.value.fix_hint


@pytest.mark.parametrize(
    ("status", "body"),
    [
        (401, b"{}"),
        (401, older_error_body("invalid_api_key", "bad")),
        (400, error_body("invalid_api_key", "bad", 400)),
    ],
)
def test_a_bad_key_is_one_stop_whatever_the_status_and_shape(
    elevenlabs: PlayedElevenLabs, tmp_path: Path, status: int, body: bytes
) -> None:
    elevenlabs.reply(status, body)

    with pytest.raises(ToolNotReadyError) as raised:
        voice_at(elevenlabs).speak(CAFE, None, tmp_path / "a.wav")

    assert "check ELEVENLABS_API_KEY in .env" in raised.value.fix_hint


def test_too_many_requests_at_once_stays_temporary(
    elevenlabs: PlayedElevenLabs, tmp_path: Path
) -> None:
    elevenlabs.reply(429, error_body("too_many_concurrent_requests", "slow down", 429))

    with pytest.raises(TemporaryError):
        voice_at(elevenlabs).speak(CAFE, None, tmp_path / "a.wav")


def test_b95_credits_used_up_also_stops_the_readiness_check(
    elevenlabs: PlayedElevenLabs,
) -> None:
    elevenlabs.reply(400, error_body("quota_exceeded", "insufficient quota", 400))

    with pytest.raises(ToolNotReadyError, match="insufficient quota") as raised:
        voice_at(elevenlabs).check_ready()

    assert "credits are used up" in raised.value.fix_hint


def test_a_refused_language_names_the_status_and_message(
    elevenlabs: PlayedElevenLabs, tmp_path: Path
) -> None:
    elevenlabs.reply(400, error_body("unsupported_language", "model does not support bn", 400))

    with pytest.raises(ToolNotReadyError, match=r"status 400.*does not support bn"):
        voice_at(elevenlabs).speak(CAFE, None, tmp_path / "a.wav")


def test_a_bad_key_names_the_variable_never_the_key(
    elevenlabs: PlayedElevenLabs, tmp_path: Path
) -> None:
    elevenlabs.reply(401, error_body("invalid_api_key", "Invalid API key", 401))

    with pytest.raises(ToolNotReadyError) as raised:
        voice_at(elevenlabs).speak(CAFE, None, tmp_path / "a.wav")

    assert "ELEVENLABS_API_KEY" in raised.value.fix_hint
    assert KEY not in str(raised.value) + raised.value.fix_hint


def test_too_many_requests_is_a_temporary_error_with_the_retry_time_when_given(
    elevenlabs: PlayedElevenLabs, tmp_path: Path
) -> None:
    elevenlabs.reply(
        429, error_body("too_many_requests", "quota used up", 429), {"Retry-After": "90"}
    )

    with pytest.raises(TemporaryError, match=r"429.*quota used up") as raised:
        voice_at(elevenlabs).speak(CAFE, None, tmp_path / "a.wav")

    assert raised.value.retry_at is not None
    wait = (raised.value.retry_at - datetime.now(UTC)).total_seconds()
    assert 80 < wait <= 90


def test_too_many_requests_without_a_hint_has_no_retry_time(
    elevenlabs: PlayedElevenLabs, tmp_path: Path
) -> None:
    elevenlabs.reply(429, b"slow down")

    with pytest.raises(TemporaryError) as raised:
        voice_at(elevenlabs).speak(CAFE, None, tmp_path / "a.wav")

    assert raised.value.retry_at is None


def test_a_server_error_is_a_temporary_error(elevenlabs: PlayedElevenLabs, tmp_path: Path) -> None:
    elevenlabs.reply(503, b"busy")

    with pytest.raises(TemporaryError, match="503"):
        voice_at(elevenlabs).speak(CAFE, None, tmp_path / "a.wav")


def test_speaking_without_a_key_names_the_variable_and_sends_nothing(
    elevenlabs: PlayedElevenLabs, tmp_path: Path
) -> None:
    with pytest.raises(ToolNotReadyError, match="ELEVENLABS_API_KEY is not set") as raised:
        voice_at(elevenlabs, api_key=None).speak(CAFE, None, tmp_path / "a.wav")

    assert ".env" in raised.value.fix_hint
    assert elevenlabs.requests == []


def test_an_unreachable_server_says_to_check_the_connection(tmp_path: Path) -> None:
    gone = ElevenLabsSpeechSynthesizer(voice=GEORGE, api_key=KEY, url="http://127.0.0.1:9")

    with pytest.raises(ToolNotReadyError, match="cannot be reached") as raised:
        gone.speak(CAFE, None, tmp_path / "a.wav")

    assert "internet" in raised.value.fix_hint


# ---- readiness (B95) -----------------------------------------------------------------------


def test_b95_ready_when_every_voice_is_found_and_nothing_is_spoken(
    elevenlabs: PlayedElevenLabs,
) -> None:
    voice_at(elevenlabs, mood_voices=[f"excited = {RAHAT}"]).check_ready()

    assert [(r.method, r.path) for r in elevenlabs.requests] == [
        ("GET", f"/v1/voices/{GEORGE}"),
        ("GET", f"/v1/voices/{RAHAT}"),
    ]
    assert elevenlabs.requests[0].headers["xi-api-key"] == KEY


def test_b95_not_ready_without_a_key_names_the_env_fix(elevenlabs: PlayedElevenLabs) -> None:
    with pytest.raises(ToolNotReadyError, match="ELEVENLABS_API_KEY") as raised:
        voice_at(elevenlabs, api_key=None).check_ready()

    assert raised.value.fix_hint == "put ELEVENLABS_API_KEY=... in the project's .env"
    assert elevenlabs.requests == []


def test_b95_not_ready_with_a_key_that_is_not_accepted(elevenlabs: PlayedElevenLabs) -> None:
    elevenlabs.reply(401, error_body("invalid_api_key", "Invalid API key", 401))

    with pytest.raises(ToolNotReadyError, match="does not accept the key") as raised:
        voice_at(elevenlabs).check_ready()

    assert "the key in .env is not accepted" in raised.value.fix_hint
    assert KEY not in str(raised.value) + raised.value.fix_hint


def test_b95_not_ready_when_a_voice_is_not_found_names_the_voice(
    elevenlabs: PlayedElevenLabs,
) -> None:
    elevenlabs.reply_to_voice("Nobody", 404)

    with pytest.raises(ToolNotReadyError, match="no voice 'Nobody'") as raised:
        voice_at(elevenlabs, voice="Nobody").check_ready()

    assert "settings.toml" in raised.value.fix_hint


def test_b95_not_ready_when_the_server_cannot_be_reached() -> None:
    gone = ElevenLabsSpeechSynthesizer(voice=GEORGE, api_key=KEY, url="http://127.0.0.1:9")

    with pytest.raises(ToolNotReadyError, match="cannot be reached"):
        gone.check_ready()


def test_release_does_nothing_and_is_safe_twice(elevenlabs: PlayedElevenLabs) -> None:
    voice = voice_at(elevenlabs)
    voice.release()
    voice.release()
    assert elevenlabs.requests == []
