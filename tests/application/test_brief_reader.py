"""Tests for reading a brief from text (B01) and the Intake station's copy (B92)."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from reelfactory.application.brief_reader import read_brief
from reelfactory.application.intake import run_intake
from reelfactory.domain.brief import Transition
from reelfactory.domain.errors import BriefWrongError

DOCS_FORMAT = Path(__file__).parents[2] / "docs" / "brief-format.md"

FRONT = '+++\nschema = 1\nid = "x"\nprofile = "p"\ntitle = "T"\n+++\n'
SCENE = "## Scene 1\n- Line: Most coffee comes from abroad.\n- Picture: A ship\n"


def example_from_docs() -> str:
    """The example brief, taken from the format doc itself so the two cannot drift apart."""
    text = DOCS_FORMAT.read_text(encoding="utf-8")
    return text.split("```markdown\n", 1)[1].split("```", 1)[0]


def problems_of(text: str) -> tuple[str, ...]:
    with pytest.raises(BriefWrongError) as caught:
        read_brief(text)
    return caught.value.problems


def scene_with(*extra_lines: str, scene: str = SCENE) -> str:
    return FRONT + "\n" + scene + "".join(f"{line}\n" for line in extra_lines)


class TestExampleBrief:
    def test_the_example_in_the_format_doc_reads_correctly(self) -> None:
        brief = read_brief(example_from_docs())
        assert (brief.schema_version, brief.id, brief.profile) == (1, "11-hill-coffee", "coffee-bd")
        assert brief.title == "Coffee in our own hills"
        first, second = brief.scenes
        assert first.line == "Did you know it is coffee picking season in the hills?"
        assert first.mood == "curious"
        assert first.picture == "A coffee branch heavy with red cherries, a misty valley behind"
        assert first.backup == "Red coffee cherries on one branch, plain green background"
        assert first.camera is None
        assert first.motion is None
        assert first.must_show == ("Is there a branch with red cherries?",)
        assert first.sounds[0].text == "leaves"
        assert first.transition is Transition.CUT
        assert second.camera == "slow push in"
        assert second.image == "input/ship.jpg"
        assert second.labels[0].text == "Mostly imported"
        assert second.labels[0].cue_word == "abroad"
        assert second.transition is Transition.DISSOLVE
        assert brief.facts[0].claim == "Most coffee is imported"
        assert brief.facts[0].source == "https://example.org/report"
        assert brief.facts[0].sure == "yes"

    def test_bangla_values_and_a_cue_on_a_bangla_word(self) -> None:
        text = FRONT + (
            "\n## Scene 1\n"
            "- Line: কফির দাম সাড়ে তিনশো টাকা।\n"
            "- Picture: এক কাপ কফি\n"
            "- Text: সাড়ে তিনশো টাকা @ টাকা\n"
        )
        scene = read_brief(text).scenes[0]
        assert scene.line == "কফির দাম সাড়ে তিনশো টাকা।"
        assert scene.labels[0].text == "সাড়ে তিনশো টাকা"
        assert scene.labels[0].cue_word == "টাকা"


class TestReading:
    def test_repeated_text_sound_and_must_show_keep_order(self) -> None:
        brief = read_brief(
            scene_with(
                "- Text: one",
                "- Text: two @ 0.2s",
                "- Sound: birds @ abroad",
                "- Sound: wind",
                "- Must show: A?",
                "- Must show: B?",
            )
        )
        scene = brief.scenes[0]
        assert [item.text for item in scene.labels] == ["one", "two"]
        assert scene.labels[1].cue_seconds == 0.2
        assert scene.sounds[0].cue_word == "abroad"
        assert scene.sounds[1].cue_word is None
        assert scene.must_show == ("A?", "B?")

    def test_cue_uses_the_last_separator_so_a_label_may_contain_an_at_sign(self) -> None:
        item = read_brief(scene_with("- Text: mail @ home @ abroad")).scenes[0].labels[0]
        assert (item.text, item.cue_word) == ("mail @ home", "abroad")

    def test_cue_matches_through_punctuation_and_runs_of_words(self) -> None:
        item = read_brief(scene_with("- Text: x @ coffee comes")).scenes[0].labels[0]
        assert item.cue_word == "coffee comes"
        assert read_brief(scene_with("- Text: x @ abroad")).scenes[0].labels[0].cue_word == "abroad"

    def test_a_cue_on_another_field_is_part_of_its_value(self) -> None:
        scene = read_brief(scene_with("- Camera: push @ nothing")).scenes[0]
        assert scene.camera == "push @ nothing"

    def test_a_motion_line_is_read(self) -> None:
        assert read_brief(scene_with("- Motion: mist drifts")).scenes[0].motion == "mist drifts"

    def test_a_missing_facts_section_is_allowed(self) -> None:
        assert read_brief(scene_with()).facts == ()

    def test_an_empty_source_is_allowed_in_facts(self) -> None:
        text = (
            scene_with()
            + "\n## Facts and sources\n| Claim | Source | Sure? |\n|---|---|---|\n| A | | |\n"
        )
        assert read_brief(text).facts[0].source == ""

    def test_a_cue_on_a_number_matches_the_number_as_written(self) -> None:
        text = scene_with(
            "- Text: price @ 350", scene="## Scene 1\n- Line: It costs 350 taka.\n- Picture: p\n"
        )
        assert read_brief(text).scenes[0].labels[0].cue_word == "350"


BAD_BRIEFS = [
    pytest.param(scene_with("- Lien: typo"), ["Lien", "Scene 1"], id="B01-unknown-field"),
    pytest.param(scene_with("- must show: A?"), ["must show", "Scene 1"], id="field-case-matters"),
    pytest.param(scene_with("- Camera:"), ["Camera", "Scene 1", "empty"], id="empty-value"),
    pytest.param(
        FRONT.replace("schema = 1", "schema = 1.0") + SCENE, ["schema", "1.0"], id="schema-float"
    ),
    pytest.param(
        FRONT + "\n## Scene 2\n- Line: Hi\n- Picture:\n",
        ["Picture", "Scene 2", "empty"],
        id="empty-picture",
    ),
    pytest.param(
        scene_with("- Mood: a", "- Mood: b"), ["Mood", "Scene 1", "more than once"], id="repeat"
    ),
    pytest.param(
        FRONT + "\n## Scene 3\n- Picture: p\n", ["Line", "Scene 3", "missing"], id="missing-line"
    ),
    pytest.param(scene_with("- Image: a.jpg"), ["Scene 1", "exactly one"], id="picture-and-image"),
    pytest.param(
        FRONT + "\n## Scene 1\n- Line: Hi\n",
        ["Scene 1", "exactly one"],
        id="neither-picture-nor-image",
    ),
    pytest.param(scene_with("just words"), ["Scene 1", "just words"], id="not-a-field-line"),
    pytest.param(scene_with() + "\n" + SCENE, ["Scene 1", "more than once"], id="duplicate-scene"),
    pytest.param(
        scene_with("- Text: x @ nowhere"), ["Scene 1", "Text", "nowhere"], id="cue-not-in-line"
    ),
    pytest.param(scene_with("- Text: x @ -1s"), ["Scene 1", "Text", "-1s"], id="bad-seconds"),
    pytest.param(scene_with("- Text: @ abroad"), ["Scene 1", "Text", "cue"], id="cue-without-text"),
    pytest.param(
        scene_with("- Text: x @ ..."), ["Scene 1", "Text", "..."], id="cue-only-punctuation"
    ),
    pytest.param(
        scene_with("- Sound: x @ abro"), ["Scene 1", "Sound", "abro"], id="partial-word-cue"
    ),
    pytest.param(
        scene_with("- Transition: wipe"), ["Scene 1", "Transition", "wipe"], id="bad-transition"
    ),
    pytest.param(
        scene_with("- Transition: cut"), ["Scene 1", "Transition", "cut"], id="transition-cut"
    ),
    pytest.param(
        scene_with(
            "- Text: nineties @ 1990s",
            scene="## Scene 1\n- Line: Back in the 1990s it was cheap.\n- Picture: p\n",
        ),
        ["Scene 1", "Text", "1990s", "ambiguous", "2s"],
        id="cue-ambiguous-seconds-and-word",
    ),
    pytest.param(
        scene_with() + "\n## Extras\n", ["Extras", "unknown section"], id="unknown-section"
    ),
    pytest.param("## Scene 1\n", ["front matter", "missing"], id="no-front-matter"),
    pytest.param("+++\nschema = 1\n", ["front matter", "not closed"], id="unclosed-front-matter"),
    pytest.param("+++\nschema = \n+++\n" + SCENE, ["front matter", "TOML"], id="malformed-toml"),
    pytest.param(
        FRONT.replace('title = "T"\n', "") + SCENE,
        ["front matter", "missing key 'title'"],
        id="missing-key",
    ),
    pytest.param(
        FRONT.replace("+++\n", '+++\nmood = "x"\n', 1) + SCENE,
        ["unknown key 'mood'"],
        id="unknown-key",
    ),
    pytest.param(
        FRONT.replace("schema = 1", "schema = 2") + SCENE,
        ["schema", "2", "not supported"],
        id="schema",
    ),
    pytest.param(
        FRONT.replace('title = "T"', 'title = ""') + SCENE,
        ["'title'", "non-empty"],
        id="empty-title",
    ),
    pytest.param(
        FRONT + "\n## Scene 1\n- Line:\n- Picture: p\n",
        ["Scene 1", "'Line'", "empty"],
        id="empty-line",
    ),
    pytest.param(FRONT, ["no scenes"], id="no-scenes"),
    pytest.param(
        FRONT + "\n## Scene 0\n- Line: Hi\n- Picture: p\n", ["Scene 0"], id="scene-number-zero"
    ),
    pytest.param(
        scene_with() + "\n## Facts and sources\n| Claim | Why |\n|---|---|\n",
        ["Facts", "header"],
        id="bad-facts-header",
    ),
    pytest.param(
        scene_with() + "\n## Facts and sources\n| Claim | Source | Sure? |\n| A | B | C |\n",
        ["Facts", "|---|"],
        id="no-facts-separator",
    ),
    pytest.param(
        scene_with()
        + "\n## Facts and sources\n| Claim | Source | Sure? |\n|---|---|---|\n| A | B |\n",
        ["Facts", "2 cells"],
        id="short-facts-row",
    ),
    pytest.param(
        scene_with()
        + "\n## Facts and sources\n| Claim | Source | Sure? |\n|---|---|---|\n| | B | C |\n",
        ["Facts", "empty Claim"],
        id="empty-claim",
    ),
    pytest.param("hello\n" + FRONT, ["front matter"], id="text-before-front-matter"),
    pytest.param(
        FRONT + "stray\n" + SCENE, ["outside any section", "stray"], id="line-outside-section"
    ),
]


@pytest.mark.parametrize(("text", "expected_parts"), BAD_BRIEFS)
def test_b01_a_wrong_brief_is_rejected_with_a_message_naming_what_is_wrong(
    text: str, expected_parts: list[str]
) -> None:
    problems = problems_of(text)
    assert any(all(part in problem for part in expected_parts) for problem in problems), problems


def test_b01_every_problem_is_reported_at_once() -> None:
    text = scene_with("- Lien: a", "- Camera:", "- Text: x @ nowhere")
    assert len(problems_of(text)) == 3


def test_b01_lien_message_names_lien_and_its_scene() -> None:
    (problem,) = problems_of(scene_with("- Lien: typo"))
    assert "Lien" in problem
    assert "Scene 1" in problem


class TestEveryProblemIsReported:
    def test_b01_a_stray_line_mentioning_line_does_not_hide_the_missing_line(self) -> None:
        text = FRONT + "\n## Scene 1\nsee 'Line' here\n- Picture: p\n"
        problems = problems_of(text)
        assert any("missing field 'Line'" in problem for problem in problems), problems
        assert any("see 'Line' here" in problem for problem in problems), problems

    def test_b01_an_unknown_field_does_not_hide_the_picture_or_image_problem(self) -> None:
        problems = problems_of(scene_with("- Lien: typo", "- Image: a.jpg"))
        assert any("Lien" in problem for problem in problems), problems
        assert any("exactly one of picture or image" in problem for problem in problems), problems

    def test_b01_a_bad_cue_does_not_hide_the_picture_or_image_problem(self) -> None:
        problems = problems_of(scene_with("- Text: x @ nowhere", "- Image: a.jpg"))
        assert any("nowhere" in problem for problem in problems), problems
        assert any("exactly one of picture or image" in problem for problem in problems), problems

    def test_b01_an_empty_line_is_reported_once_not_also_as_missing(self) -> None:
        problems = problems_of(FRONT + "\n## Scene 1\n- Line:\n- Picture: p\n")
        assert len(problems) == 1
        assert "empty" in problems[0]

    def test_b01_a_cue_does_not_add_a_second_problem_when_the_line_is_missing(self) -> None:
        problems = problems_of(FRONT + "\n## Scene 1\n- Picture: p\n- Text: x @ abroad\n")
        assert len(problems) == 1
        assert "missing field 'Line'" in problems[0]


COMPOSED = "\u09b8\u09be\u09dc\u09c7"  # সাড়ে with ড় as one code point
DECOMPOSED = "\u09b8\u09be\u09a1\u09bc\u09c7"  # সাড়ে with ড plus the nukta sign


@pytest.mark.parametrize(
    ("line_form", "cue_form"),
    [
        pytest.param(COMPOSED, COMPOSED, id="both-composed"),
        pytest.param(COMPOSED, DECOMPOSED, id="line-composed-cue-with-nukta"),
        pytest.param(DECOMPOSED, COMPOSED, id="line-with-nukta-cue-composed"),
    ],
)
def test_cue_matches_bangla_letters_typed_either_way(line_form: str, cue_form: str) -> None:
    """The same Bangla word typed as one code point or as letter plus nukta must match."""
    text = scene_with(
        f"- Text: x @ {cue_form}",
        scene=f"## Scene 1\n- Line: কফির দাম {line_form} তিনশো টাকা।\n- Picture: p\n",
    )
    assert read_brief(text).scenes[0].labels[0].cue_word == cue_form


class TestIntakeCopy:
    def test_b92_groundwork_the_jobs_brief_cannot_be_changed_after_intake(self) -> None:
        """Groundwork only: the mid-run proof (edit brief.md between two stations) is in T1.9."""
        job = run_intake(example_from_docs())
        scene = job.brief.scenes[0]

        with pytest.raises(ValidationError):
            scene.line = "changed"
        with pytest.raises(ValidationError):
            job.brief.title = "changed"
        assert job.brief.scenes[0].line == scene.line

    def test_wrong_brief_stops_intake(self) -> None:
        with pytest.raises(BriefWrongError):
            run_intake("nothing")
