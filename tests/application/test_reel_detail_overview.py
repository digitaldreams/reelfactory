"""Overview's list of things to look at, and where each one links (S6, D23, B138)."""

import pytest
from detail_parts import BUILD, Reel, finished_reel, flagged, record
from detail_tab_parts import PLAIN, collect, picture, reel_of

from reelfactory.application.reel_detail_look_at import FLAG_TABS
from reelfactory.domain.art_review import ArtReview, ReviewFix
from reelfactory.domain.job import Station, StationRecord, WeakResultFlag
from reelfactory.domain.reel_detail_tabs import LookAtItem, LookAtKind, TabName
from reelfactory.domain.validation import ValidationWarning


def items_of(reel: Reel) -> tuple[LookAtItem, ...]:
    return reel.detail().overview.items


def test_b138_a_reel_never_built_has_nothing_to_look_at_and_says_so() -> None:
    overview = collect(reel_of(*PLAIN)).overview

    assert overview.items == ()
    assert overview.empty is not None
    assert "not been built" in overview.empty.sentence


def test_b138_a_finished_reel_with_nothing_wrong_says_there_is_nothing_to_look_at() -> None:
    overview = finished_reel().detail().overview

    assert overview.items == ()
    assert overview.empty is not None
    assert overview.empty.sentence.startswith("Nothing to look at")


def test_b138_a_warning_links_to_its_scene_or_to_the_script_tab() -> None:
    reel = reel_of(*PLAIN)
    warnings = (
        ValidationWarning(check="length", scene_number=2, message="too long"),
        ValidationWarning(check="facts", message="no facts"),
    )
    reel.job = reel.job.model_copy(update={"warnings": warnings})

    scene, whole = items_of(reel)

    assert (scene.kind, scene.source, scene.message) == (LookAtKind.WARNING, "length", "too long")
    assert (scene.scene_number, scene.tab) == (2, None)
    assert (whole.scene_number, whole.tab) == (None, TabName.SCRIPT)


def test_b138_a_flag_of_a_scene_links_to_its_card_with_its_reasons() -> None:
    reel = reel_of(*PLAIN)
    flag = WeakResultFlag(scene_number=1, station=Station.PICTURES, what="missed", reasons=("a",))
    reel.add(picture(1).model_copy(update={"flags": (flag,)}), picture(2))

    (item,) = items_of(reel)

    assert (item.kind, item.source, item.message, item.reasons) == (
        LookAtKind.FLAG,
        "pictures",
        "missed",
        ("a",),
    )
    assert (item.scene_number, item.tab) == (1, None)


@pytest.mark.parametrize(
    ("station", "tab"),
    [
        (Station.INTAKE, TabName.SCRIPT),
        (Station.VALIDATE, TabName.SCRIPT),
        (Station.REPORT, TabName.VIDEO),
        (Station.RENDER, TabName.VIDEO),
        (Station.CHECK, TabName.VIDEO),
        (Station.REVIEW, TabName.REVIEW),
        (Station.PICTURES, TabName.STORYBOARD),
        (Station.CHANGES, TabName.STORYBOARD),
        (Station.MOTION, TabName.STORYBOARD),
        (Station.VOICE, TabName.STORYBOARD),
    ],
)
def test_b138_a_flag_of_the_whole_video_links_to_the_tab_that_tells_about_it(
    station: Station, tab: TabName
) -> None:
    reel = reel_of(*PLAIN)
    reel.add(flagged(station))

    (item,) = items_of(reel)

    assert (item.scene_number, item.tab) == (None, tab)


def test_b138_every_station_has_a_tab_for_its_whole_video_flags() -> None:
    assert set(FLAG_TABS) == set(Station)


def test_b138_a_fix_links_to_its_card_or_to_the_review_tab() -> None:
    reel = reel_of(*PLAIN)
    fixes = (
        ReviewFix(time="0:02", scene=1, problem="flat.", fix="add depth"),
        ReviewFix(time="0:09", problem="long", fix="cut"),
        ReviewFix(time="0:11", scene=9, problem="odd", fix="redo"),
    )
    review = ArtReview(scores={"variety": 5.0}, overall=5.0, fixes=fixes)
    reel.add(StationRecord(station=Station.REVIEW, result="", art_review=review))

    with_scene, without, unknown_scene = items_of(reel)

    assert (with_scene.kind, with_scene.source, with_scene.message) == (
        LookAtKind.FIX,
        "0:02 #1",
        "flat. add depth",
    )
    assert (with_scene.scene_number, with_scene.tab) == (1, None)
    assert (without.scene_number, without.tab) == (None, TabName.REVIEW)
    assert (unknown_scene.scene_number, unknown_scene.tab) == (None, TabName.REVIEW)


def test_b138_the_list_has_warnings_then_flags_then_fixes() -> None:
    reel = finished_reel()
    reel.add(record(1, Station.PICTURES, "p.png"), flagged(Station.CHECK))
    reel.add(reel.render(BUILD))
    warning = ValidationWarning(check="c", message="careful")
    reel.job = reel.job.model_copy(update={"warnings": (warning,)})
    review = ArtReview(
        scores={"variety": 5.0},
        overall=5.0,
        fixes=(ReviewFix(time="0:02", scene=2, problem="flat", fix="add depth"),),
    )
    reel.add(StationRecord(station=Station.REVIEW, result="", art_review=review))

    kinds = [item.kind for item in items_of(reel)]

    assert kinds == [LookAtKind.WARNING, LookAtKind.FLAG, LookAtKind.FIX]


def test_b138_a_thing_to_look_at_links_to_one_place() -> None:
    with pytest.raises(ValueError, match="never both"):
        LookAtItem(kind=LookAtKind.FLAG, source="x", message="m", scene_number=1, tab=TabName.VIDEO)
    with pytest.raises(ValueError, match="never both"):
        LookAtItem(kind=LookAtKind.FLAG, source="x", message="m")
