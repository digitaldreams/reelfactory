"""The six tabs of the detail page, drawn for every state of a reel and read back (B141, B142)."""

from collections.abc import Iterator
from urllib.parse import unquote

import pytest
from detail_states import BANGLA, REELS, detail_of
from page_reader import ReadPage, Tag, read_page
from pydantic import BaseModel

from reelfactory.adapters.jinja import JinjaReelPageDrawer, page_drawer
from reelfactory.domain.reel_detail import ReelDetail
from reelfactory.domain.reel_detail_tabs import (
    CardPicture,
    CardVoice,
    ChangeView,
    EmptyNote,
    FileRef,
    FixView,
    LookAtItem,
    LookAtKind,
    PictureState,
    SceneField,
    ScriptLine,
    VoiceSource,
    WarningView,
)

PANELS = ["overview", "storyboard", "script", "video", "review", "post"]


def page_of(detail: ReelDetail) -> ReadPage:
    return read_page(JinjaReelPageDrawer().draw(detail))


def panel(page: ReadPage, name: str) -> Tag:
    return next(tag for tag in page.all("section") if tag.attrs["id"] == f"tab-{name}")


def parts_of(value: object) -> Iterator[object]:
    """Every part of a value, however deep, so a test can ask for all its files and notes."""
    yield value
    if isinstance(value, BaseModel):
        for name in type(value).model_fields:
            yield from parts_of(getattr(value, name))
    elif isinstance(value, tuple):
        for item in value:
            yield from parts_of(item)


def files_of(detail: ReelDetail) -> list[FileRef]:
    return [part for part in parts_of(detail) if isinstance(part, FileRef)]


def notes_of(detail: ReelDetail) -> list[EmptyNote]:
    return [part for part in parts_of(detail) if isinstance(part, EmptyNote)]


def squeezed(tag: Tag) -> str:
    return " ".join(tag.text.split())


@pytest.fixture(params=list(REELS))
def any_state(request: pytest.FixtureRequest) -> ReelDetail:
    return detail_of(request.param)


# --- every state: whole panels, gone files in words, nothing from the internet ---


def test_b141_every_state_has_the_six_panels_each_with_its_heading(any_state: ReelDetail) -> None:
    page = page_of(any_state)

    assert [tag.attrs["id"] for tag in page.all("section")] == [f"tab-{n}" for n in PANELS]
    headings = [tag.text for tag in page.all("h2")]
    assert headings == [name.capitalize() for name in PANELS]


def test_b141_every_empty_sentence_and_its_command_is_on_the_page(any_state: ReelDetail) -> None:
    page = page_of(any_state)
    commands = [tag.text for tag in page.all("code")]

    for note in notes_of(any_state):
        assert note.sentence in page.text
        assert note.command is None or note.command in commands


def test_b141_every_problem_of_a_file_that_cannot_be_read_is_on_the_page(
    any_state: ReelDetail,
) -> None:
    page = page_of(any_state)

    for problem in (
        *any_state.script_problems,
        *any_state.profile_problems,
        *any_state.post_problems,
    ):
        assert problem in page.text


def test_b142_a_file_that_is_there_is_loaded_and_one_that_is_gone_is_told(
    any_state: ReelDetail,
) -> None:
    page = page_of(any_state)
    loaded = [unquote(tag.attrs["src"]) for tag in page.tags if "src" in tag.attrs]
    linked = [unquote(tag.attrs["href"]) for tag in page.all("a") if "href" in tag.attrs]
    there = {ref.address for ref in files_of(any_state) if ref.is_there}
    gone = {ref.address for ref in files_of(any_state) if not ref.is_there}

    assert set(loaded) <= there
    assert not gone & set(loaded)
    assert not gone & set(linked)
    for address in gone:
        assert f": {address}" in page.text


def test_b142_only_the_links_of_sent_videos_start_with_http(any_state: ReelDetail) -> None:
    page = page_of(any_state)
    links = {send.link for send in any_state.post.sends}

    web = [
        (tag, key, value) for tag, key, value in page.attribute_values() if "http" in value.lower()
    ]

    assert all(tag.name == "a" and key == "href" and value in links for tag, key, value in web)
    assert [value for _, _, value in page.attribute_values() if value.startswith("//")] == []
    assert page.all("link") == []
    for forbidden in ("http", "url(", "@import"):
        assert forbidden not in page.code.lower()


def test_b142_every_address_is_relative_and_media_waits_until_played(
    any_state: ReelDetail,
) -> None:
    page = page_of(any_state)

    for tag in page.all("audio") + page.all("video"):
        assert tag.attrs["preload"] in ("metadata", "none")
        assert not tag.attrs["src"].startswith(("/", "http"))
    for tag in page.all("img"):
        assert tag.attrs["loading"] == "lazy"
        assert not tag.attrs["src"].startswith(("/", "http"))


def test_b142_the_reels_own_text_is_never_taken_for_a_tag(any_state: ReelDetail) -> None:
    page = page_of(any_state)

    assert page.all("b") == []
    assert len(page.all("script")) == 1


def test_b142_bangla_in_the_brief_is_on_the_page_as_it_was_written() -> None:
    page = page_of(detail_of("supplied pictures"))

    assert BANGLA in panel(page, "script").text


# --- the Script tab ---


def test_b141_the_script_tab_shows_the_brief_as_written() -> None:
    detail = detail_of("supplied pictures")

    page = page_of(detail)
    script = panel(page, "script")

    assert "Title T" in squeezed(script)
    assert "Page sample" in squeezed(script)
    assert "Style -" in squeezed(script)
    assert BANGLA in script.text
    assert len(page.all("ol", "lines")[0].text.split(BANGLA)) == 3
    assert [tag.text for tag in page.all("th")][:3] == ["Claim", "Source", "Sure?"]
    assert "Coffee grows in hills." in page.all("table", "facts")[0].text


def test_b141_the_script_tab_says_when_the_build_used_an_older_copy() -> None:
    detail = detail_of("out of date")

    page = page_of(detail)

    assert detail.script.note is not None
    assert detail.script.note in panel(page, "script").text
    assert page.all("p", "note")


def test_b141_the_script_tab_lists_the_warnings() -> None:
    detail = detail_of("never built")
    warnings = (WarningView(scene_number=2, message="too long"), WarningView(message="no facts"))
    script = detail.script.model_copy(update={"warnings": warnings})

    page = page_of(detail.model_copy(update={"script": script}))

    items = [squeezed(tag) for tag in page.all("li") if "!" in tag.text and "Scene 2" in tag.text]
    assert items == ["! Scene 2: too long"]
    assert "! Whole video: no facts" in " ".join(panel(page, "script").text.split())


def test_b141_the_script_tab_tells_a_brief_that_cannot_be_read() -> None:
    detail = detail_of("unreadable brief")

    page = page_of(detail)

    assert detail.script_problems
    assert detail.script_problems[0] in panel(page, "script").text


def test_b141_the_reels_own_text_in_every_tab_carries_the_pages_language() -> None:
    detail = detail_of("sent to one place")

    page = page_of(detail)

    spans = [tag for tag in page.all("span") if tag.attrs.get("dir") == "auto"]
    assert len(spans) > 10
    assert all(tag.attrs["lang"] == "en" for tag in spans)


def test_b141_no_language_is_claimed_when_the_profile_cannot_be_read() -> None:
    page = page_of(detail_of("unreadable profile"))

    spans = [tag for tag in page.all("span") if tag.attrs.get("dir") == "auto"]
    assert spans
    assert all("lang" not in tag.attrs for tag in spans)


# --- the Storyboard tab: one card for each scene ---


def cards_of(page: ReadPage) -> list[Tag]:
    return page.all("li", "card")


def card_of(page: ReadPage, number: int) -> Tag:
    return next(tag for tag in cards_of(page) if tag.attrs["id"] == f"card-{number}")


def with_card(detail: ReelDetail, number: int = 1, **changes: object) -> ReelDetail:
    """The detail with one card changed, to draw a kind of card the made-up reels do not give."""
    cards = tuple(
        card.model_copy(update=changes) if card.number == number else card
        for card in detail.storyboard.cards
    )
    board = detail.storyboard.model_copy(update={"cards": cards})
    return detail.model_copy(update={"storyboard": board})


def with_picture(detail: ReelDetail, picture: CardPicture, number: int = 1) -> ReelDetail:
    return with_card(detail, number, picture=picture)


def jumping(detail: ReelDetail) -> ReelDetail:
    """The detail with a start for every card and the jump allowed, as a finished reel has."""
    cards = tuple(
        card.model_copy(update={"start": 1.5 * index, "seconds": 1.5})
        for index, card in enumerate(detail.storyboard.cards)
    )
    board = detail.storyboard.model_copy(update={"cards": cards, "can_jump": True})
    return detail.model_copy(update={"storyboard": board})


def there(address: str) -> FileRef:
    return FileRef(address=address, is_there=True)


def test_b141_every_state_has_a_card_for_each_scene_in_order_with_its_line(
    any_state: ReelDetail,
) -> None:
    page = page_of(any_state)

    cards = cards_of(page)
    assert [tag.attrs["id"] for tag in cards] == [
        f"card-{card.number}" for card in any_state.storyboard.cards
    ]
    for card, tag in zip(any_state.storyboard.cards, cards, strict=True):
        assert f"Scene {card.number}" in tag.text
        lines = [part for part in page.all("p", "line") if part.text == card.line]
        assert lines
        assert squeezed(tag).count(card.line) >= 1


def test_b141_the_parts_of_a_card_come_in_the_order_picture_line_voice_flags_folded_part() -> None:
    detail = detail_of("a changing scene")
    voice = CardVoice(file=there("voice/1.wav"), source=VoiceSource.TAKE, seconds=2.0)
    fix = FixView(where="0:02", scene_number=1, problem="flat", fix="add depth")
    html = JinjaReelPageDrawer().draw(with_card(detail, voice=voice, fixes=(fix,)))

    card = html[html.index('id="card-1"') : html.index('id="card-2"')]
    marks = ["<img", 'class="line"', "<audio", 'class="flag"', 'class="fix"', "<details"]
    positions = [card.index(mark) for mark in marks]
    assert positions == sorted(positions)


def test_b141_a_made_picture_is_an_image_and_its_prompt_is_folded_away() -> None:
    page = page_of(detail_of("a changing scene"))
    card = card_of(page, 1)

    image = next(tag for tag in page.all("img") if tag.attrs["alt"] == "Picture of scene 1")
    assert image.attrs["src"] == "pictures/scene-1-1.png"
    folded = page.all("details")[0]
    assert "Prompt: A ship" in folded.text
    assert "A ship" not in card.text.replace(folded.text, "")
    assert "not painted yet" not in card.text


def test_b141_a_picture_not_painted_shows_its_prompt_and_backup_in_plain_sight() -> None:
    picture = CardPicture(
        state=PictureState.NOT_PAINTED, file=None, prompt="A ship at dawn", backup="A boat"
    )
    page = page_of(with_picture(detail_of("never built"), picture))
    card = card_of(page, 1)

    assert "The picture is not painted yet." in card.text
    assert next(tag.text for tag in page.all("p", "prompt")) == "Prompt: A ship at dawn"
    assert page.all("p", "backup")[0].text == "Backup: A boat"
    assert page.all("details") == []
    assert page.all("img") == []


def test_b141_a_supplied_picture_is_an_image_and_a_missing_one_names_its_file() -> None:
    supplied = page_of(detail_of("supplied pictures"))
    missing = CardPicture(
        state=PictureState.SUPPLIED_MISSING, file=FileRef(address="ship #1.png", is_there=False)
    )
    page = page_of(with_picture(detail_of("supplied pictures"), missing))

    assert [tag.attrs["src"] for tag in supplied.all("img")] == ["ship%20%231.png"]
    assert page.all("img") == []
    sentence = "The supplied picture is missing, this file is expected: ship #1.png"
    assert sentence in card_of(page, 1).text
    assert "ship%20" not in page.text


def test_b141_a_picture_made_and_gone_says_so_and_shows_the_prompt() -> None:
    detail = detail_of("stopped after the voice")
    page = page_of(detail)
    card = card_of(page, 1)
    picture = detail.storyboard.cards[0].picture

    assert picture.state is PictureState.MADE_GONE
    assert picture.file is not None
    assert f"The picture was made and is gone: {picture.file.address}" in card.text
    assert picture.prompt is not None
    assert f"Prompt: {picture.prompt}" in card.text
    assert page.all("img") == []


def test_b141_a_scene_that_changes_shows_its_pictures_in_order_and_the_unpainted_changes() -> None:
    detail = detail_of("a changing scene")
    changes = (
        ChangeView(number=1, description="The lamp is lit", picture=there("pictures/c1.png")),
        ChangeView(number=2, description="The lamp <is> out", picture=None),
    )
    picture = detail.storyboard.cards[0].picture.model_copy(update={"changes": changes})
    page = page_of(with_picture(detail, picture))
    changed = page.all("ol", "changes")[0]

    assert [tag.attrs["alt"] for tag in page.all("img") if "Changed" in tag.attrs["alt"]] == [
        "Changed picture 1 of scene 1"
    ]
    assert "Change 2 is not painted yet: The lamp <is> out" in squeezed(changed)
    assert "The lamp is lit" not in changed.text
    assert [tag.text for tag in page.all("p", "change-label")] == ["Change 1"]
    css = (page_drawer.TEMPLATES / "page.css").read_text(encoding="utf-8")
    assert ".card .changes li { flex: 0 0 calc((100% - 0.8rem) / 3)" in css


def test_b141_the_line_is_large_and_the_spoken_text_shows_only_when_it_differs() -> None:
    detail = detail_of("a real take")
    plain = page_of(detail)
    spoken = page_of(with_card(detail, spoken_text="Spoken words here"))

    assert plain.all("p", "spoken") == []
    assert spoken.all("p", "spoken")[0].text == "Spoken: Spoken words here"
    assert card_of(spoken, 2).text.count("Spoken:") == 0


def test_b141_the_scenes_other_fields_are_small_under_the_line() -> None:
    fields = (SceneField(name="Label", text="Ship"), SceneField(name="Sound", text="waves"))
    page = page_of(with_card(detail_of("a real take"), fields=fields))
    card = card_of(page, 1)

    names = [tag.text for tag in page.all("dt") if tag.text in ("Label", "Sound")]
    assert names == ["Label", "Sound"]
    assert "Ship" in card.text
    assert page.all("dl", "fields")


def test_b141_a_voice_is_a_player_with_its_length_and_its_source_word() -> None:
    detail = detail_of("a real take")
    voice = CardVoice(file=there("voice/1.wav"), source=VoiceSource.DRAFT, seconds=2.25)
    page = page_of(with_card(detail, voice=voice))

    card = card_of(page, 1)
    assert "voice/1.wav" in [tag.attrs["src"] for tag in page.all("audio")]
    assert "Voice: draft, 2.2 s" in squeezed(card)


def test_b141_a_voice_on_a_page_without_a_take_has_no_source_word() -> None:
    voice = CardVoice(file=there("voice/1.wav"), source=None, seconds=3.0)
    page = page_of(with_card(detail_of("a real take"), voice=voice))

    assert "Voice: 3.0 s" in squeezed(card_of(page, 1))


def test_b141_each_card_says_draft_or_take() -> None:
    draft = detail_of("flags and a draft voice")
    real = detail_of("a real take")

    assert [card.voice for card in draft.storyboard.cards if card.voice is None] == []
    draft_words = [tag.text for tag in page_of(draft).all("p", "voice-kind")]
    real_words = [tag.text for tag in page_of(real).all("p", "voice-kind")]
    assert all(text.startswith("Voice: draft") for text in draft_words)
    assert all(text.startswith("Voice: real take") for text in real_words)


def test_b141_a_card_without_a_voice_has_one_quiet_line_and_no_player() -> None:
    page = page_of(detail_of("never built"))

    assert page.all("audio") == []
    assert [tag.text for tag in page.all("p", "quiet")] == [
        "There is no voice for this scene yet."
    ] * 2


def test_b141_a_voice_file_that_is_gone_is_told_in_words_not_a_player() -> None:
    detail = detail_of("a real take")
    gone = CardVoice(
        file=FileRef(address="voice/2.wav", is_there=False), source=VoiceSource.TAKE, seconds=1.0
    )
    page = page_of(with_card(detail, 2, voice=gone))

    assert "The sound file is gone: voice/2.wav" in card_of(page, 2).text
    assert all(tag.attrs["src"] != "voice/2.wav" for tag in page.all("audio"))


def test_b141_the_take_file_is_a_player_when_there_and_words_when_not() -> None:
    detail = detail_of("a real take")
    take = detail.storyboard.take
    assert take is not None

    def drawn(is_there: bool) -> ReadPage:
        board = detail.storyboard.model_copy(
            update={"take": take.model_copy(update={"is_there": is_there})}
        )
        return page_of(detail.model_copy(update={"storyboard": board}))

    assert "input/voice.mp3" in [tag.attrs["src"] for tag in drawn(True).all("audio")]
    gone = panel(drawn(False), "storyboard")
    assert "There is no voice take file yet: input/voice.mp3" in gone.text


def test_b141_a_page_without_a_voice_take_has_no_take_file_heading() -> None:
    page = page_of(detail_of("no voice take or export"))

    assert "Voice take file" not in panel(page, "storyboard").text


def test_b141_the_top_of_the_tab_says_once_why_and_which_command() -> None:
    detail = detail_of("never built")
    page = page_of(detail)
    board = panel(page, "storyboard")
    note = detail.storyboard.pictures_note
    assert note is not None
    assert note.command is not None

    assert board.text.count(note.sentence) == 1
    assert note.command in [tag.text for tag in page.all("code")]
    assert page.all("img") == []


def test_b141_flags_and_fixes_sit_on_their_card_and_mark_it() -> None:
    fix = FixView(where="0:02", scene_number=2, problem="flat.", fix="add <depth>")
    page = page_of(with_card(detail_of("a changing scene"), 2, fixes=(fix,)))

    assert "Flag (changes): same picture" in squeezed(card_of(page, 1))
    card = squeezed(card_of(page, 2))
    assert "Problem (0:02): flat. Fix: add <depth>" in card
    assert ".." not in card
    assert "flagged" in card_of(page, 1).classes
    assert "flagged" in card_of(page, 2).classes
    plain = page_of(detail_of("a real take"))
    assert all("flagged" not in tag.classes for tag in cards_of(plain))


def test_b141_the_folded_part_holds_the_prompt_the_options_and_the_answers() -> None:
    page = page_of(detail_of("a changing scene"))
    card = card_of(page, 1)
    folded = squeezed(page.all("details")[0])

    assert len(page.all("details")) == 1
    assert "Prompt: A ship" in folded
    assert "Description: main, chosen; painted; \u2713 passed" in folded
    assert "Description: backup; skipped; \u25cb did not pass" in folded
    assert "Is it a ship? (check): good" in folded
    assert "Is there text? (check): not good" in folded
    assert "Is it old? (fact): no answer" in folded
    assert "Option of scene 1" in [tag.attrs["alt"] for tag in page.all("img")]
    assert "Flag (changes): same picture" in card.text


def test_b142_a_skipped_option_is_never_called_gone() -> None:
    page = page_of(detail_of("a changing scene"))
    folded = squeezed(page.all("details")[0])

    assert "Not painted: pictures/scene-1-2.png" in folded
    assert "gone" not in folded


def test_b141_a_card_with_nothing_to_fold_has_no_details() -> None:
    page = page_of(detail_of("never built"))

    assert page.all("details") == []


def test_b141_the_cards_show_in_a_grid_of_columns_at_least_300_px_wide() -> None:
    css = (page_drawer.TEMPLATES / "page.css").read_text(encoding="utf-8")

    assert "repeat(auto-fill, minmax(300px, 1fr))" in css
    assert "object-fit: contain" in css
    assert ".card img { display: block; width: 100%; height: auto;" in css


# --- Play from here ---


def test_b141_play_from_here_is_a_link_to_overview_with_the_start_of_its_scene() -> None:
    page = page_of(jumping(detail_of("a real take")))

    jumps = page.all("a", "jump")
    assert [tag.attrs["href"] for tag in jumps] == ["#tab-overview&t=0.0", "#tab-overview&t=1.5"]
    assert all(tag.text == "Play from here" for tag in jumps)


def test_b141_no_play_link_without_times_and_none_outside_the_cards() -> None:
    every = [page_of(detail_of(name)) for name in REELS]
    jumping_page = page_of(jumping(detail_of("a real take")))

    assert all(page.all("a", "jump") == [] for page in every)
    assert len(jumping_page.all("a", "jump")) == len(cards_of(jumping_page))


def test_b141_the_script_follows_the_jump_address_and_keeps_the_history_step() -> None:
    script = (page_drawer.TEMPLATES / "page.js").read_text(encoding="utf-8")

    assert "#tab-overview&t=<seconds>" in script
    assert 'get("t")' in script
    assert 'given.trim() === ""' in script
    assert 'place.name === "#tab-overview"' in script
    assert "player.pause()" in script
    assert "currentTime" in script
    assert 'history.replaceState(null, "", "#" + link.closest(".card").id)' in script
    assert '"hashchange"' in script


# --- Overview: the player and the list ---


def test_b141_overview_has_the_player_when_the_video_is_there_and_words_when_not() -> None:
    detail = detail_of("a real take")
    video = FileRef(address="output/demo-1.mp4", is_there=True)
    board = detail.storyboard.model_copy(update={"video": video})
    drawn = page_of(detail.model_copy(update={"storyboard": board}))
    never = page_of(detail_of("never built"))

    first_player = drawn.tags.index(drawn.all("video")[0])
    storyboard = drawn.tags.index(panel(drawn, "storyboard"))
    assert drawn.all("video")[0].attrs["src"] == "output/demo-1.mp4"
    assert first_player < storyboard
    assert never.all("video") == []
    assert "There is no video yet." in panel(never, "overview").text


def link_of(item: LookAtItem) -> str:
    if item.scene_number is not None:
        return f"#card-{item.scene_number}"
    assert item.tab is not None
    return f"#tab-{item.tab.value}"


def test_b141_overviews_list_links_each_item_to_its_card_or_its_tab() -> None:
    for state in ("flags and a draft voice", "a changing scene", "review not ready"):
        detail = detail_of(state)
        page = page_of(detail)

        kinds = ("Warning", "Flag", "Fix")
        links = [tag for tag in page.all("a") if squeezed(tag).split(" ")[0] in kinds]
        assert [tag.attrs["href"] for tag in links] == [
            link_of(item) for item in detail.overview.items
        ]
        for tag, item in zip(links, detail.overview.items, strict=True):
            assert item.message in tag.text
            assert item.source in tag.text


def test_b141_overview_says_so_when_there_is_nothing_to_look_at() -> None:
    detail = detail_of("a real take")
    page = page_of(detail)

    assert detail.overview.items == ()
    assert detail.overview.empty is not None
    assert detail.overview.empty.sentence in panel(page, "overview").text
    assert page.all("ul", "look-at")[0].text.strip() == ""


def test_b141_a_fix_names_its_scene_and_the_link_goes_to_its_card() -> None:
    detail = detail_of("a real take")
    item = LookAtItem(kind=LookAtKind.FIX, source="0:02", message="flat. add depth", scene_number=2)
    overview = detail.overview.model_copy(update={"items": (item,), "empty": None})
    page = page_of(detail.model_copy(update={"overview": overview}))

    link = next(tag for tag in page.all("a") if tag.attrs.get("href") == "#card-2")
    assert squeezed(link) == "Fix (0:02): flat. add depth"


# --- the Script tab's lines ---


def test_b141_the_script_lines_follow_each_other_in_scene_order() -> None:
    detail = detail_of("a real take")
    lines = tuple(ScriptLine(number=n, text=f"Line <{n}>") for n in (1, 2, 3))
    script = detail.script.model_copy(update={"lines": lines})

    page = page_of(detail.model_copy(update={"script": script}))

    items = page.all("ol", "lines")[0]
    assert [tag.attrs["value"] for tag in page.all("li") if "value" in tag.attrs] == ["1", "2", "3"]
    assert (
        items.text.index("Line <1>") < items.text.index("Line <2>") < items.text.index("Line <3>")
    )


# --- escaping, Bangla, addresses ---


def test_b142_a_script_tag_in_a_line_or_a_prompt_is_only_text() -> None:
    evil = "<script>alert('x')</script>"
    picture = CardPicture(state=PictureState.NOT_PAINTED, file=None, prompt=evil, backup=evil)
    detail = with_card(detail_of("never built"), picture=picture, line=evil, spoken_text=evil)
    html = JinjaReelPageDrawer().draw(detail)
    page = read_page(html)

    assert "<script>alert" not in html
    assert len(page.all("script")) == 1
    assert page.all("p", "line")[0].text == evil
    assert page.all("p", "prompt")[0].text == f"Prompt: {evil}"
    assert page.all("p", "backup")[0].text == f"Backup: {evil}"


def test_b142_bangla_on_a_card_carries_the_pages_language() -> None:
    page = page_of(detail_of("supplied pictures"))
    card = card_of(page, 1)

    assert BANGLA in page.all("p", "line")[0].text
    line = page.all("p", "line")[0]
    assert line.attrs["lang"] == "en"
    assert line.attrs["dir"] == "auto"
    spans = [tag for tag in page.all("span") if tag.attrs.get("dir") == "auto"]
    assert all("lang" in tag.attrs for tag in spans)
    assert BANGLA in card.text


def test_b142_a_picture_address_with_a_space_and_a_hash_is_made_safe_on_a_card() -> None:
    detail = detail_of("supplied pictures")
    awkward = CardPicture(state=PictureState.SUPPLIED, file=there("a scene #1.png"))
    page = page_of(with_picture(detail, awkward))

    assert page.all("img")[0].attrs["src"] == "a%20scene%20%231.png"
    assert unquote(page.all("img")[0].attrs["src"]) == "a scene #1.png"


def test_b142_a_link_to_a_scene_from_a_jump_has_no_space_or_address_outside_the_page() -> None:
    page = page_of(jumping(detail_of("a real take")))

    hrefs = [tag.attrs["href"] for tag in page.all("a", "jump")]
    assert all(href.startswith("#tab-overview&t=") and " " not in href for href in hrefs)


def test_b142_no_attribute_value_starts_with_a_protocol_relative_address(
    any_state: ReelDetail,
) -> None:
    page = page_of(any_state)

    assert [value for _, _, value in page.attribute_values() if value.startswith("//")] == []


# --- the Video tab ---


def test_b141_the_video_tab_has_the_build_and_its_sheets_or_words() -> None:
    detail = detail_of("flags and a draft voice")

    page = page_of(detail)
    video = squeezed(panel(page, "video"))

    assert "Build number: 1" in video
    assert "The video file is gone: output/demo-1.mp4" in video
    assert "The picture is gone: output/demo-1-look.png" in video
    assert "The picture is gone: output/demo-1-check.png" in video
    assert "Flag (check): weak" in video
    assert "Flag (render): weak" in video


def test_b141_a_video_that_is_there_is_a_player_in_its_tab() -> None:
    page = page_of(detail_of("a real take"))

    assert "output/demo-1.mp4" in [tag.attrs["src"] for tag in page.all("video")]


def test_b141_a_reel_never_built_has_a_dash_for_its_build_number() -> None:
    page = page_of(detail_of("never built"))

    assert "Build number: -" in squeezed(panel(page, "video"))


# --- the Review tab ---


def test_b141_a_review_under_the_bar_is_told_calmly_with_scores_and_fixes() -> None:
    detail = detail_of("review not ready")

    page = page_of(detail)
    review = squeezed(panel(page, "review"))

    assert detail.review.verdict is not None
    verdict = page.all("p", "verdict")[0]
    assert detail.review.verdict in verdict.text
    assert verdict.text.strip().startswith("\u25cb")
    assert "Overall score: 8.0" in review
    assert "Best: the <light>" in review
    assert "Problem (0:02): flat Fix: add depth" in review
    assert page.all("ul", "problems") == []
    assert "The picture is gone: output/demo-2-review-sheet.png" not in review


def test_b141_a_review_that_is_ready_has_a_check_mark() -> None:
    page = page_of(detail_of("review ready"))

    assert page.all("p", "verdict")[0].text.strip().startswith("\u2713")
    sheet_sources = [tag.attrs["src"] for tag in page.all("img")]
    assert "output/demo-2-review-sheet.png" in sheet_sources
    assert "The review text is gone: output/demo-2-review.txt" in panel(page, "review").text


def test_b141_every_part_score_of_the_review_is_in_a_table() -> None:
    detail = detail_of("review ready")

    page = page_of(detail)

    cells = [tag.text for tag in page.all("td")]
    assert detail.review.parts
    for part in detail.review.parts:
        assert cells.count(part.name) == 1
        assert str(part.score) in cells


# --- the Post tab ---


def test_b141_the_post_tab_shows_the_text_the_reminders_and_the_first_comment() -> None:
    page = page_of(detail_of("sent to one place"))
    post = squeezed(panel(page, "post"))

    for text in ("Text for Facebook.", "A title", "A description", "one, two", "A comment"):
        assert text in post
    assert "Turn on the AI label." in [tag.text for tag in page.all("li")]


def test_b141_the_sends_say_the_build_draft_or_scheduled_and_the_link() -> None:
    page = page_of(detail_of("sent to both with numbers"))
    sends = page.all("table", "sends")[0]

    assert "current build" in sends.text
    place_cells = [tag.text.strip() for tag in page.all("td")]
    assert "YouTube" in place_cells
    assert "Facebook" in place_cells
    assert "draft" in sends.text
    assert "2026-12-30" in sends.text
    links = [tag for tag in page.all("a") if tag.attrs.get("href", "").startswith("http")]
    assert [tag.attrs["href"] for tag in links] == ["https://example.com/x"]
    assert links[0].attrs["rel"] == "noopener noreferrer"


def test_b142_a_link_of_another_kind_is_text_never_a_link() -> None:
    page = page_of(detail_of("sent to both with numbers"))

    assert "javascript:alert(1)" in page.all("table", "sends")[0].text
    assert all("javascript" not in address for address in page.addresses())


def test_b141_the_numbers_show_a_dash_for_what_a_place_did_not_give() -> None:
    page = page_of(detail_of("sent to both with numbers"))
    table = page.all("table", "insights")[0]
    cells = [tag.text.strip() for tag in page.all("td") if tag.text.strip()]

    assert "public" in table.text
    assert "5" in cells
    assert "0" in cells
    assert cells.count("-") == 4


def test_b141_an_older_build_is_told_in_words() -> None:
    detail = detail_of("sent to one place")
    send = detail.post.sends[0].model_copy(update={"is_current_build": False})
    post = detail.post.model_copy(update={"sends": (send,)})

    page = page_of(detail.model_copy(update={"post": post}))

    assert "older build" in page.all("table", "sends")[0].text


def test_b141_a_reel_not_sent_has_no_tables() -> None:
    detail = detail_of("never built")

    page = page_of(detail)

    assert detail.post.empty is not None or detail.post.sends_note is not None
    assert page.all("table", "sends") == []
    assert page.all("table", "insights") == []


@pytest.mark.parametrize(
    "state", ["broken post.toml", "broken exports.json", "broken insights.json"]
)
def test_b141_a_broken_post_file_is_told_and_the_other_parts_still_show(state: str) -> None:
    detail = detail_of(state)

    page = page_of(detail)
    post = panel(page, "post")

    assert detail.post_problems[0] in post.text
    assert page.all("ul", "problems")
    assert "Sent" in post.text
    assert "Numbers" in post.text


def test_b141_a_page_that_does_not_export_has_only_its_sentence() -> None:
    detail = detail_of("no voice take or export")

    page = page_of(detail)

    assert detail.post.empty is not None
    assert detail.post.empty.sentence in panel(page, "post").text
    assert page.all("table", "sends") == []
    assert "Post text" not in panel(page, "post").text


def test_b145_a_found_video_says_it_was_found_and_has_no_build_or_draft() -> None:
    detail = detail_of("sent to one place")
    found = detail.post.sends[0].model_copy(
        update={
            "build": None,
            "is_current_build": False,
            "sent_at": None,
            "found_at": "2027-01-02 10:00",
        }
    )
    post = detail.post.model_copy(update={"sends": (found,)})

    page = page_of(detail.model_copy(update={"post": post}))

    text = page.all("table", "sends")[0].text
    assert "found on the channel" in text
    assert "found 2027-01-02 10:00" in text
    assert "draft" not in text
    assert "older build" not in text
