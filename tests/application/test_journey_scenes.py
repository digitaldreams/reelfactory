"""Tests for a scene with a Traveller: reading it, refusing a wrong one, its timeline (131)."""

import pytest
from factory_line import FACTS, FRONT, SAMPLE, FactoryLine

from reelfactory.adapters.fakes.renderer import FakeRenderer
from reelfactory.application.brief_reader import read_brief
from reelfactory.application.check import moving_until
from reelfactory.application.profile_loader import load_profile
from reelfactory.application.render import RenderStation
from reelfactory.application.validate import run_validate
from reelfactory.domain.brief import Stop
from reelfactory.domain.errors import BriefWrongError, UnknownError
from reelfactory.domain.job import Job, Station
from reelfactory.domain.profile import PROFILE_FILES, Profile
from reelfactory.domain.route import Place
from reelfactory.domain.timeline import Timeline, TimelineEntry

# The fake aligner gives every spoken word 0.4 s: "hills" starts at 0.8, "ships" at 1.6.
LINE = "Coffee left hills by ships and came here."
CUP = "- Traveller: input/cup.png\n"
HILLS = "- Stop: Hills (300, 1200) @ hills\n"
SHIPS = "- Stop: The sea (700, 600) @ ships\n"
JOURNEY = """
[journey]
traveller_width = 200
trail_colour = "#884422"
dot_size = 16
dot_spacing = 40
bend = 0.2
"""


def job_of(fields: str) -> Job:
    scene = f"## Scene 1\n- Line: {LINE}\n- Picture: A sheet of paper\n{fields}"
    return Job(brief=read_brief(FRONT + scene + FACTS))


def page(journey: str = JOURNEY) -> Profile:
    texts = {path: (SAMPLE / path).read_text() for path in PROFILE_FILES}
    texts["settings.toml"] += journey
    return load_profile("sample", texts)


def add_cup(factory: FactoryLine, content: bytes = b"cup") -> None:
    (factory.video_folder / "input").mkdir(parents=True, exist_ok=True)
    (factory.video_folder / "input" / "cup.png").write_bytes(content)


def station_of(factory: FactoryLine, profile: Profile) -> RenderStation:
    return RenderStation(
        factory.renderer, factory.finisher, profile, factory.video_folder, factory.files
    )


def built_entry(factory: FactoryLine, fields: str) -> TimelineEntry:
    add_cup(factory)
    station_of(factory, page()).run(factory.made_before_motion(job_of(fields)))
    timeline = factory.renderer.calls[-1].arguments[0]
    assert isinstance(timeline, Timeline)
    return timeline.entries[0]


def problems_of(factory: FactoryLine, fields: str, profile: Profile | None = None) -> str:
    brief = job_of(fields).brief.model_copy(update={"id": factory.video_folder.name})
    with pytest.raises(BriefWrongError) as caught:
        run_validate(brief, profile or page(), factory.video_folder, factory.files, FakeRenderer())
    return "\n".join(caught.value.problems)


def test_a_stop_is_read_with_its_name_its_place_and_its_cue() -> None:
    (scene,) = job_of(CUP + HILLS + "- Stop: The sea (700,600) @ 2s\n").brief.scenes

    assert scene.traveller == "input/cup.png"
    assert scene.stops == (
        Stop(text="Hills", x=300, y=1200, cue_word="hills"),
        Stop(text="The sea", x=700, y=600, cue_seconds=2),
    )
    assert scene.names_on_screen == ("Hills", "The sea")


@pytest.mark.parametrize(
    ("fields", "message"),
    [
        (CUP + HILLS, "a traveller needs at least two stops"),
        (HILLS + SHIPS, "a stop needs a traveller"),
        (CUP + HILLS + "- Stop: The sea @ ships\n", "write a name and its place in pixels"),
        (CUP + HILLS + "- Stop: Sea (7, 6) @ boats\n", "cue word 'boats' is not in the line"),
    ],
)
def test_a_badly_written_journey_is_a_wrong_brief(fields: str, message: str) -> None:
    with pytest.raises(BriefWrongError) as caught:
        job_of(fields)

    assert len(caught.value.problems) == 1
    assert message in caught.value.problems[0]


@pytest.mark.parametrize(
    ("fields", "message"),
    [
        (HILLS + SHIPS, "traveller 'input/cup.png'"),
        ("- Camera: slow push in\n" + HILLS + SHIPS, "a scene with a Traveller has no camera move"),
        ("- Motion: mist\n" + HILLS + SHIPS, "a Traveller or a Motion line, not both"),
        (HILLS + "- Stop: Sea (1080, 5) @ ships\n", "(1080, 5) is outside the 1080x1920 frame"),
        (HILLS + "- Stop: Sea (7, 5)\n", "the stop 'Sea' needs a cue"),
        (HILLS + "- Stop: Sea (7, 5) @ 2s\n", "all be cued by words or all by seconds"),
        (SHIPS + HILLS, "the stop 'Hills' must be cued later than the stop 'The sea'"),
    ],
)
def test_validate_refuses_a_journey_that_cannot_be_made(
    factory: FactoryLine, fields: str, message: str
) -> None:
    assert message in problems_of(factory, CUP + fields)


def test_validate_refuses_a_traveller_outside_the_project(factory: FactoryLine) -> None:
    problems = problems_of(factory, "- Traveller: ../cup.png\n" + HILLS + SHIPS)

    assert "traveller '../cup.png' leaves the project folders" in problems


def test_a_page_without_a_journey_look_refuses_a_traveller(factory: FactoryLine) -> None:
    assert "no [journey] table" in problems_of(factory, CUP + HILLS + SHIPS, page(journey=""))


@pytest.mark.parametrize(
    "stops",
    [
        HILLS + SHIPS,
        "- Stop: Hills (300, 1200)\n" + SHIPS,
        "- Stop: A (1, 2)\n- Stop: B (3, 4) @ 2s\n",
    ],
)
def test_a_good_journey_passes(factory: FactoryLine, stops: str) -> None:
    add_cup(factory)
    brief = job_of(CUP + stops).brief.model_copy(update={"id": factory.video_folder.name})

    run_validate(brief, page(), factory.video_folder, factory.files, FakeRenderer())


def test_the_traveller_is_at_each_stop_when_its_word_is_said(factory: FactoryLine) -> None:
    entry = built_entry(factory, CUP + HILLS + SHIPS)

    assert entry.journey is not None
    assert entry.journey.traveller_path == factory.video_folder / "input" / "cup.png"
    assert entry.journey.look.traveller_width == 200
    assert [stop.place for stop in entry.journey.stops] == [Place(300, 1200), Place(700, 600)]
    assert [stop.arrives for stop in entry.journey.stops] == pytest.approx([0.8, 1.6])


def test_a_stops_name_is_a_label_below_its_place_after_the_scenes_own_labels(
    factory: FactoryLine,
) -> None:
    entry = built_entry(factory, "- Text: 1550\n" + CUP + HILLS + SHIPS)

    assert [(label.text, label.under) for label in entry.labels] == [
        ("1550", None),
        ("Hills", Place(300, 1200)),
        ("The sea", Place(700, 600)),
    ]
    assert [label.start for label in entry.labels] == pytest.approx([0, 0.8, 1.6])


def test_the_camera_holds_still_and_the_picture_moves_until_the_last_stop(
    factory: FactoryLine,
) -> None:
    entry = built_entry(factory, CUP + HILLS + SHIPS)

    assert entry.camera.is_still
    assert moving_until(entry) == pytest.approx(1.6)


def test_a_new_cup_a_moved_stop_or_a_new_look_draws_the_video_again(factory: FactoryLine) -> None:
    add_cup(factory)

    def made_from(fields: str, profile: Profile) -> dict[str, str]:
        job = station_of(factory, profile).run(factory.made_before_motion(job_of(fields)))
        record = job.record_for(None, Station.RENDER)
        assert record is not None
        return record.made_from

    before = made_from(CUP + HILLS + SHIPS, page())
    moved = made_from(CUP + HILLS + SHIPS.replace("700", "710"), page())
    new_look = made_from(CUP + HILLS + SHIPS, page(JOURNEY.replace("0.2", "0.1")))
    add_cup(factory, b"another cup")
    new_cup = made_from(CUP + HILLS + SHIPS, page())

    assert before not in (moved, new_look, new_cup)
    assert "journey" not in made_from("", page())  # other videos are not drawn again


def test_a_page_that_lost_its_journey_look_is_an_unknown_error(factory: FactoryLine) -> None:
    add_cup(factory)
    made = factory.made_before_motion(job_of(CUP + HILLS + SHIPS))

    with pytest.raises(UnknownError, match=r"no \[journey\] table"):
        station_of(factory, page(journey="")).run(made)
