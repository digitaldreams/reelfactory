"""T6.3: coffee-bd's font is found by the asset lookup, and real coffee Bangla passes its check.

The text is copied from the old coffee project: the voice lines of its Bangla script (`[tags]`
removed) and three labels named in its LESSONS, so the check meets real Bangla and not a toy word.
"""

from pathlib import Path

from sample_project import SHARED_FONTS

from reelfactory.adapters.local_disk.project_files import LocalDiskProjectFiles
from reelfactory.adapters.pillow.renderer import PillowRenderer
from reelfactory.application.profile_loader import load_profile
from reelfactory.domain.profile import PROFILE_FILES

REPO = SHARED_FONTS.parents[1]
COFFEE = REPO / "profiles" / "coffee-bd"
INTER = SHARED_FONTS / "InterDisplay-Bold.ttf"

# Labels from the coffee project's LESSONS: a year, a stamp and a month range with an en dash.
SCREEN_TEXT = ("১৯৩৩", "প্রমাণ নেই", "নভেম্বর\u2013জানুয়ারি")

COFFEE_VOICE_LINES = (
    "দাঁড়ান... আপনার সকালের কফি? এটা আবিষ্কার করেছিল... একটা ছাগল! সত্যি বলছি!",
    "কিংবদন্তি বলে... হাজার বছরেরও আগে, ইথিওপিয়ার সবুজ পাহাড়ে থাকত এক তরুণ রাখাল... তার নাম কালদি।",
    "একদিন, তার ছাগলগুলো খেয়ে ফেলল কিছু টকটকে লাল ফল... আর শুরু করল নাচ! সারা রাত ধরে!",
    "কালদি ফলগুলো নিয়ে ছুটে গেল এক সন্ন্যাসীর কাছে। সন্ন্যাসী সেগুলো ছুঁড়ে ফেললেন... আগুনে!",
    "আহা... সেই সুবাস! পৃথিবীর প্রথম রোস্টেড কফি!",
    "ইথিওপিয়া থেকে ইয়েমেন... ইয়েমেন থেকে ইস্তানবুল... তারপর, সারা পৃথিবীতে!",
    "আজ কফি বানানোর কত উপায়! ড্রিপ... মোকা পট... কিংবা এক কাপ সহজ, নিখুঁত কফি।",
    "কফি বিনস বাংলাদেশ! টাটকা রোস্ট করা বিনস, পৌঁছে যাবে আপনার দরজায়। আজই অর্ডার করুন!",
)

REAL_COFFEE_TEXT = " ".join((*SCREEN_TEXT, *COFFEE_VOICE_LINES))


def coffee_font_path() -> Path:
    files = {name: (COFFEE / name).read_text(encoding="utf-8") for name in PROFILE_FILES}
    font_name = load_profile("coffee-bd", files).settings.text.font
    found = LocalDiskProjectFiles(REPO).find_asset(font_name, REPO / "videos" / "any", "coffee-bd")
    assert found is not None
    return found


def test_the_coffee_font_is_found_in_shared_and_not_copied_into_the_theme() -> None:
    """Decision 108: coffee-bd names the shared font, and the lookup finds the one file."""
    assert coffee_font_path() == SHARED_FONTS / "HindSiliguri-Bold.ttf"
    assert not (COFFEE / "theme" / "fonts").exists()


def test_b05_real_coffee_bangla_has_no_missing_character_with_the_coffee_font() -> None:
    missing = PillowRenderer().characters_it_cannot_draw(REAL_COFFEE_TEXT, coffee_font_path())

    assert missing == ()


def test_b05_the_same_real_text_warns_with_a_latin_only_font() -> None:
    missing = PillowRenderer().characters_it_cannot_draw(REAL_COFFEE_TEXT, INTER)

    assert "ক" in missing
    assert "ো" in missing
    assert "।" in missing
