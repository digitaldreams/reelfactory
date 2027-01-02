"""What the top of a reel's detail page says, as plain data (README 155, B138).

The page's template decides nothing about a reel: every state, count, sentence, next step and
time arrives here already worked out. The sentences are the engine's own words, in English; the
reel's own text (its title) is carried as it is.
"""

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from reelfactory.domain.reel_detail_tabs import (
    OverviewTab,
    PostTab,
    ReviewTab,
    ScriptTab,
    Storyboard,
    VideoTab,
)


class StepName(StrEnum):
    """The steps of the line on the page, in order."""

    SCRIPT = "script"
    PICTURES = "pictures"
    VOICE = "voice"
    VIDEO = "video"
    REVIEW = "review"
    POST = "post"
    SENT = "sent"


class StepKind(StrEnum):
    """How a step stands. The page shows each as a mark and a word, never colour alone."""

    DONE = "done"
    DONE_WITH_FLAGS = "done with flags"
    NOT_RUN = "not run yet"
    NOT_NEEDED = "not needed"
    OUT_OF_DATE = "out of date"


class StepState(BaseModel):
    """One step and its state. `count` is the warnings (Script) or the flags (the others)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    step: StepName
    kind: StepKind
    count: int = Field(default=0, ge=0)


class VoiceLabel(StrEnum):
    """Which voice a reel has, when the page has a voice take."""

    REAL_TAKE = "real take"
    DRAFT = "DRAFT VOICE (never post)"


class NextStep(BaseModel):
    """What to do next: a sentence and, when there is one, the command to copy."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    sentence: str = Field(min_length=1)
    command: str | None = None


class ReelDetail(BaseModel):
    """The top of the page, and the problems each tab must tell about a file it could not read.

    `written_at` is `YYYY-MM-DD HH:MM` in this Mac's time (D14).
    `language` is the page's language from its `settings.toml`, or None when the profile cannot be
    read (D20): the page marks the reel's own text with it, and the engine's words stay English.
    `voice` is None when the page has no voice take, or no scene has a voice yet.
    `script_problems` are those of `brief.md`, `profile_problems` those of the page's profile,
    and `post_problems` those of `post.toml`, `exports.json` and `insights.json`.
    The storyboard and the tabs are worked out the same way: the template only shows them.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    video_id: str = Field(min_length=1)
    title: str
    language: str | None
    voice: VoiceLabel | None
    steps: tuple[StepState, ...]
    where: str = Field(min_length=1)
    next_step: NextStep
    written_at: str = Field(min_length=1)
    script_problems: tuple[str, ...] = ()
    profile_problems: tuple[str, ...] = ()
    post_problems: tuple[str, ...] = ()
    overview: OverviewTab
    storyboard: Storyboard
    script: ScriptTab
    video_tab: VideoTab
    review: ReviewTab
    post: PostTab
