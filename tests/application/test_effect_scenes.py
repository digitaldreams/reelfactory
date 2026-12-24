"""Tests for a scene with an Effect: reading it, refusing a wrong one, its timeline (132)."""

import pytest
from factory_line import FactoryLine
from test_journey_scenes import add_cup, job_of, page, station_of

from reelfactory.adapters.fakes.renderer import FakeRenderer
from reelfactory.application.check import moving_until
from reelfactory.application.validate import run_validate
from reelfactory.domain.brief import EffectKind
from reelfactory.domain.errors import BriefWrongError, UnknownError
from reelfactory.domain.job import Station
from reelfactory.domain.profile import Profile
from reelfactory.domain.route import Place
from reelfactory.domain.timeline import Timeline, TimelineEntry

EFFECTS = """
[effects]
night_colour = "#202040"
glow_colour = "#FFCC66"
light_seconds = 1.0
steam_colour = "#FFFFFF"
rain_colour = "#FFFFFF"
landing_height = 100
landing_seconds = 0.3
"""
LIGHT = "- Effect: light (300, 500) (800, 500) @ hills\n"
STEAM = "- Effect: steam (540, 900, 160)\n"
RAIN = "- Effect: rain (0, 0) (500, 0) (500, 900)\n"
CUP = "- Effect: arrives input/cup.png (540, 900, 120) @ ships\n"


def built_entry(factory: FactoryLine, fields: str) -> TimelineEntry:
    add_cup(factory)
    station_of(factory, page(EFFECTS)).run(factory.made_before_motion(job_of(fields)))
    timeline = factory.renderer.calls[-1].arguments[0]
    assert isinstance(timeline, Timeline)
    return timeline.entries[0]


def validate(factory: FactoryLine, fields: str, profile: Profile) -> None:
    brief = job_of(fields).brief.model_copy(update={"id": factory.video_folder.name})
    run_validate(brief, profile, factory.video_folder, factory.files, FakeRenderer())


def test_each_kind_of_effect_is_read_with_its_parts() -> None:
    light, steam, rain, cup = job_of(LIGHT + STEAM + RAIN + CUP).brief.scenes[0].effects

    assert (light.kind, light.places) == (EffectKind.LIGHT, (Place(300, 500), Place(800, 500)))
    assert (steam.kind, steam.places, steam.width) == (EffectKind.STEAM, (Place(540, 900),), 160)
    assert (rain.kind, len(rain.places), rain.cue_word) == (EffectKind.RAIN, 3, None)
    assert (cup.kind, cup.file, cup.width) == (EffectKind.ARRIVES, "input/cup.png", 120)
    assert cup.cue_word == "ships"


@pytest.mark.parametrize(
    ("line", "message"),
    [
        ("snow (1, 2, 3)", "write one of light, steam, rain, arrives"),
        ("steam 1, 2", "write one of light, steam, rain, arrives"),
        ("light (300, 500)", "write it like: light"),
        ("light", "write it like: light"),
        ("arrives cup.png", "write it like: arrives"),
        ("arrives @ hills", "write it like: arrives"),
        ("light (300, 500, 6) @ hills", "write it like: light"),
        ("rain (1, 2) (3, 4)", "write it like: rain"),
        ("steam (1, 2)", "write it like: steam"),
        ("steam cup.png (1, 2, 3)", "write it like: steam"),
        ("arrives (1, 2, 3) @ hills", "write it like: arrives"),
        ("arrives cup.png (1, 2, 3)", "write it like: arrives"),
        ("steam (1, 2, 3) @ boats", "cue word 'boats' is not in the line"),
    ],
)
def test_a_badly_written_effect_is_a_wrong_brief(line: str, message: str) -> None:
    with pytest.raises(BriefWrongError) as caught:
        job_of(f"- Effect: {line}\n")

    assert len(caught.value.problems) == 1
    assert message in caught.value.problems[0]


@pytest.mark.parametrize(
    ("fields", "message"),
    [
        (CUP, "effect 'input/cup.png'"),
        ("- Effect: steam (1081, 5, 9)\n", "outside the 1080x1920 frame"),
        ("- Motion: mist\n" + STEAM, "an Effect or a Motion line, not both"),
    ],
)
def test_validate_refuses_an_effect_that_cannot_be_made(
    factory: FactoryLine, fields: str, message: str
) -> None:
    with pytest.raises(BriefWrongError) as caught:
        validate(factory, fields, page(EFFECTS))

    assert message in "\n".join(caught.value.problems)


def test_a_page_without_an_effects_look_refuses_an_effect(factory: FactoryLine) -> None:
    with pytest.raises(BriefWrongError, match=r"no \[effects\] table"):
        validate(factory, STEAM, page(""))


def test_a_good_effect_passes(factory: FactoryLine) -> None:
    add_cup(factory)

    validate(factory, LIGHT + CUP, page(EFFECTS))


def test_the_timeline_has_each_effect_at_its_second(factory: FactoryLine) -> None:
    effects = built_entry(factory, LIGHT + STEAM + RAIN + CUP).effects

    assert effects is not None
    assert effects.look.light_seconds == 1.0
    assert effects.lights[0].start == pytest.approx(0.8)
    assert (effects.steam[0].start, effects.rain[0].start) == (0, 0)
    assert effects.arrivals[0].start == pytest.approx(1.6)
    assert effects.arrivals[0].picture_path == factory.video_folder / "input" / "cup.png"


def test_an_effect_may_be_planned_before_the_painting_exists(factory: FactoryLine) -> None:
    planned = "- Effect: light @ hills\n- Effect: arrives input/cup.png @ ships\n- Effect: rain\n"

    effects = job_of(planned).brief.scenes[0].effects

    assert [effect.places for effect in effects] == [(), (), ()]
    assert built_entry(factory, planned).effects is None


def test_only_the_effects_with_places_are_drawn(factory: FactoryLine) -> None:
    effects = built_entry(factory, "- Effect: steam\n" + STEAM).effects

    assert effects is not None
    assert [steam.place for steam in effects.steam] == [Place(540, 900)]


@pytest.mark.parametrize(
    ("fields", "starts"),
    [
        (CUP + "- Sound: tap @ ships\n- Sound: tap @ hills\n", [1.9, 0.8]),
        ("- Effect: arrives input/cup.png @ ships\n- Sound: tap @ ships\n", [1.6]),
        (LIGHT + "- Sound: tap @ hills\n", [0.8]),
    ],
)
def test_a_sound_cued_with_an_arriving_thing_is_heard_as_it_lands(
    factory: FactoryLine, fields: str, starts: list[float]
) -> None:
    (factory.video_folder / "sounds").mkdir(parents=True)
    (factory.video_folder / "sounds" / "tap.wav").write_bytes(b"tap")

    entry = built_entry(factory, fields)

    assert [sound.start for sound in entry.sounds] == pytest.approx(starts)


def test_steam_moves_the_picture_until_the_scene_ends(factory: FactoryLine) -> None:
    entry = built_entry(factory, STEAM)

    assert moving_until(entry) == entry.end


def test_a_changed_effect_or_look_draws_the_video_again(factory: FactoryLine) -> None:
    add_cup(factory)

    def made_from(fields: str, profile: Profile) -> dict[str, str]:
        job = station_of(factory, profile).run(factory.made_before_motion(job_of(fields)))
        record = job.record_for(None, Station.RENDER)
        assert record is not None
        return record.made_from

    before = made_from(CUP, page(EFFECTS))
    moved = made_from(CUP.replace("540", "550"), page(EFFECTS))
    new_look = made_from(CUP, page(EFFECTS.replace("0.3", "0.4")))
    add_cup(factory, b"another cup")

    assert before not in (moved, new_look, made_from(CUP, page(EFFECTS)))
    assert not {"effects", "sound.fade_out"} & made_from("", page(EFFECTS)).keys()


def test_a_page_that_lost_its_effects_look_is_an_unknown_error(factory: FactoryLine) -> None:
    made = factory.made_before_motion(job_of(STEAM))

    with pytest.raises(UnknownError, match=r"no \[effects\] table"):
        station_of(factory, page("")).run(made)
