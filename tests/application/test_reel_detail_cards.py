"""The storyboard's cards of a reel's detail page (B138, B139, B140): made-up videos, no tools."""

from pathlib import Path

import pytest
from detail_parts import BUILD, EXPORT_PART, FOLDER, ROOT, Reel, finished_reel, record
from detail_tab_parts import (
    BANGLA,
    PLAIN,
    TAIL,
    add_files,
    brief_of,
    collect,
    picture,
    reel_of,
    timed_voice,
)

from reelfactory.application.profile_loader import load_profile_named_by_brief
from reelfactory.application.timeline import TimelineBuilder
from reelfactory.domain.art_review import ArtReview, ReviewFix
from reelfactory.domain.job import (
    PictureAnswer,
    PictureDescription,
    PictureOption,
    Station,
    StationRecord,
    WeakResultFlag,
)
from reelfactory.domain.picture_questions import QuestionKind
from reelfactory.domain.reel_detail_tabs import AnswerWord, PictureState, StoryCard, VoiceSource
from reelfactory.domain.spoken import SpokenLine, SpokenPiece

# --- the times (B139) ---


def test_b139_the_times_add_up_as_the_video_adds_them() -> None:
    reel = reel_of(*PLAIN)
    reel.add(picture(1), picture(2), timed_voice(1, 1.5), timed_voice(2, 2.25))
    for name in ("pictures/scene-1-1.png", "pictures/scene-2-1.png"):
        add_files(reel, name)
    add_files(reel, "voice/scene-1.wav", "voice/scene-2.wav")
    reel.files.files[ROOT / "shared" / "fonts" / "InterDisplay-Bold.ttf"] = b"x"
    job = reel.job
    profile = load_profile_named_by_brief(job.brief, reel.files)
    assert profile.settings.timing.scene_tail_seconds == TAIL
    expected = TimelineBuilder(profile, FOLDER, reel.files).build(job).entries

    cards = reel.detail().storyboard.cards

    assert [(card.start, card.seconds) for card in cards] == [
        (entry.start, entry.length) for entry in expected
    ]
    assert cards[0].start == 0
    assert cards[1].start == cards[0].seconds


def test_b139_no_times_while_a_scene_has_no_voice() -> None:
    reel = reel_of(*PLAIN)
    reel.add(picture(1), picture(2), timed_voice(1, 1.5))
    add_files(reel, BUILD)

    board = reel.detail().storyboard

    assert [(card.start, card.seconds) for card in board.cards] == [(None, None), (None, None)]
    assert board.can_jump is False


def test_b139_no_times_when_the_profile_cannot_be_read() -> None:
    reel = reel_of(*PLAIN)
    reel.add(picture(1), picture(2), timed_voice(1, 1.5), timed_voice(2, 2.0))
    reel.make_until("video")
    reel.add(picture(1), picture(2), timed_voice(1, 1.5), timed_voice(2, 2.0))
    add_files(reel, BUILD)
    reel.files.files[ROOT / "profiles" / "sample" / "settings.toml"] = b"not = [valid"

    board = reel.detail().storyboard

    assert all(card.seconds is None for card in board.cards)
    assert board.can_jump is False
    assert [card.line for card in board.cards] == [BANGLA, BANGLA]


def test_b139_a_click_jumps_only_when_the_build_file_is_there() -> None:
    reel = reel_of(*PLAIN)
    reel.add(picture(1), picture(2), timed_voice(1, 1.5), timed_voice(2, 2.0))
    reel.add(reel.render(BUILD))

    without_file = reel.detail().storyboard
    add_files(reel, BUILD)
    with_file = reel.detail().storyboard

    assert without_file.cards[0].start == 0
    assert without_file.video is not None
    assert without_file.video.is_there is False
    assert without_file.can_jump is False
    assert with_file.video is not None
    assert with_file.video.address == BUILD
    assert with_file.can_jump is True


def test_b139_a_voice_changed_after_the_render_gives_no_times_and_no_jump() -> None:
    """D16: the records hold the new voice, the video the old one, so the times would not fit."""
    reel = reel_of(*PLAIN)
    reel.add(picture(1), picture(2), timed_voice(1, 1.5), timed_voice(2, 2.0))
    reel.add(reel.render(BUILD))
    add_files(reel, BUILD)
    reel.add(timed_voice(2, 3.0, take=False))

    board = reel.detail().storyboard

    assert [(card.start, card.seconds) for card in board.cards] == [(None, None), (None, None)]
    assert board.video is not None
    assert board.video.is_there is True
    assert board.can_jump is False


def test_b139_a_voice_that_is_still_the_rendered_one_keeps_its_times() -> None:
    reel = reel_of(*PLAIN)
    reel.add(picture(1), picture(2), timed_voice(1, 1.5), timed_voice(2, 2.0))
    reel.add(reel.render(BUILD))
    add_files(reel, BUILD)

    board = reel.detail().storyboard

    assert board.cards[0].seconds is not None
    assert board.can_jump is True


# --- the picture of a card (B138) ---


def option(file: str, description: PictureDescription, *, painted: bool = True) -> PictureOption:
    answers = (PictureAnswer(question="Is it a ship?", kind=QuestionKind.CHECK, answer=True),)
    return PictureOption(
        file=file,
        from_description=description,
        painted=painted,
        passed=painted,
        answers=answers if painted else (),
    )


def first_card(reel: Reel) -> StoryCard:
    return reel.detail().storyboard.cards[0]


def test_b138_a_made_picture_is_shown_and_its_prompt_is_kept_for_the_fold() -> None:
    reel = reel_of("- Picture: A ship\n- Backup: A boat", PLAIN[1])
    chosen = option("pictures/scene-1-1.png", PictureDescription.MAIN)
    other = option("pictures/scene-1-2.png", PictureDescription.BACKUP, painted=False)
    reel.add(picture(1).model_copy(update={"picture_options": (chosen, other)}), picture(2))
    add_files(reel, "pictures/scene-1-1.png")

    shown = first_card(reel).picture

    assert shown.state is PictureState.MADE
    assert shown.file is not None
    assert (shown.file.address, shown.file.is_there) == ("pictures/scene-1-1.png", True)
    assert (shown.prompt, shown.backup) == ("A ship", "A boat")
    first, second = shown.options
    assert (first.chosen, first.passed, first.description) == (True, True, PictureDescription.MAIN)
    assert [(a.question, a.kind, a.answer) for a in first.answers] == [
        ("Is it a ship?", QuestionKind.CHECK, AnswerWord.GOOD)
    ]
    assert (second.chosen, second.painted, second.picture.is_there) == (False, False, False)


def test_b138_the_checks_answers_are_good_not_good_or_no_answer() -> None:
    reel = reel_of(*PLAIN)
    answers = tuple(
        PictureAnswer(question=f"Q{i}", kind=QuestionKind.CHECK, answer=value)
        for i, value in enumerate((True, False, None))
    )
    chosen = option("pictures/scene-1-1.png", PictureDescription.MAIN)
    chosen = chosen.model_copy(update={"answers": answers})
    reel.add(picture(1).model_copy(update={"picture_options": (chosen,)}))

    shown = first_card(reel).picture

    assert [a.answer for a in shown.options[0].answers] == [
        AnswerWord.GOOD,
        AnswerWord.NOT_GOOD,
        AnswerWord.NO_ANSWER,
    ]


def test_b138_a_picture_not_painted_yet_shows_its_prompt_with_the_backup() -> None:
    reel = reel_of("- Picture: A ship\n- Backup: A boat", PLAIN[1])

    first, second = reel.detail().storyboard.cards

    assert first.picture.state is PictureState.NOT_PAINTED
    assert first.picture.state.value == "not painted yet"
    assert first.picture.file is None
    assert (first.picture.prompt, first.picture.backup) == ("A ship", "A boat")
    assert (second.picture.prompt, second.picture.backup) == ("A sea", None)


def test_b138_a_picture_made_and_gone_says_so_and_keeps_the_prompt() -> None:
    reel = reel_of(*PLAIN)
    reel.add(picture(1), picture(2))

    shown = first_card(reel).picture

    assert shown.state is PictureState.MADE_GONE
    assert shown.file is not None
    assert (shown.file.address, shown.file.is_there) == ("pictures/scene-1-1.png", False)
    assert shown.prompt == "A ship"


@pytest.mark.parametrize(
    ("where", "address"),
    [
        (FOLDER / "ship.png", "ship.png"),
        (
            ROOT / "profiles" / "sample" / "theme" / "ship.png",
            "../../profiles/sample/theme/ship.png",
        ),
        (ROOT / "shared" / "ship.png", "../../shared/ship.png"),
    ],
)
def test_b138_a_supplied_picture_is_found_in_the_video_the_theme_or_shared(
    where: Path, address: str
) -> None:
    reel = reel_of("- Image: ship.png", PLAIN[1])
    reel.add(record(1, Station.PICTURES, "ship.png"))
    reel.files.files[where] = b"x"

    shown = first_card(reel).picture

    assert shown.state is PictureState.SUPPLIED
    assert shown.file is not None
    assert (shown.file.address, shown.file.is_there) == (address, True)
    assert shown.prompt is None


def test_b138_a_supplied_picture_that_is_missing_names_the_file_expected() -> None:
    reel = reel_of("- Image: ship.png", PLAIN[1])
    reel.add(record(1, Station.PICTURES, "ship.png"))

    shown = first_card(reel).picture

    assert shown.state is PictureState.SUPPLIED_MISSING
    assert shown.file is not None
    assert (shown.file.address, shown.file.is_there) == ("ship.png", False)


def test_b138_a_supplied_picture_is_found_even_before_the_first_build() -> None:
    reel = reel_of("- Image: ship.png", PLAIN[1])
    add_files(reel, "ship.png")

    shown = collect(reel).storyboard.cards[0].picture

    assert shown.state is PictureState.SUPPLIED


def changing_reel() -> Reel:
    changes = "- Picture: A ship\n- Change: The lamp is lit @ কফি\n- Change: The lamp is out"
    reel = reel_of(changes, PLAIN[1])
    painted = option("pictures/scene-1-1.png", PictureDescription.MAIN)
    for_change = option("pictures/scene-1-c1.png", PictureDescription.CHANGE)
    flag = WeakResultFlag(scene_number=1, station=Station.CHANGES, what="same picture")
    done = StationRecord(
        scene_number=1,
        station=Station.CHANGES,
        result="pictures/scene-1-c1.png",
        changed_pictures=("pictures/scene-1-c1.png",),
        picture_options=(for_change,),
        flags=(flag,),
    )
    reel.add(picture(1).model_copy(update={"picture_options": (painted,)}), done, picture(2))
    add_files(reel, "pictures/scene-1-1.png", "pictures/scene-1-c1.png")
    return reel


def test_b138_a_changing_scene_shows_its_changed_pictures_and_the_change_not_painted_yet() -> None:
    card = first_card(changing_reel())

    first, second = card.picture.changes
    assert first.number == 1
    assert first.description == "The lamp is lit @ কফি"
    assert first.picture is not None
    assert (first.picture.address, first.picture.is_there) == ("pictures/scene-1-c1.png", True)
    assert (second.number, second.description, second.picture) == (2, "The lamp is out", None)
    assert [(o.description, o.chosen) for o in card.picture.options] == [
        (PictureDescription.MAIN, True),
        (PictureDescription.CHANGE, True),
    ]
    assert [f.what for f in card.flags] == ["same picture"]


def test_b138_a_scene_before_its_changes_are_painted_shows_every_change_as_not_painted() -> None:
    reel = reel_of("- Picture: A ship\n- Change: The lamp is lit", PLAIN[1])

    shown = collect(reel).storyboard.cards[0].picture

    assert [(c.description, c.picture) for c in shown.changes] == [("The lamp is lit", None)]


# --- the script, the voice, flags and fixes of a card (B138) ---


def test_b138_a_card_has_the_line_and_the_other_fields_in_the_briefs_own_words() -> None:
    extra = (
        "- Picture: A ship\n- Mood: curious\n- Backup: A boat\n- Must show: Is there a ship?\n"
        "- Camera: slow push in\n- Text: ১৮৮০ @ 0.2s\n- Text: কফি @ কফি\n- Sound: birds\n"
        "- Sound: waves @ 0.5s\n- Transition: dissolve"
    )
    reel = reel_of(extra, PLAIN[1])

    first, second = collect(reel).storyboard.cards

    assert first.line == BANGLA
    assert [(f.name, f.text) for f in first.fields] == [
        ("Mood", "curious"),
        ("Must show", "Is there a ship?"),
        ("Camera", "slow push in"),
        ("Text", "১৮৮০ @ 0.2s"),
        ("Text", "কফি @ কফি"),
        ("Sound", "birds"),
        ("Sound", "waves @ 0.5s"),
        ("Transition", "dissolve"),
    ]
    assert second.fields == ()


def test_b138_the_spoken_text_shows_only_when_it_differs_from_the_line() -> None:
    reel = reel_of(*PLAIN)
    same = timed_voice(2, 1.0).model_copy(
        update={"spoken_line": SpokenLine(pieces=(SpokenPiece(written=BANGLA, spoken=BANGLA),))}
    )
    reel.add(timed_voice(1, 1.5), same)

    first, second = reel.detail().storyboard.cards

    assert first.spoken_text == "একশো চল্লিশ"
    assert second.spoken_text is None


def test_b138_the_spoken_text_is_compared_as_written_with_the_spaces_at_the_ends_left_out() -> None:
    reel = reel_of(*PLAIN)
    line = SpokenLine(pieces=(SpokenPiece(written=BANGLA, spoken=f"  {BANGLA} "),))
    reel.add(timed_voice(1, 1.5).model_copy(update={"spoken_line": line}))

    assert first_card(reel).spoken_text is None


def test_b138_a_card_has_its_voice_with_its_length_and_take_or_draft() -> None:
    reel = reel_of(*PLAIN)
    reel.add(timed_voice(1, 1.5), timed_voice(2, 2.0, take=False))
    add_files(reel, "voice/scene-1.wav")

    first, second = reel.detail().storyboard.cards

    assert first.voice is not None
    assert (first.voice.source, first.voice.seconds) == (VoiceSource.TAKE, 1.5)
    assert (first.voice.file.address, first.voice.file.is_there) == ("voice/scene-1.wav", True)
    assert second.voice is not None
    assert second.voice.source is VoiceSource.DRAFT
    assert second.voice.file.is_there is False


def test_b138_a_page_without_a_voice_take_tells_neither_take_nor_draft_on_a_card() -> None:
    reel = finished_reel(EXPORT_PART, take=False)

    cards = reel.detail().storyboard.cards

    assert cards
    assert all(card.voice is not None and card.voice.source is None for card in cards)


def test_b138_a_card_has_its_motion_traveller_stops_and_effects_with_their_cues() -> None:
    extra = (
        "- Picture: A map\n- Motion: mist drifts\n- Traveller: travellers/cup.png\n"
        "- Stop: Egypt (420, 1000) @ কফি\n- Stop: Rome (100, 200) @ 0.5s\n"
        "- Effect: steam (540, 900, 160) @ 1s\n- Effect: light @ গাছ"
    )

    (card, _) = collect(reel_of(extra, PLAIN[1])).storyboard.cards

    assert [(f.name, f.text) for f in card.fields] == [
        ("Motion", "mist drifts"),
        ("Traveller", "travellers/cup.png"),
        ("Stop", "Egypt (420, 1000) @ কফি"),
        ("Stop", "Rome (100, 200) @ 0.5s"),
        ("Effect", "steam (540, 900, 160) @ 1s"),
        ("Effect", "light @ গাছ"),
    ]


def test_b138_a_reel_of_supplied_pictures_only_has_no_no_pictures_sentence() -> None:
    reel = reel_of("- Image: ship.png", "- Image: sea.png")

    assert collect(reel).storyboard.pictures_note is None


def test_b138_a_scene_without_a_voice_has_no_voice_part() -> None:
    reel = reel_of(*PLAIN)
    reel.add(timed_voice(1, 1.5))

    first, second = reel.detail().storyboard.cards

    assert first.voice is not None
    assert second.voice is None
    assert second.spoken_text is None


def test_b138_a_card_has_its_flags_and_fixes_and_no_other_scenes() -> None:
    reel = reel_of(*PLAIN)
    review = ArtReview(
        scores={"variety": 5.0},
        overall=5.0,
        fixes=(
            ReviewFix(time="0:02", scene=1, problem="flat", fix="add depth"),
            ReviewFix(time="0:09", scene=2, problem="dark", fix="more light"),
            ReviewFix(time="0:10", problem="long", fix="cut"),
        ),
    )
    flag = WeakResultFlag(scene_number=1, station=Station.PICTURES, what="missed", reasons=("a",))
    reel.add(picture(1).model_copy(update={"flags": (flag,)}), picture(2))
    reel.add(StationRecord(station=Station.REVIEW, result="", art_review=review))

    first, second = reel.detail().storyboard.cards

    assert [(f.station, f.what, f.reasons) for f in first.flags] == [
        (Station.PICTURES, "missed", ("a",))
    ]
    assert [(x.where, x.scene_number, x.problem, x.fix) for x in first.fixes] == [
        ("0:02 #1", 1, "flat", "add depth")
    ]
    assert [x.problem for x in second.fixes] == ["dark"]
    assert second.flags == ()


# --- which brief the cards show (S3, D25) ---


def test_b138_a_reel_never_built_has_every_card_with_its_prompt_and_line() -> None:
    board = collect(reel_of(*PLAIN)).storyboard

    assert [card.number for card in board.cards] == [1, 2]
    assert [card.picture.prompt for card in board.cards] == ["A ship", "A sea"]
    assert [card.line for card in board.cards] == [BANGLA, BANGLA]
    assert all(card.picture.state is PictureState.NOT_PAINTED for card in board.cards)
    assert all(card.voice is None for card in board.cards)
    assert board.video is None
    assert board.note is None


def test_b138_an_out_of_date_brief_shows_what_the_last_build_used_and_says_so() -> None:
    reel = reel_of(*PLAIN)
    reel.write("brief.md", brief_of("- Picture: A ship", "- Picture: A sea", "- Picture: A moon"))

    board = reel.detail().storyboard

    assert [card.picture.prompt for card in board.cards] == ["A ship", "A sea"]
    assert board.note is not None
    assert "changed since the last build" in board.note


def test_b138_a_brief_that_cannot_be_read_shows_the_jobs_copy_and_says_so() -> None:
    reel = finished_reel()
    reel.write("brief.md", "not a brief")

    board = reel.detail().storyboard

    assert len(board.cards) == 2
    assert board.note is not None
    assert "cannot be read" in board.note


def test_b140_a_brief_that_cannot_be_read_and_no_job_leaves_no_cards_and_says_why() -> None:
    reel = Reel()
    reel.write("brief.md", "not a brief")

    board = collect(reel).storyboard

    assert board.cards == ()
    assert board.empty is not None
    assert "cannot be read" in board.empty.sentence
    assert board.empty.command == "uv run reel check videos/demo/brief.md"


# --- the top of the tab (S4) ---


def test_b138_the_top_has_the_take_file_and_the_sentences_said_once() -> None:
    board = collect(reel_of(*PLAIN)).storyboard

    assert board.take is not None
    assert (board.take.address, board.take.is_there) == ("input/voice.mp3", False)
    assert board.pictures_note is not None
    assert board.pictures_note.command == "uv run reel make --pictures-only videos/demo/brief.md"
    assert board.voice_note is not None
    assert board.voice_note.command == "uv run reel make videos/demo/brief.md"


def test_b138_the_sentences_go_when_a_picture_and_a_voice_are_made() -> None:
    reel = reel_of(*PLAIN)
    reel.add(picture(1), timed_voice(1, 1.5))

    board = reel.detail().storyboard

    assert board.pictures_note is None
    assert board.voice_note is None


def test_b138_a_page_without_a_voice_take_has_no_take_file() -> None:
    board = collect(reel_of(*PLAIN, tail="")).storyboard

    assert board.take is None
