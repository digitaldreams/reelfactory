"""The label contrast check (B60): the WCAG ratio of the label colour against its pill colour."""

import pytest

from reelfactory.application.brief_reader import read_brief
from reelfactory.application.checks import CHECKS, contrast_ratio, label_contrast, run_checks
from reelfactory.domain.profile import CheckSettings
from reelfactory.domain.timeline import TextLook

BRIEF = read_brief(
    '+++\nschema = 1\nid = "demo"\nprofile = "sample"\ntitle = "T"\n+++\n\n'
    "## Scene 1\n- Line: One two three four.\n- Picture: A ship\n- Backup: A boat\n\n"
    "## Facts and sources\n| Claim | Source | Sure? |\n|---|---|---|\n| A | https://x.org | yes |\n"
)


def look(label: str, pill: str) -> TextLook:
    return TextLook(
        title_size=120,
        title_colour="#FFFFFF",
        title_height=520,
        title_outline_colour="#1A1A1A",
        title_outline_width=12,
        label_size=62,
        label_colour=label,
        label_height=300,
        label_background_colour=pill,
        label_padding=28,
        label_gap=20,
        widest_line=960,
    )


def test_b60_black_on_white_is_21_and_the_same_colour_is_1() -> None:
    assert contrast_ratio("#000000", "#FFFFFF") == pytest.approx(21)
    assert contrast_ratio("#FFFFFF", "#000000") == pytest.approx(21)
    assert contrast_ratio("#777777", "#777777") == pytest.approx(1)


def test_b60_the_ratio_matches_a_known_wcag_value() -> None:
    """#767676 on white is the well-known smallest grey that just passes 4.5."""
    assert contrast_ratio("#767676", "#FFFFFF") == pytest.approx(4.54, abs=0.01)


def test_b60_our_profiles_pill_has_a_high_contrast() -> None:
    assert contrast_ratio("#FFFFFF", "#2B2B2B") > 14


def warnings_for(text: TextLook, minimum: float) -> tuple[str, ...]:
    checks = {"label_contrast": CheckSettings(min=minimum)}
    return tuple(w.message for w in run_checks(BRIEF, checks, text=text))


def test_b60_a_ratio_exactly_at_the_min_is_not_warned_and_just_below_is() -> None:
    text = look("#FFFFFF", "#888888")
    ratio = contrast_ratio("#FFFFFF", "#888888")

    assert warnings_for(text, ratio) == ()
    assert len(warnings_for(text, ratio + 0.001)) == 1


def test_b60_the_order_of_the_two_colours_does_not_matter() -> None:
    dark_on_light = look("#2B2B2B", "#FFFFFF")
    assert warnings_for(dark_on_light, 4.5) == ()


def test_b60_a_check_that_is_off_gives_nothing() -> None:
    checks = {"label_contrast": CheckSettings(on=False, min=4.5)}
    assert run_checks(BRIEF, checks, text=look("#FFFFFF", "#FFFFFE")) == ()


def test_b60_without_a_text_look_the_check_has_nothing_to_read() -> None:
    assert run_checks(BRIEF, {"label_contrast": CheckSettings(min=4.5)}) == ()


def test_b60_the_check_takes_only_a_min() -> None:
    known = CHECKS["label_contrast"]
    assert known.takes_limits
    assert known.takes_only_a_min


def test_b60_known_values_for_colours_that_are_not_grey() -> None:
    assert contrast_ratio("#0000FF", "#FFFFFF") == pytest.approx(8.59, abs=0.01)
    assert contrast_ratio("#FF0000", "#FFFFFF") == pytest.approx(4.00, abs=0.01)


def test_b60_a_check_without_a_min_finds_nothing() -> None:
    assert label_contrast(look("#FFFFFF", "#FFFFFF"), CheckSettings()) == []
