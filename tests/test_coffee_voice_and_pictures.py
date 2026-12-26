"""T6.5: the coffee page's moods all reach its voice with a tag, and no face is painted unasked.

Everything here reads the real `profiles/coffee-bd` files. The voice is built through the wiring
only, so nothing is spoken.
"""

import re

from sample_project import SHARED_FONTS

from reelfactory.adapters.indicf5 import IndicF5SpeechSynthesizer
from reelfactory.application.brief_reader import read_brief
from reelfactory.application.profile_loader import load_profile
from reelfactory.application.voice_script import write_voice_script
from reelfactory.domain.profile import PROFILE_FILES, Profile
from reelfactory.wiring.adapters import build_script_tools, build_tools

REPO = SHARED_FONTS.parents[1]
COFFEE = REPO / "profiles" / "coffee-bd"
# The moods the local voice has a sample for (coffee/tts/ref/moods.json).
VOICE_MOODS = ("warmly", "excited", "curious", "proudly")

MOODS_LINE = re.compile(r"^- Moods this page offers: (.+)\.$", re.MULTILINE)
TEMPLATE = re.compile(r"<!-- brief-template:start -->(.*?)<!-- brief-template:end -->", re.DOTALL)
MOOD_FIELD = re.compile(r"^- Mood: (.+)$", re.MULTILINE)


def coffee_profile() -> Profile:
    files = {path: (COFFEE / path).read_text(encoding="utf-8") for path in PROFILE_FILES}
    return load_profile("coffee-bd", files)


def coffee_voice() -> IndicF5SpeechSynthesizer:
    voice = build_tools(coffee_profile()).speech_synthesizer
    assert isinstance(voice, IndicF5SpeechSynthesizer)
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
        assert voice.tag_for_mood(mood) in VOICE_MOODS, f"mood '{mood}' has no sample"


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


def test_b113_the_coffee_page_speaks_with_its_own_voice_only_while_the_take_is_missing() -> None:
    take = coffee_profile().settings.voice_take

    assert take is not None
    assert take.when_missing == "speak"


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
