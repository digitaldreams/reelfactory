"""T6.5: the coffee page's moods all reach its voice with a tag, and no face is painted unasked.

Everything here reads the real `profiles/coffee-bd` files. The voice is built through the wiring
with no API key and no network, so nothing is spoken and no credit is spent.
"""

import re
from pathlib import Path

from elevenlabs_server import PlayedElevenLabs
from sample_project import SHARED_FONTS

from reelfactory.adapters.elevenlabs import ElevenLabsSpeechSynthesizer
from reelfactory.application.brief_reader import read_brief
from reelfactory.application.profile_loader import load_profile
from reelfactory.application.voice_script import write_voice_script
from reelfactory.domain.profile import PROFILE_FILES, SETTINGS_FILE, Profile
from reelfactory.wiring.adapters import build_script_tools, build_tools

REPO = SHARED_FONTS.parents[1]
COFFEE = REPO / "profiles" / "coffee-bd"
LIAM = "TX3LPaxmHKxFdv7VOQHJ"

MOODS_LINE = re.compile(r"^- Moods this page offers: (.+)\.$", re.MULTILINE)
TEMPLATE = re.compile(r"<!-- brief-template:start -->(.*?)<!-- brief-template:end -->", re.DOTALL)
MOOD_FIELD = re.compile(r"^- Mood: (.+)$", re.MULTILINE)


def coffee_profile() -> Profile:
    files = {path: (COFFEE / path).read_text(encoding="utf-8") for path in PROFILE_FILES}
    return load_profile("coffee-bd", files)


def coffee_voice() -> ElevenLabsSpeechSynthesizer:
    voice = build_tools(coffee_profile()).speech_synthesizer
    assert isinstance(voice, ElevenLabsSpeechSynthesizer)
    return voice


def moods_the_guide_offers() -> list[str]:
    """The guide's mood list; a missing or empty list fails here, never passes silently."""
    found = MOODS_LINE.search(coffee_profile().guide)
    assert found is not None, "the guide has no line 'Moods this page offers: ...'"
    moods = [mood.strip().lower() for mood in found.group(1).split(",") if mood.strip()]
    assert moods, "the guide's mood list is empty"
    return moods


def moods_in_the_guide_template() -> list[str]:
    found = TEMPLATE.search(coffee_profile().guide)
    assert found is not None, "the guide has no brief template"
    moods = [mood.strip() for mood in MOOD_FIELD.findall(found.group(1))]
    assert moods, "the guide's template has no Mood line"
    return moods


def test_b33_every_mood_the_guide_offers_reaches_the_voice_with_a_tag() -> None:
    voice = coffee_voice()

    for mood in moods_the_guide_offers():
        assert voice.tag_for_mood(mood) is not None, f"mood '{mood}' has no tag"
        assert voice.voice_for_mood(mood) == LIAM


def test_b33_every_mood_in_the_guides_template_is_offered_and_tagged() -> None:
    offered = moods_the_guide_offers()
    voice = coffee_voice()

    for mood in moods_in_the_guide_template():
        assert mood in offered, f"template mood '{mood}' is not in the guide's list"
        assert voice.tag_for_mood(mood) is not None


def test_b33_the_softly_tag_is_not_offered_because_it_came_out_quieter() -> None:
    voice = coffee_voice()

    assert "softly" not in moods_the_guide_offers()
    assert voice.tag_for_mood("softly") is None


def test_the_picture_check_refuses_a_visible_face_and_the_style_does_not_ask_for_children() -> None:
    profile = coffee_profile()

    assert any("human face" in question.text for question in profile.check_questions)
    assert "child" not in profile.picture_style.lower()
    assert "no faces" in profile.picture_style.lower()


def test_the_coffee_voice_sends_v4_with_bangla_the_moods_tag_and_stability_only(
    elevenlabs: PlayedElevenLabs, tmp_path: Path
) -> None:
    """Played server: no network, no key, no credit. v4 takes no `style` or `speed`."""
    settings = (COFFEE / SETTINGS_FILE).read_text(encoding="utf-8")
    pointed = settings.replace('# url = "https://api.elevenlabs.io"', f'url = "{elevenlabs.url}"')
    assert pointed != settings
    files = {path: (COFFEE / path).read_text(encoding="utf-8") for path in PROFILE_FILES}
    profile = load_profile("coffee-bd", {**files, SETTINGS_FILE: pointed})
    voice = build_tools(profile, {"ELEVENLABS_API_KEY": "test-key"}).speech_synthesizer

    assert voice.speak("কফি", "excited", tmp_path / "scene-1.wav") is True

    (request,) = elevenlabs.requests
    assert request.body["model_id"] == "eleven_v4"
    assert request.body["language_code"] == "bn"
    assert request.body["text"] == "[excited] কফি"
    assert request.body["voice_settings"] == {"stability": 0.0}


def test_the_coffee_script_has_bangla_number_words_tags_and_the_pages_break() -> None:
    profile = coffee_profile()
    text_normalizer, voice = build_script_tools(profile)
    lines = [("১ মিনিট অপেক্ষা করুন।", "excited"), ("আজই বানিয়ে দেখুন!", "calm")]
    front = '+++\nschema = 1\nid = "demo"\nprofile = "coffee-bd"\ntitle = "T"\n+++\n\n'
    scenes = [
        f"## Scene {number}\n- Line: {line}\n- Mood: {mood}\n- Picture: A cup\n\n"
        for number, (line, mood) in enumerate(lines, start=1)
    ]

    script = write_voice_script(
        read_brief(front + "".join(scenes)),
        text_normalizer,
        voice,
        profile.settings.voice_script.line_break,
    )

    assert script == ("[excited] এক মিনিট অপেক্ষা করুন।\n\n[long pause]\n\n[warmly] আজই বানিয়ে দেখুন!")
