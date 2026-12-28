"""Tests for reading a `post.md` from text (B119)."""

import pytest

from reelfactory.application.post_reader import (
    DESCRIPTION_LIMIT,
    TAGS_LIMIT,
    TITLE_LIMIT,
    read_post,
    tags_size,
)
from reelfactory.domain.errors import BriefWrongError
from reelfactory.domain.post import Destination

BOTH = (Destination.FACEBOOK, Destination.YOUTUBE)
FACEBOOK_ONLY = (Destination.FACEBOOK,)
YOUTUBE_ONLY = (Destination.YOUTUBE,)

REMINDERS = """# Post text: 01-bitter-coffee

Before posting:
- The voice must come from a paid ElevenLabs plan.
- Turn on the AI label (YouTube Studio: "AI use").
"""
FACEBOOK = """## Facebook Reel

কফি তেতো হচ্ছে? ☕

✅ চুলা বন্ধ করে ১ মিনিট অপেক্ষা

#কফি #CoffeeBeansBangladesh
"""
YOUTUBE = """## YouTube Short

**Title**

কফি তেতো হয় কেন? | Bitter Coffee Fix

**Description**

ঘরে বানানো কফি তেতো লাগে?

#কফি #Shorts

**Tags**

কফি তেতো হয় কেন, bitter coffee fix, coffee
"""
COMMENT = """## First comment (pin it, both places)

স্বাদে কতটা তফাত পেলেন, জানান।
"""
FULL = REMINDERS + "\n" + FACEBOOK + "\n" + YOUTUBE + "\n" + COMMENT


def youtube_with(title: str = "T", description: str = "D", tags: str = "a") -> str:
    return (
        f"## YouTube Short\n\n**Title**\n\n{title}\n\n**Description**\n\n{description}\n\n"
        f"**Tags**\n\n{tags}\n"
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

    def test_b119_a_hashtag_line_is_not_a_heading(self) -> None:
        text = "## Facebook Reel\n\nHello\n#কফি\n##tag\n#CoffeeTips #x\n"
        assert read_post(text, FACEBOOK_ONLY).facebook == "Hello\n#কফি\n##tag\n#CoffeeTips #x"

    def test_b119_the_real_shape_with_a_title_line_and_no_blank_line_after_headings(self) -> None:
        post = read_post(REMINDERS + FACEBOOK + youtube_with("a", "b", "c"), BOTH)
        assert post.youtube is not None
        assert post.youtube.title == "a"


class TestEachPlatformNeedsOnlyItsOwnPart:
    def test_b119_facebook_only_ignores_a_missing_youtube_part(self) -> None:
        post = read_post(FACEBOOK, FACEBOOK_ONLY)
        assert post.facebook is not None
        assert post.youtube is None

    def test_b119_facebook_only_ignores_a_youtube_part_that_is_too_long(self) -> None:
        text = FACEBOOK + youtube_with(title="x" * (TITLE_LIMIT + 1))
        assert read_post(text, FACEBOOK_ONLY).youtube is None

    def test_b119_youtube_only_ignores_a_missing_or_empty_facebook_part(self) -> None:
        assert read_post(YOUTUBE, YOUTUBE_ONLY).facebook is None
        text = "## Facebook Reel\n\n" + YOUTUBE
        assert read_post(text, YOUTUBE_ONLY).facebook is None

    def test_b119_a_facebook_export_does_not_fail_on_a_wrong_youtube_part(self) -> None:
        text = FACEBOOK + "## YouTube Short\n\n**Title**\n"
        assert read_post(text, FACEBOOK_ONLY).facebook is not None


class TestMissingAndEmptyParts:
    def test_b119_missing_facebook_part(self) -> None:
        (problem,) = problems_of(YOUTUBE, FACEBOOK_ONLY)
        assert '"## Facebook Reel" is missing' in problem
        assert "add it" in problem

    def test_b119_empty_facebook_part(self) -> None:
        (problem,) = problems_of("## Facebook Reel\n\n\n" + YOUTUBE, FACEBOOK_ONLY)
        assert '"## Facebook Reel" is empty' in problem

    def test_b119_missing_youtube_part(self) -> None:
        (problem,) = problems_of(FACEBOOK, YOUTUBE_ONLY)
        assert '"## YouTube Short" is missing' in problem

    @pytest.mark.parametrize("name", ["Title", "Description", "Tags"])
    def test_b119_each_youtube_field_missing(self, name: str) -> None:
        text = YOUTUBE.replace(f"**{name}**", "")
        problems = problems_of(text, YOUTUBE_ONLY)
        assert any(f"**{name}**" in problem and "missing" in problem for problem in problems)

    @pytest.mark.parametrize("name", ["Title", "Description", "Tags"])
    def test_b119_each_youtube_field_empty(self, name: str) -> None:
        fields = {"Title": "T", "Description": "D", "Tags": "a"}
        fields[name] = ""
        text = youtube_with(fields["Title"], fields["Description"], fields["Tags"])
        (problem,) = problems_of(text, YOUTUBE_ONLY)
        assert f"**{name}** is empty" in problem

    def test_b119_first_comment_and_reminders_are_optional(self) -> None:
        post = read_post(FACEBOOK, FACEBOOK_ONLY)
        assert post.first_comment is None
        assert post.reminders == ()

    def test_b119_an_empty_first_comment_and_an_empty_reminder_list_mean_nothing(self) -> None:
        text = "Before posting:\n\n" + FACEBOOK + "## First comment (pin it)\n\n\n"
        post = read_post(text, FACEBOOK_ONLY)
        assert post.first_comment is None
        assert post.reminders == ()

    def test_b119_a_part_written_twice(self) -> None:
        problems = problems_of(FACEBOOK + FACEBOOK, FACEBOOK_ONLY)
        assert any("written twice" in problem for problem in problems)


class TestEveryProblemInOneGo:
    def test_b119_all_problems_come_together_each_saying_what_to_change(self) -> None:
        text = "## YouTube Short\n\n**Title**\n\na <b>\n\n**Tags**\n\n x,, y\n"
        problems = problems_of(text, BOTH)
        assert len(problems) == 4
        joined = "\n".join(problems)
        assert '"## Facebook Reel" is missing' in joined
        assert "**Title** has <" in joined
        assert "**Description** is missing" in joined
        assert "**Tags** has an empty tag" in joined
        assert all(":" in problem for problem in problems)


class TestYoutubeLimits:
    def test_b119_title_at_the_edge_passes_and_one_over_fails(self) -> None:
        ok = read_post(youtube_with(title="ক" * TITLE_LIMIT), YOUTUBE_ONLY)
        assert ok.youtube is not None
        (problem,) = problems_of(youtube_with(title="ক" * (TITLE_LIMIT + 1)), YOUTUBE_ONLY)
        assert "**Title** has 101 characters" in problem
        assert "cut at least 1" in problem

    def test_b119_description_at_the_edge_passes_and_one_over_fails(self) -> None:
        ok = read_post(youtube_with(description="ক" * DESCRIPTION_LIMIT), YOUTUBE_ONLY)
        assert ok.youtube is not None
        text = youtube_with(description="ক" * (DESCRIPTION_LIMIT + 1))
        (problem,) = problems_of(text, YOUTUBE_ONLY)
        assert "**Description** has 5001 characters" in problem

    def test_b119_tags_at_the_edge_pass_and_one_over_fails(self) -> None:
        # 5 tags of 99 letters plus 4 commas = 499; a sixth letter on one tag makes 500.
        tags = ["a" * 99] * 4 + ["a" * 100]
        assert tags_size(tuple(tags)) == TAGS_LIMIT
        ok = read_post(youtube_with(tags=",".join(tags)), YOUTUBE_ONLY)
        assert ok.youtube is not None
        over = ["a" * 99] * 4 + ["a" * 101]
        (problem,) = problems_of(youtube_with(tags=",".join(over)), YOUTUBE_ONLY)
        assert "**Tags** count 501 characters" in problem

    def test_b119_a_tag_with_a_space_counts_two_more_and_each_comma_one(self) -> None:
        assert tags_size(("ab cd",)) == 7
        assert tags_size(("ab", "cd")) == 5
        assert tags_size(("ab cd", "x")) == 7 + 1 + 1

    def test_b119_a_space_pushes_the_tags_over_the_limit(self) -> None:
        tags = ["a" * 99] * 4 + ["a" * 49 + " " + "a" * 49]  # 99*4 + 99 + 2 + 4 = 501
        assert tags_size(tuple(tags)) == TAGS_LIMIT + 1
        assert problems_of(youtube_with(tags=",".join(tags)), YOUTUBE_ONLY)

    def test_b119_spaces_around_a_tag_are_trimmed(self) -> None:
        post = read_post(youtube_with(tags=" a , b c "), YOUTUBE_ONLY)
        assert post.youtube is not None
        assert post.youtube.tags == ("a", "b c")

    @pytest.mark.parametrize("tags", ["a,,b", "a,", ",a", "a, ,b"])
    def test_b119_an_empty_tag_is_a_problem(self, tags: str) -> None:
        (problem,) = problems_of(youtube_with(tags=tags), YOUTUBE_ONLY)
        assert "empty tag" in problem

    @pytest.mark.parametrize("mark", ["<", ">"])
    def test_b119_no_angle_bracket_in_title_or_description(self, mark: str) -> None:
        problems = problems_of(youtube_with(title=f"a{mark}", description=f"b{mark}"), YOUTUBE_ONLY)
        assert len(problems) == 2
        assert "remove" in problems[0]

    def test_b119_angle_brackets_are_fine_in_facebook_text_and_comment(self) -> None:
        text = "## Facebook Reel\n\na < b\n\n## First comment\n\n> yes\n"
        post = read_post(text, FACEBOOK_ONLY)
        assert post.facebook == "a < b"
        assert post.first_comment == "> yes"

    def test_b119_a_title_over_two_lines_is_a_problem(self) -> None:
        (problem,) = problems_of(youtube_with(title="a\nb"), YOUTUBE_ONLY)
        assert "one line" in problem

    def test_b119_tags_over_two_lines_are_a_problem(self) -> None:
        (problem,) = problems_of(youtube_with(tags="a, b\nc"), YOUTUBE_ONLY)
        assert "**Tags**" in problem
        assert "one line" in problem

    def test_b119_a_youtube_field_written_twice_is_a_problem(self) -> None:
        text = YOUTUBE.replace("**Description**", "**Title**\n\nSecond\n\n**Description**")
        problems = problems_of(text, YOUTUBE_ONLY)
        assert any("**Title** is written twice" in problem for problem in problems)

    def test_b119_a_youtube_part_written_twice_is_refused_only_when_asked_for(self) -> None:
        text = FACEBOOK + YOUTUBE + YOUTUBE
        problems = problems_of(text, YOUTUBE_ONLY)
        assert any('"## YouTube Short" is written twice' in problem for problem in problems)
        assert read_post(text, FACEBOOK_ONLY).facebook is not None
