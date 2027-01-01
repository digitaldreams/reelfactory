"""Tests for reading a `post.toml` from text (B119, B128)."""

import json

import pytest

from reelfactory.application.post_reader import (
    DESCRIPTION_LIMIT,
    TAGS_LIMIT,
    TITLE_LIMIT,
    check_post_text,
    read_post,
    tags_size,
)
from reelfactory.domain.errors import BriefWrongError
from reelfactory.domain.post import Destination

BOTH = (Destination.FACEBOOK, Destination.YOUTUBE)
FACEBOOK_ONLY = (Destination.FACEBOOK,)
YOUTUBE_ONLY = (Destination.YOUTUBE,)

TOP = """reminders = [
  "The voice must come from a paid ElevenLabs plan.",
  'Turn on the AI label (YouTube Studio: "AI use").',
]
first_comment = "স্বাদে কতটা তফাত পেলেন, জানান।"
"""
FACEBOOK = '''[facebook]
text = """
কফি তেতো হচ্ছে? ☕

✅ চুলা বন্ধ করে ১ মিনিট অপেক্ষা

#কফি #CoffeeBeansBangladesh
"""
'''
YOUTUBE = '''[youtube]
title = "কফি তেতো হয় কেন? | Bitter Coffee Fix"
description = """
ঘরে বানানো কফি তেতো লাগে?

#কফি #Shorts
"""
tags = ["কফি তেতো হয় কেন", "bitter coffee fix", "coffee"]
'''
FULL = TOP + "\n" + FACEBOOK + "\n" + YOUTUBE


def quoted(text: str) -> str:
    """A TOML basic string for any text (JSON strings are valid TOML basic strings)."""
    return json.dumps(text, ensure_ascii=False)


def youtube_with(title: str = "T", description: str = "D", tags: tuple[str, ...] = ("a",)) -> str:
    tag_list = ", ".join(quoted(tag) for tag in tags)
    return (
        f"[youtube]\ntitle = {quoted(title)}\ndescription = {quoted(description)}\n"
        f"tags = [{tag_list}]\n"
    )


def problems_of(text: str, destinations: tuple[Destination, ...] = BOTH) -> tuple[str, ...]:
    with pytest.raises(BriefWrongError) as caught:
        read_post(text, destinations)
    return caught.value.problems


class TestEveryPart:
    def test_b119_each_part_is_read(self) -> None:
        post = read_post(FULL, BOTH)
        assert post.facebook is not None
        assert post.facebook.startswith("কফি তেতো হচ্ছে? ☕")
        assert post.youtube is not None
        assert post.youtube.title == "কফি তেতো হয় কেন? | Bitter Coffee Fix"
        assert post.youtube.description == "ঘরে বানানো কফি তেতো লাগে?\n\n#কফি #Shorts"
        assert post.youtube.tags == ("কফি তেতো হয় কেন", "bitter coffee fix", "coffee")
        assert post.first_comment == "স্বাদে কতটা তফাত পেলেন, জানান।"
        assert post.reminders == (
            "The voice must come from a paid ElevenLabs plan.",
            'Turn on the AI label (YouTube Studio: "AI use").',
        )

    def test_b119_facebook_text_keeps_bangla_blank_lines_and_hashtags_exactly(self) -> None:
        post = read_post(FULL, FACEBOOK_ONLY)
        assert post.facebook == (
            "কফি তেতো হচ্ছে? ☕\n\n✅ চুলা বন্ধ করে ১ মিনিট অপেক্ষা\n\n#কফি #CoffeeBeansBangladesh"
        )

    def test_b119_hash_and_double_hash_lines_stay_text(self) -> None:
        text = '[facebook]\ntext = "Hello\\n#কফি\\n##tag\\n#CoffeeTips #x"\n'
        assert read_post(text, FACEBOOK_ONLY).facebook == "Hello\n#কফি\n##tag\n#CoffeeTips #x"

    def test_b119_blank_lines_at_the_edges_are_dropped_and_the_inside_stays(self) -> None:
        text = '[facebook]\ntext = "\\n  \\n  a\\n\\n b  \\n\\n"\n'
        assert read_post(text, FACEBOOK_ONLY).facebook == "  a\n\n b  "


class TestEachPlatformNeedsOnlyItsOwnPart:
    def test_b119_facebook_only_ignores_a_missing_youtube_table(self) -> None:
        post = read_post(FACEBOOK, FACEBOOK_ONLY)
        assert post.facebook is not None
        assert post.youtube is None

    def test_b119_facebook_only_ignores_a_youtube_part_that_is_too_long(self) -> None:
        text = FACEBOOK + youtube_with(title="x" * (TITLE_LIMIT + 1))
        assert read_post(text, FACEBOOK_ONLY).youtube is None

    def test_b119_youtube_only_ignores_a_missing_or_empty_facebook_table(self) -> None:
        assert read_post(YOUTUBE, YOUTUBE_ONLY).facebook is None
        text = '[facebook]\ntext = ""\n' + YOUTUBE
        assert read_post(text, YOUTUBE_ONLY).facebook is None

    def test_b119_a_facebook_export_does_not_fail_on_a_wrong_youtube_value(self) -> None:
        text = FACEBOOK + "[youtube]\ntitle = 5\n"
        assert read_post(text, FACEBOOK_ONLY).facebook is not None


class TestMissingAndEmptyParts:
    def test_b119_missing_facebook_table(self) -> None:
        (problem,) = problems_of(YOUTUBE, FACEBOOK_ONLY)
        assert "[facebook] is missing" in problem
        assert "add it" in problem

    def test_b119_missing_facebook_text(self) -> None:
        (problem,) = problems_of("[facebook]\n", FACEBOOK_ONLY)
        assert "facebook.text is missing" in problem

    @pytest.mark.parametrize("value", ['""', '"  \\n \\n"'])
    def test_b119_empty_facebook_text(self, value: str) -> None:
        (problem,) = problems_of(f"[facebook]\ntext = {value}\n", FACEBOOK_ONLY)
        assert "facebook.text is empty" in problem

    def test_b119_missing_youtube_table(self) -> None:
        (problem,) = problems_of(FACEBOOK, YOUTUBE_ONLY)
        assert "[youtube] is missing" in problem

    @pytest.mark.parametrize("name", ["title", "description", "tags"])
    def test_b119_each_youtube_field_missing(self, name: str) -> None:
        text = "\n".join(
            line for line in youtube_with().splitlines() if not line.startswith(f"{name} =")
        )
        (problem,) = problems_of(text, YOUTUBE_ONLY)
        assert f"youtube.{name} is missing" in problem

    @pytest.mark.parametrize("name", ["title", "description"])
    def test_b119_each_youtube_text_empty(self, name: str) -> None:
        fields = {"title": "T", "description": "D"}
        fields[name] = " \n"
        text = youtube_with(fields["title"], fields["description"])
        (problem,) = problems_of(text, YOUTUBE_ONLY)
        assert f"youtube.{name} is empty" in problem

    def test_b119_a_tag_with_a_comma_is_refused(self) -> None:
        text = "[youtube]\ntitle = 'T'\ndescription = 'D'\ntags = ['a, b']\n"
        (problem,) = problems_of(text, YOUTUBE_ONLY)
        assert "a tag has a comma" in problem

    def test_b119_an_empty_tag_list_is_empty(self) -> None:
        (problem,) = problems_of(
            "[youtube]\ntitle = 'T'\ndescription = 'D'\ntags = []\n", YOUTUBE_ONLY
        )
        assert "youtube.tags is empty" in problem

    def test_b119_first_comment_and_reminders_are_optional(self) -> None:
        post = read_post(FACEBOOK, FACEBOOK_ONLY)
        assert post.first_comment is None
        assert post.reminders == ()

    def test_b119_an_empty_first_comment_and_empty_reminders_mean_nothing(self) -> None:
        text = 'reminders = ["", "  "]\nfirst_comment = " \\n"\n' + FACEBOOK
        post = read_post(text, FACEBOOK_ONLY)
        assert post.first_comment is None
        assert post.reminders == ()

    def test_b119_a_part_written_twice_is_broken_toml(self) -> None:
        (problem,) = problems_of(FACEBOOK + FACEBOOK, FACEBOOK_ONLY)
        assert "not valid TOML" in problem


class TestStrictNames:
    def test_b128_an_unknown_top_level_name_is_named(self) -> None:
        (problem,) = problems_of('remindres = ["a"]\n' + FACEBOOK, FACEBOOK_ONLY)
        assert '"remindres" is not a known name' in problem
        assert "reminders" in problem

    def test_b128_a_misspelled_table_is_named_even_when_not_asked_for(self) -> None:
        (problem,) = problems_of(FACEBOOK + '[youtub]\ntitle = "x"\n', FACEBOOK_ONLY)
        assert '"youtub" is not a known name' in problem

    def test_b128_an_unknown_name_in_a_table_is_named_with_its_table(self) -> None:
        (problem,) = problems_of('[facebook]\ntext = "a"\ntitle = "b"\n', FACEBOOK_ONLY)
        assert '"facebook.title" is not a known name' in problem

    def test_b128_a_misspelled_youtube_field_is_named_and_the_real_one_is_missing(self) -> None:
        text = youtube_with().replace("tags", "tag")
        problems = problems_of(text, YOUTUBE_ONLY)
        assert any('"youtube.tag" is not a known name' in problem for problem in problems)
        assert any("youtube.tags is missing" in problem for problem in problems)


class TestWrongTypes:
    def test_b128_tags_as_one_text_says_a_list_is_expected(self) -> None:
        text = "[youtube]\ntitle = 'T'\ndescription = 'D'\ntags = 'a, b'\n"
        (problem,) = problems_of(text, YOUTUBE_ONLY)
        assert "youtube.tags must be a list of texts" in problem

    def test_b128_a_list_with_a_number_inside_is_wrong(self) -> None:
        text = "[youtube]\ntitle = 'T'\ndescription = 'D'\ntags = ['a', 3]\n"
        (problem,) = problems_of(text, YOUTUBE_ONLY)
        assert "youtube.tags must be a list of texts" in problem

    @pytest.mark.parametrize("name", ["title", "description"])
    def test_b128_a_number_for_a_youtube_text_says_a_text_is_expected(self, name: str) -> None:
        fields = {"title": "'T'", "description": "'D'"}
        fields[name] = "7"
        text = (
            f"[youtube]\ntitle = {fields['title']}\ndescription = {fields['description']}\n"
            "tags = ['a']\n"
        )
        (problem,) = problems_of(text, YOUTUBE_ONLY)
        assert f"youtube.{name} must be a text in quotes" in problem

    def test_b128_facebook_text_must_be_a_text(self) -> None:
        (problem,) = problems_of("[facebook]\ntext = ['a']\n", FACEBOOK_ONLY)
        assert "facebook.text must be a text in quotes" in problem

    def test_b128_a_table_that_is_not_a_table(self) -> None:
        (problem,) = problems_of('facebook = "text"\n', FACEBOOK_ONLY)
        assert "facebook must be a table" in problem

    def test_b128_reminders_must_be_a_list_and_first_comment_a_text(self) -> None:
        problems = problems_of('reminders = "a"\nfirst_comment = 4\n' + FACEBOOK, FACEBOOK_ONLY)
        assert any("reminders must be a list of texts" in problem for problem in problems)
        assert any("first_comment must be a text" in problem for problem in problems)


class TestBrokenToml:
    def test_b128_broken_toml_is_named_with_its_line(self) -> None:
        text = '[facebook]\ntext = "fine"\n\ntitle = oops\n'
        (problem,) = problems_of(text, FACEBOOK_ONLY)
        assert "not valid TOML" in problem
        assert "line 4" in problem


class TestEveryProblemInOneGo:
    def test_b119_all_problems_come_together_each_saying_what_to_change(self) -> None:
        text = "[youtube]\ntitle = 'a <b>'\ntags = ['x', '']\n"
        problems = problems_of(text, BOTH)
        assert len(problems) == 4
        joined = "\n".join(problems)
        assert "[facebook] is missing" in joined
        assert "youtube.title has <" in joined
        assert "youtube.description is missing" in joined
        assert "youtube.tags has an empty tag" in joined
        assert all(":" in problem for problem in problems)


class TestYoutubeLimits:
    def test_b119_title_at_the_edge_passes_and_one_over_fails(self) -> None:
        ok = read_post(youtube_with(title="ক" * TITLE_LIMIT), YOUTUBE_ONLY)
        assert ok.youtube is not None
        (problem,) = problems_of(youtube_with(title="ক" * (TITLE_LIMIT + 1)), YOUTUBE_ONLY)
        assert "youtube.title has 101 characters" in problem
        assert "cut at least 1" in problem

    def test_b119_description_at_the_edge_passes_and_one_over_fails(self) -> None:
        ok = read_post(youtube_with(description="ক" * DESCRIPTION_LIMIT), YOUTUBE_ONLY)
        assert ok.youtube is not None
        text = youtube_with(description="ক" * (DESCRIPTION_LIMIT + 1))
        (problem,) = problems_of(text, YOUTUBE_ONLY)
        assert "youtube.description has 5001 characters" in problem

    def test_b119_tags_at_the_edge_pass_and_one_over_fails(self) -> None:
        tags = ("a" * 99,) * 4 + ("a" * 100,)
        assert tags_size(tags) == TAGS_LIMIT
        ok = read_post(youtube_with(tags=tags), YOUTUBE_ONLY)
        assert ok.youtube is not None
        over = ("a" * 99,) * 4 + ("a" * 101,)
        (problem,) = problems_of(youtube_with(tags=over), YOUTUBE_ONLY)
        assert "youtube.tags count 501 characters" in problem

    def test_b119_a_tag_with_a_space_counts_two_more_and_each_comma_one(self) -> None:
        assert tags_size(("ab cd",)) == 7
        assert tags_size(("ab", "cd")) == 5
        assert tags_size(("ab cd", "x")) == 7 + 1 + 1

    def test_b119_a_space_pushes_the_tags_over_the_limit(self) -> None:
        tags = ("a" * 99,) * 4 + ("a" * 49 + " " + "a" * 49,)
        assert tags_size(tags) == TAGS_LIMIT + 1
        assert problems_of(youtube_with(tags=tags), YOUTUBE_ONLY)

    def test_b119_spaces_around_a_tag_are_trimmed(self) -> None:
        post = read_post(youtube_with(tags=(" a ", "b c ")), YOUTUBE_ONLY)
        assert post.youtube is not None
        assert post.youtube.tags == ("a", "b c")

    @pytest.mark.parametrize("tags", [("a", ""), ("", "a"), ("a", " ", "b")])
    def test_b119_an_empty_tag_is_a_problem(self, tags: tuple[str, ...]) -> None:
        (problem,) = problems_of(youtube_with(tags=tags), YOUTUBE_ONLY)
        assert "empty tag" in problem

    @pytest.mark.parametrize("mark", ["<", ">"])
    def test_b119_no_angle_bracket_in_title_or_description(self, mark: str) -> None:
        problems = problems_of(youtube_with(title=f"a{mark}", description=f"b{mark}"), YOUTUBE_ONLY)
        assert len(problems) == 2
        assert "remove" in problems[0]

    def test_b119_angle_brackets_are_fine_in_facebook_text_and_comment(self) -> None:
        text = 'first_comment = "> yes"\n[facebook]\ntext = "a < b"\n'
        post = read_post(text, FACEBOOK_ONLY)
        assert post.facebook == "a < b"
        assert post.first_comment == "> yes"

    def test_b119_a_title_over_two_lines_is_a_problem(self) -> None:
        (problem,) = problems_of(youtube_with(title="a\nb"), YOUTUBE_ONLY)
        assert "one line" in problem


class TestCheckPostText:
    """`reel check` reads every table that is written, whole (B128)."""

    def test_b128_a_whole_good_file_passes(self) -> None:
        check_post_text(FULL)

    def test_b128_a_file_with_no_tables_passes(self) -> None:
        check_post_text(TOP)

    def test_b128_a_missing_table_is_no_fault(self) -> None:
        check_post_text(FACEBOOK)
        check_post_text(YOUTUBE)

    def test_b128_a_table_that_is_there_is_checked_whole(self) -> None:
        with pytest.raises(BriefWrongError) as caught:
            check_post_text(FACEBOOK + "[youtube]\ntitle = 'T'\n")
        assert len(caught.value.problems) == 2

    def test_b128_broken_toml_and_unknown_names_are_named(self) -> None:
        with pytest.raises(BriefWrongError) as caught:
            check_post_text("a = = 1\n")
        assert "line 1" in caught.value.problems[0]
        with pytest.raises(BriefWrongError) as unknown:
            check_post_text('tags = ["a"]\n')
        assert '"tags" is not a known name' in unknown.value.problems[0]
