"""The detail page as drawn by Jinja2, read back with Python's HTML reader (B141, B142)."""

import subprocess
import zipfile
from pathlib import Path

import pytest
from detail_parts import BUILD, ROOT, Reel, finished_reel, flagged
from jinja2 import UndefinedError
from page_reader import ReadPage, read_page

from reelfactory.adapters.jinja import JinjaReelPageDrawer, page_drawer
from reelfactory.adapters.jinja.page_drawer import MARKS, make_environment, words_of
from reelfactory.domain.errors import UnknownError
from reelfactory.domain.job import Station
from reelfactory.domain.reel_detail import NextStep, ReelDetail, StepKind, StepName, StepState
from reelfactory.domain.reel_detail_tabs import CardPicture, FileRef, FlagView, PictureState

TEMPLATE_FILES = [
    "page.html",
    "page.css",
    "page.js",
    "macros.html",
    *(f"tab_{name}.html" for name in ("storyboard", "script", "video", "review", "post")),
]
TAB_NAMES = ["overview", "storyboard", "script", "video", "review", "post"]


def page_of(detail: ReelDetail) -> tuple[str, ReadPage]:
    html = JinjaReelPageDrawer().draw(detail)
    return html, read_page(html)


def stopped_reel() -> Reel:
    reel = Reel()
    reel.make_until("voice")
    return reel


def with_card(detail: ReelDetail, **changes: object) -> ReelDetail:
    card = detail.storyboard.cards[0].model_copy(update=changes)
    board = detail.storyboard.model_copy(update={"cards": (card, *detail.storyboard.cards[1:])})
    return detail.model_copy(update={"storyboard": board})


def made(file: FileRef) -> CardPicture:
    """A card's picture part for a file, as the value would say it."""
    state = PictureState.MADE if file.is_there else PictureState.MADE_GONE
    return CardPicture(state=state, file=file)


def with_video(detail: ReelDetail, video: FileRef) -> ReelDetail:
    """The build's video in the storyboard and in the Video tab, which show the same file."""
    board = detail.storyboard.model_copy(update={"video": video})
    tab = detail.video_tab.model_copy(update={"video": video})
    return detail.model_copy(update={"storyboard": board, "video_tab": tab})


@pytest.fixture(params=["never built", "stopped", "finished"])
def any_detail(request: pytest.FixtureRequest) -> ReelDetail:
    if request.param == "never built":
        return Reel().detail()
    if request.param == "stopped":
        return stopped_reel().detail()
    return finished_reel().detail()


def test_b141_the_page_has_the_top_area_six_tabs_and_their_panels(any_detail: ReelDetail) -> None:
    _, page = page_of(any_detail)

    nav = page.all("nav", "tabs")[0]
    assert nav.attrs["aria-label"]
    tab_links = [tag for tag in page.all("a") if tag.attrs.get("href", "").startswith("#tab-")]
    assert [tag.attrs["href"] for tag in tab_links] == [f"#tab-{name}" for name in TAB_NAMES]
    panels = page.all("section")
    assert [tag.attrs["id"] for tag in panels] == [f"tab-{name}" for name in TAB_NAMES]
    assert len(page.all("header", "top")) == 1
    assert any_detail.where in page.text
    assert any_detail.written_at in page.text
    assert any_detail.video_id in page.all("h1")[0].text


@pytest.mark.parametrize("kind", list(StepKind))
def test_b141_each_state_is_a_mark_and_a_word(kind: StepKind) -> None:
    detail = Reel().detail()
    count = 2 if kind is StepKind.DONE_WITH_FLAGS else 0
    state = StepState(step=StepName.PICTURES, kind=kind, count=count)
    steps = tuple(state if one.step is StepName.PICTURES else one for one in detail.steps)

    _, page = page_of(detail.model_copy(update={"steps": steps}))

    items = [
        tag for tag in page.all("li") if tag.text.strip().startswith(f"{MARKS[kind]} Pictures")
    ]
    assert len(items) == 1
    assert MARKS[kind] in [tag.text for tag in page.all("span", "mark")]
    assert words_of(state) in items[0].text
    assert kind.value in items[0].text or kind is StepKind.DONE_WITH_FLAGS
    assert ("done, 2 flags" in items[0].text) is (kind is StepKind.DONE_WITH_FLAGS)


def test_b141_every_step_of_any_reel_has_its_mark_and_its_word(any_detail: ReelDetail) -> None:
    _, page = page_of(any_detail)

    steps = page.all("ol", "steps")[0]
    assert steps.text.count("Script:") == 1
    for state in any_detail.steps:
        assert (
            f"{MARKS[state.kind]} {state.step.value.capitalize()}: {words_of(state)}"
            in " ".join(steps.text.split())
        )


def test_b141_a_count_of_flags_is_said_in_the_word() -> None:
    reel = finished_reel()
    reel.add(flagged(Station.CHECK))

    _, page = page_of(reel.detail())

    assert "done, 1 flag" in page.text


def test_b141_the_next_command_is_text_with_a_copy_button() -> None:
    detail = Reel().detail()

    _, page = page_of(detail)

    assert detail.next_step.command is not None
    assert detail.next_step.command in [tag.text for tag in page.all("code")]
    buttons = page.all("button", "copy")
    assert buttons[0].attrs["data-command"] == detail.next_step.command


def test_b141_an_empty_tab_keeps_its_place_and_says_why_and_which_command() -> None:
    detail = Reel().detail()

    _, page = page_of(detail)

    note = detail.storyboard.pictures_note
    assert note is not None
    assert note.sentence in page.text
    assert note.command in [tag.text for tag in page.all("code")]


def test_b141_a_draft_voice_is_told_in_the_top_area() -> None:
    reel = finished_reel(take=False)

    _, page = page_of(reel.detail())

    assert "DRAFT VOICE (never post)" in page.all("p", "voice")[0].text
    assert "draft" in page.all("p", "voice")[0].classes


def test_b141_the_storyboard_has_a_card_for_each_scene_and_no_jump_without_times() -> None:
    detail = finished_reel().detail()

    _, page = page_of(detail)

    cards = page.all("li", "card")
    assert len(cards) == len(detail.storyboard.cards)
    assert page.all("a", "jump") == []


def test_b141_a_card_jumps_only_when_the_value_says_so() -> None:
    detail = finished_reel().detail()
    board = detail.storyboard.model_copy(update={"can_jump": True})
    cards = tuple(
        card.model_copy(update={"start": 1.5 * index, "seconds": 1.5})
        for index, card in enumerate(board.cards)
    )
    board = board.model_copy(update={"cards": cards})

    _, page = page_of(detail.model_copy(update={"storyboard": board}))

    jumps = page.all("a", "jump")
    assert [tag.attrs["href"] for tag in jumps] == ["#tab-overview&t=0.0", "#tab-overview&t=1.5"]
    assert "1.5 s" in page.text


def test_b141_a_time_nobody_could_tell_is_a_dash() -> None:
    _, page = page_of(finished_reel().detail())

    assert "-" in page.all("dd")[0].text


def test_b141_a_flag_and_a_fix_show_on_their_card() -> None:
    flag = FlagView(station=Station.PICTURES, what="too dark", reasons=("no lamp",))
    detail = with_card(finished_reel().detail(), flags=(flag,))

    _, page = page_of(detail)

    assert "too dark" in page.all("p", "flag")[0].text
    assert "no lamp" in page.all("p", "flag")[0].text


def test_b142_text_is_escaped() -> None:
    line = "<script>alert('x')</script> & more"
    detail = with_card(finished_reel().detail(), line=line)
    detail = detail.model_copy(update={"title": "<b>Title</b>"})

    html, page = page_of(detail)

    assert "<script>alert" not in html
    assert "&lt;script&gt;alert" in html
    assert line in page.all("p", "line")[0].text
    assert page.all("b") == []
    assert len(page.all("script")) == 1


def test_b142_a_quote_in_a_command_stays_inside_its_attribute() -> None:
    command = 'uv run reel make "videos/a\'b"/brief.md'
    detail = Reel().detail()
    detail = detail.model_copy(update={"next_step": NextStep(sentence="Go.", command=command)})

    html, page = page_of(detail)

    assert page.all("button", "copy")[0].attrs["data-command"] == command
    assert 'data-command="uv run reel make "' not in html


def test_b142_bangla_and_english_live_on_one_page() -> None:
    detail = with_card(finished_reel().detail(), line="কফি coffee ২০২৮")

    html, page = page_of(detail)

    assert "কফি coffee ২০২৮" in page.all("p", "line")[0].text
    assert '<meta charset="utf-8">' in html


def test_b142_an_address_with_a_space_and_a_hash_is_made_safe_and_relative() -> None:
    awkward = FileRef(address="pictures/a scene #1.png", is_there=True)
    detail = with_card(finished_reel().detail(), picture=made(awkward))

    _, page = page_of(detail)

    assert page.all("img")[0].attrs["src"] == "pictures/a%20scene%20%231.png"


def test_b142_a_supplied_picture_from_the_theme_keeps_its_dots() -> None:
    detail = with_card(
        finished_reel().detail(), picture=made(FileRef(address="../../shared/x.png", is_there=True))
    )

    _, page = page_of(detail)

    assert page.all("img")[0].attrs["src"] == "../../shared/x.png"


def test_b142_a_missing_picture_is_said_in_words_never_a_broken_picture() -> None:
    gone = FileRef(address="pictures/scene-1-1.png", is_there=False)
    detail = with_card(finished_reel().detail(), picture=made(gone))

    _, page = page_of(detail)

    assert page.all("img") == []
    assert "The picture was made and is gone: pictures/scene-1-1.png" in page.text


def test_b142_a_scene_without_a_picture_says_it_is_not_made_yet() -> None:
    not_painted = CardPicture(state=PictureState.NOT_PAINTED, file=None, prompt="A ship")
    _, page = page_of(with_card(finished_reel().detail(), picture=not_painted))

    assert page.all("img") == []
    assert "The picture is not painted yet." in page.text


def test_b142_the_video_is_the_player_when_there_and_words_when_gone() -> None:
    reel = finished_reel()
    reel.write(BUILD, "x")
    detail = reel.detail()
    there = FileRef(address=BUILD, is_there=True)
    gone = FileRef(address=BUILD, is_there=False)

    _, with_player = page_of(with_video(detail, there))
    _, without = page_of(with_video(detail, gone))

    assert with_player.all("video")[0].attrs["src"] == "output/demo-1.mp4"
    assert without.all("video") == []
    assert "The video file is gone" in without.text


def test_b142_nothing_is_loaded_from_the_internet(any_detail: ReelDetail) -> None:
    _, page = page_of(any_detail)

    web = [(tag, key) for tag, key, value in page.attribute_values() if "http" in value.lower()]
    assert all(tag.name == "a" and key == "href" for tag, key in web)
    assert [value for _, _, value in page.attribute_values() if value.startswith("//")] == []
    assert page.all("link") == []
    for forbidden in ("http", "url(", "@import"):
        assert forbidden not in page.code.lower()
    assert all("src" not in tag.attrs for tag in page.all("script"))


def test_b142_without_script_no_panel_is_hidden_and_the_script_sits_inside_the_page() -> None:
    html, page = page_of(Reel().detail())

    assert "hidden" not in [key for tag in page.tags for key in tag.attrs]
    assert "page.js" not in html
    assert "classList.add" in html


def test_b141_a_missing_name_in_the_template_is_an_error() -> None:
    with pytest.raises(UndefinedError, match="nope"):
        make_environment().from_string("{{ nope }}").render()


def test_b141_the_built_package_holds_the_template(tmp_path: Path) -> None:
    root = Path(__file__).parents[3]
    subprocess.run(
        ["uv", "build", "--wheel", "--out-dir", str(tmp_path), str(root)],
        check=True,
        capture_output=True,
    )
    wheel = next(tmp_path.glob("*.whl"))
    names = zipfile.ZipFile(wheel).namelist()

    for name in TEMPLATE_FILES:
        assert f"reelfactory/adapters/jinja/templates/{name}" in names


def test_b141_a_template_that_fails_is_an_unknown_error_naming_the_reel(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "page.html").write_text("{{ detail.nope }}", encoding="utf-8")
    monkeypatch.setattr(page_drawer, "TEMPLATES", tmp_path)

    with pytest.raises(UnknownError, match="demo"):
        JinjaReelPageDrawer().draw(Reel().detail())


def test_b141_the_style_and_the_script_hold_no_template_markers() -> None:
    for name in ("page.css", "page.js"):
        text = (page_drawer.TEMPLATES / name).read_text(encoding="utf-8")
        assert not any(marker in text for marker in ("{{", "{%", "{#"))


def test_b141_the_script_adds_the_tab_roles_and_the_page_has_none_without_it() -> None:
    html, page = page_of(Reel().detail())

    assert all("role" not in tag.attrs for tag in page.tags)
    assert 'setAttribute("role", "tabpanel")' in html
    assert "metaKey" in html


def test_b141_the_reels_own_text_is_marked_with_the_pages_language() -> None:
    reel = Reel()
    reel.files.files[ROOT / "profiles" / "sample" / "settings.toml"] = reel.files.files[
        ROOT / "profiles" / "sample" / "settings.toml"
    ].replace(b'language = "en"', b'language = "bn"')

    _, page = page_of(reel.detail())

    assert page.tags[0].attrs["lang"] == "en"
    assert page.all("h1")[0].attrs["lang"] == "bn"
    assert all(tag.attrs["lang"] == "bn" for tag in page.all("p", "line"))


def test_b141_without_a_readable_profile_the_reels_text_has_no_language() -> None:
    reel = Reel()
    reel.files.files[ROOT / "profiles" / "sample" / "settings.toml"] = b"not = [valid"

    _, page = page_of(reel.detail())

    assert "lang" not in page.all("h1")[0].attrs


def test_b142_the_tab_bar_sits_inside_the_fixed_top_block() -> None:
    html, _ = page_of(Reel().detail())
    top_start, top_end = html.index('<header class="top"'), html.index("</header>")

    assert top_start < html.index('<nav class="tabs"') < top_end
    css = (page_drawer.TEMPLATES / "page.css").read_text(encoding="utf-8")
    assert "position: sticky" not in css.split("header.top {")[1].split("}")[0]
    assert "position: sticky" in css.split(".js header.top {")[1].split("}")[0]


def test_b142_choosing_a_tab_scrolls_to_the_top_and_a_card_stops_below_the_block() -> None:
    script = (page_drawer.TEMPLATES / "page.js").read_text(encoding="utf-8")
    css = (page_drawer.TEMPLATES / "page.css").read_text(encoding="utf-8")

    assert "window.scrollTo(0, 0)" in script
    assert "panels[tabIndex].scrollIntoView" not in script
    assert "--top-height" in script
    assert 'addEventListener("load", () => {' in script
    assert "!personActed && window.location.hash === firstHash" in script
    assert "show(firstHash);\n    }\n  }, { once: true });" in script
    assert ".js .card { scroll-margin-top: calc(var(--top-height" in css


def test_b141_cards_keep_their_own_height() -> None:
    css = (page_drawer.TEMPLATES / "page.css").read_text(encoding="utf-8")
    grid = next(line for line in css.splitlines() if line.startswith(".cards {"))

    assert "align-items: start" in grid


def test_b141_an_unpainted_change_takes_the_full_row() -> None:
    css = (page_drawer.TEMPLATES / "page.css").read_text(encoding="utf-8")

    assert ".card .changes li:has(.missing) { flex-basis: 100%; }" in css
