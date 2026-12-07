"""Unit tests for the brief objects: Fact, Scene and Brief."""

import pytest
from pydantic import ValidationError

from reelfactory.domain.brief import Brief, Fact, Scene


def make_scene(number: int = 1, **fields: object) -> Scene:
    values: dict[str, object] = {"number": number, "line": "Hello", "picture": "A branch"}
    values.update(fields)
    return Scene.model_validate(values)


def make_brief(*scenes: Scene) -> Brief:
    return Brief(
        schema=1,
        id="11-hill-coffee",
        profile="coffee-bd",
        title="Coffee",
        scenes=scenes or (make_scene(),),
    )


class TestScene:
    def test_picture_scene_with_all_optional_fields(self) -> None:
        scene = make_scene(
            mood="curious",
            backup="Plain cherries",
            must_show=("Is there a branch?",),
            camera="slow push in",
            motion="mist drifts",
            text="Mostly imported",
            sound="leaves",
        )
        assert scene.must_show == ("Is there a branch?",)

    def test_image_scene(self) -> None:
        scene = make_scene(picture=None, image="input/ship.jpg")
        assert scene.image == "input/ship.jpg"

    def test_both_picture_and_image_is_rejected(self) -> None:
        with pytest.raises(ValidationError, match="exactly one"):
            make_scene(image="input/ship.jpg")

    def test_neither_picture_nor_image_is_rejected(self) -> None:
        with pytest.raises(ValidationError, match="exactly one"):
            make_scene(picture=None)

    def test_unknown_field_is_rejected_not_dropped(self) -> None:
        with pytest.raises(ValidationError, match="lien"):
            make_scene(lien="typo")

    def test_number_must_be_at_least_one(self) -> None:
        with pytest.raises(ValidationError):
            make_scene(0)

    def test_line_must_not_be_empty(self) -> None:
        with pytest.raises(ValidationError):
            make_scene(line="")

    def test_more_than_three_questions_is_not_a_domain_rule(self) -> None:
        assert len(make_scene(must_show=("a?", "b?", "c?", "d?")).must_show) == 4

    def test_bangla_values_are_kept_and_unknown_mood_accepted(self) -> None:
        scene = make_scene(line="সাড়ে তিনশো টাকা", mood="অদ্ভুত")
        assert scene.line == "সাড়ে তিনশো টাকা"
        assert scene.mood == "অদ্ভুত"

    def test_assigning_to_a_field_of_a_frozen_scene_is_rejected(self) -> None:
        scene = make_scene()
        with pytest.raises(ValidationError):
            scene.line = "changed"


class TestFact:
    def test_source_may_be_empty(self) -> None:
        assert Fact(claim="Imported").source == ""

    def test_claim_must_not_be_empty(self) -> None:
        with pytest.raises(ValidationError):
            Fact(claim="")


class TestBrief:
    def test_builds_with_scenes_and_facts(self) -> None:
        brief = Brief(
            schema=1,
            id="x",
            profile="p",
            title="T",
            scenes=(make_scene(1), make_scene(3)),
            facts=(Fact(claim="Imported", source="https://example.org", sure="yes"),),
        )
        assert [scene.number for scene in brief.scenes] == [1, 3]
        assert brief.facts[0].sure == "yes"

    def test_needs_a_scene(self) -> None:
        with pytest.raises(ValidationError):
            Brief(schema=1, id="x", profile="p", title="T", scenes=())

    def test_duplicate_scene_numbers_are_rejected(self) -> None:
        with pytest.raises(ValidationError, match="unique"):
            make_brief(make_scene(1), make_scene(1))

    @pytest.mark.parametrize("missing", ["schema", "id", "profile", "title"])
    def test_front_matter_is_required(self, missing: str) -> None:
        values: dict[str, object] = {
            "schema": 1,
            "id": "x",
            "profile": "p",
            "title": "T",
            "scenes": [make_scene()],
        }
        del values[missing]
        with pytest.raises(ValidationError):
            Brief.model_validate(values)

    def test_json_round_trip_uses_the_schema_name_and_loads_back(self) -> None:
        brief = make_brief(make_scene(1), make_scene(2))
        saved = brief.model_dump_json()
        assert '"schema":1' in saved
        assert Brief.model_validate_json(saved) == brief

    def test_can_also_be_read_by_field_name(self) -> None:
        brief = Brief.model_validate(
            {
                "schema_version": 2,
                "id": "x",
                "profile": "p",
                "title": "T",
                "scenes": (make_scene(),),
            }
        )
        assert brief.schema_version == 2
