"""What the storyboard and the tabs of a reel's detail page hold, as plain data (README 155).

The page's template decides nothing about a reel, so each part arrives worked out: the sentence
for an empty part and the command that fills it, whether a file is there, the seconds of a scene,
every time of day as text. A number a place did not give stays None and is shown as `-`, never 0.
A file is always an address relative to the video's folder; a supplied picture found in the
page's theme or `shared/` starts with `../../`, which works because the page sits in `videos/<id>/`.
"""

from enum import StrEnum
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from reelfactory.domain.insights import VideoState
from reelfactory.domain.job import PictureDescription, Station
from reelfactory.domain.picture_questions import QuestionKind
from reelfactory.domain.post import Destination, PostText


class _Part(BaseModel):
    """Every part of the value is frozen and knows no field it was not given."""

    model_config = ConfigDict(frozen=True, extra="forbid")


class FileRef(_Part):
    """A file the page shows: its address from the video's folder, and whether it is there.

    A file the job names and that is gone is told in words, never shown as a broken picture.
    """

    address: str = Field(min_length=1)
    is_there: bool


class EmptyNote(_Part):
    """The one sentence of a part that has nothing: why, and the command that fills it."""

    sentence: str = Field(min_length=1)
    command: str | None = None


class FlagView(_Part):
    """A weak result, for the page. `scene_number` is None when it belongs to the whole video."""

    station: Station
    scene_number: int | None = None
    what: str
    reasons: tuple[str, ...] = ()


class FixView(_Part):
    """One fix the art review asks for: where it is, what is wrong and what to do.

    `scene_number` is None when the reviewer named no scene.
    """

    where: str
    scene_number: int | None = None
    problem: str
    fix: str


# --- the storyboard ---


class VoiceSource(StrEnum):
    """Where a scene's voice came from."""

    TAKE = "take"
    DRAFT = "draft"


class SceneField(_Part):
    """One line of a scene as the brief writes it: its name and its text, a cue included."""

    name: str
    text: str


class PictureState(StrEnum):
    """How a scene's picture stands; the value is the page's words for it (S2)."""

    MADE = "made"
    SUPPLIED = "supplied"
    NOT_PAINTED = "not painted yet"
    SUPPLIED_MISSING = "supplied file is missing"
    MADE_GONE = "made picture is gone"


class AnswerWord(StrEnum):
    """The answer to a picture question, as a word: `answer` None is not a "no" (README 78)."""

    GOOD = "good"
    NOT_GOOD = "not good"
    NO_ANSWER = "no answer"


class AnswerView(_Part):
    question: str
    kind: QuestionKind
    answer: AnswerWord


class OptionView(_Part):
    """One option painted for the scene. `chosen` marks the one the picture or a change uses."""

    picture: FileRef
    description: PictureDescription
    painted: bool
    passed: bool
    chosen: bool
    answers: tuple[AnswerView, ...] = ()


class ChangeView(_Part):
    """One change of a scene that changes in steps: its description, and its picture once painted.

    `picture` is None while the change is not painted yet: the page then shows the description.
    """

    number: int = Field(ge=1)
    description: str
    picture: FileRef | None


class CardPicture(_Part):
    """A card's picture part, worked out from the scene and the last build.

    `file` is the picture of a state that has one, and for a supplied picture that is missing the
    file that is expected (`SUPPLIED_MISSING`); it is None only for `NOT_PAINTED`.
    `prompt` and `backup` are the scene's descriptions. The page shows them up front when the
    picture is not painted or gone, and folded away when it is made. A supplied scene has no prompt.
    `options` are every option painted, for the folded part.
    """

    state: PictureState
    file: FileRef | None
    prompt: str | None = None
    backup: str | None = None
    changes: tuple[ChangeView, ...] = ()
    options: tuple[OptionView, ...] = ()


class CardVoice(_Part):
    """A scene's voice: its file, and its spoken seconds.

    `source` says real take or draft only on a page with `[voice_take]` (D6); on any other page
    "draft" would be a false word, so it is None.
    """

    file: FileRef
    source: VoiceSource | None
    seconds: float | None


class StoryCard(_Part):
    """One scene on the storyboard. `start` and `seconds` are None when no times can be told.

    `spoken_text` is None unless the voice says something other than the line (D22); `voice` is
    None while the scene has no voice. `fields` are the scene's other fields, as the brief writes
    them, without the line, the pictures and the changes, which have their own parts.
    """

    number: int = Field(ge=1)
    picture: CardPicture
    line: str
    spoken_text: str | None = None
    fields: tuple[SceneField, ...] = ()
    voice: CardVoice | None = None
    start: float | None = None
    seconds: float | None = None
    flags: tuple[FlagView, ...] = ()
    fixes: tuple[FixView, ...] = ()


class Storyboard(_Part):
    """The cards, the build's video for the player, and whether a click can jump to a scene.

    A jump needs the times of every scene and the video file of the recorded build (D13).
    The top part (S4): `take` is the page's voice take file (None without `[voice_take]`);
    `pictures_note` and `voice_note` are said once for the whole tab, and are None when some
    picture, or some voice, is made. `note` says when the cards are not from `brief.md` of now (S3).
    """

    cards: tuple[StoryCard, ...]
    video: FileRef | None
    can_jump: bool
    take: FileRef | None = None
    pictures_note: EmptyNote | None = None
    voice_note: EmptyNote | None = None
    note: str | None = None
    empty: EmptyNote | None = None


# --- the Overview's list ---


class TabName(StrEnum):
    """The tabs a link can go to; the page turns one into `#tab-<name>`."""

    OVERVIEW = "overview"
    STORYBOARD = "storyboard"
    SCRIPT = "script"
    VIDEO = "video"
    REVIEW = "review"
    POST = "post"


class LookAtKind(StrEnum):
    WARNING = "warning"
    FLAG = "flag"
    FIX = "fix"


class LookAtItem(_Part):
    """One thing to look at. It links to a scene's card, or to a tab when it is about the video.

    Exactly one of `scene_number` and `tab` is set (D23). `source` says who found it: the check
    of a warning, the station of a flag, or where a fix is.
    """

    kind: LookAtKind
    source: str
    message: str
    reasons: tuple[str, ...] = ()
    scene_number: int | None = Field(default=None, ge=1)
    tab: TabName | None = None

    @model_validator(mode="after")
    def _links_to_one_place(self) -> Self:
        if (self.scene_number is None) == (self.tab is None):
            raise ValueError("a thing to look at links to a scene or to a tab, never both")
        return self


class OverviewTab(_Part):
    """The list of everything to look at; `empty` says so when there is nothing (S6)."""

    items: tuple[LookAtItem, ...]
    empty: EmptyNote | None = None


# --- the Script tab ---


class ScriptLine(_Part):
    number: int = Field(ge=1)
    text: str


class FactRow(_Part):
    claim: str
    source: str
    sure: str


class WarningView(_Part):
    """A warning of the last build. `scene_number` is None when it is about the whole video."""

    scene_number: int | None = None
    message: str


class ScriptTab(_Part):
    """The brief shown (D4): all the lines one after the other (S7).

    `note` says when it is not the copy the last build used.
    """

    title: str
    profile: str
    style: str | None
    lines: tuple[ScriptLine, ...]
    facts: tuple[FactRow, ...]
    warnings: tuple[WarningView, ...]
    note: str | None = None
    empty: EmptyNote | None = None


# --- the Video tab ---


class VideoTab(_Part):
    """The recorded build: its video, its number, its sheets, and the flags of Render and Check."""

    video: FileRef | None
    build_number: int | None
    look_sheet: FileRef | None
    check_sheet: FileRef | None
    preview: FileRef | None
    flags: tuple[FlagView, ...] = ()
    empty: EmptyNote | None = None


# --- the Review tab ---


class PartScore(_Part):
    name: str
    score: float


class ReviewTab(_Part):
    """The art review. `ready` is None when it cannot be told; `verdict` says it calmly."""

    overall: float | None
    parts: tuple[PartScore, ...] = ()
    best: str = ""
    fixes: tuple[FixView, ...] = ()
    ready: bool | None = None
    verdict: str | None = None
    sheet: FileRef | None = None
    text: FileRef | None = None
    flags: tuple[FlagView, ...] = ()
    empty: EmptyNote | None = None


# --- the Post tab ---


class SendView(_Part):
    """A line of `exports.json`. Times are text in this Mac's time.

    A video found on the channel has no build and no `sent_at`; it has `found_at` (B145).
    """

    place: Destination
    build: str | None
    is_current_build: bool
    sent_at: str | None
    found_at: str | None
    scheduled_for: str | None
    video_id: str
    link: str


class InsightView(_Part):
    """The newest entry of `insights.json` for one place and video; a missing number is None."""

    place: Destination
    video_id: str
    day: str
    read_at: str
    state: VideoState
    views: int | None
    average_watch_seconds: float | None
    likes: int | None
    comments: int | None
    shares: int | None
    new_followers: int | None


class PostTab(_Part):
    """The post text, the sends of every build, the numbers kept, each with its own note.

    `empty` is set when the page does not export at all; then no other part is filled.
    A note is None when its part has something to show.
    """

    post: PostText | None
    post_note: EmptyNote | None = None
    sends: tuple[SendView, ...] = ()
    sends_note: EmptyNote | None = None
    insights: tuple[InsightView, ...] = ()
    insights_note: EmptyNote | None = None
    empty: EmptyNote | None = None
