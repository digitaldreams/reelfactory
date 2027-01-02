"""The profile: everything one page decides, so the engine itself decides nothing creative.

A profile is its settings (from `settings.toml`) plus the prompt files and the studio guide.
Settings are strict: an unknown or misspelled setting is an error, like an unknown brief field.
"""

from enum import StrEnum
from pathlib import PurePosixPath
from typing import Literal, Self, cast

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from reelfactory.domain.colour import Colour
from reelfactory.domain.effects import EffectsLook
from reelfactory.domain.media import FinishTargets
from reelfactory.domain.picture_questions import PictureQuestion
from reelfactory.domain.post import Destination
from reelfactory.domain.timeline import CameraMove, JourneyLook, SheetLook, TextLook

# Fixed names inside a profile folder (README decision 30). A missing one is an error.
SETTINGS_FILE = "settings.toml"
PICTURE_STYLE_FILE = "prompts/picture-style.md"
PICTURE_CHECK_FILE = "prompts/picture-check.md"
PICTURE_RANK_FILE = "prompts/picture-rank.md"
PICTURE_CHANGE_FILE = "prompts/picture-change.md"
VIDEO_CHECK_FILE = "prompts/video-check.md"
REVIEW_FILE = "prompts/review.md"
GUIDE_FILE = "guide.md"
TEXT_FILES = (
    PICTURE_STYLE_FILE,
    PICTURE_CHECK_FILE,
    PICTURE_RANK_FILE,
    PICTURE_CHANGE_FILE,
    VIDEO_CHECK_FILE,
    REVIEW_FILE,
    GUIDE_FILE,
)
PROFILE_FILES = (SETTINGS_FILE, *TEXT_FILES)
CHANGE_PLACE = "{change}"  # where `picture-change.md` wants the text of the brief's Change

type OptionValue = str | int | float | bool | list[str | int | float | bool]


class ToolPort(StrEnum):
    """The ports whose adapter the profile chooses (README decision 29).

    Project files, job store and clock are fixed in the wiring, so they are not here.
    """

    IMAGE_GENERATOR = "image_generator"
    PICTURE_CHANGER = "picture_changer"
    VISION_MODEL = "vision_model"
    ART_REVIEWER = "art_reviewer"
    TEXT_NORMALIZER = "text_normalizer"
    SPEECH_SYNTHESIZER = "speech_synthesizer"
    ALIGNER = "aligner"
    MOTION_GENERATOR = "motion_generator"
    RENDERER = "renderer"
    VIDEO_FINISHER = "video_finisher"
    NOTIFIER = "notifier"


# A page may leave these out. Without a picture changer its briefs may not have a Change (134).
OPTIONAL_PORTS = frozenset({ToolPort.PICTURE_CHANGER})


def _is_plain_value(value: object) -> bool:
    """True for what `OptionValue` allows; keep the two in step."""
    if isinstance(value, list):
        items = cast("list[object]", value)
        return all(isinstance(item, str | int | float | bool) for item in items)
    return isinstance(value, str | int | float | bool)


class _Setting(BaseModel):
    """Base of every settings table: frozen, and no unknown key is accepted."""

    model_config = ConfigDict(frozen=True, extra="forbid")


class VideoSettings(_Setting):
    """The size of the finished video in pixels, and its frames per second."""

    width: int = Field(gt=0, strict=True)
    height: int = Field(gt=0, strict=True)
    fps: int = Field(gt=0, strict=True)


class CameraSettings(_Setting):
    """The camera moves by name. A scene's `Camera` names one; left out, the default is used."""

    default: str = Field(min_length=1)
    moves: dict[str, CameraMove] = Field(min_length=1)

    @model_validator(mode="after")
    def _default_is_one_of_the_moves(self) -> Self:
        if self.default not in self.moves:
            known = ", ".join(self.moves)
            raise ValueError(f"the default move '{self.default}' is not one of the moves: {known}")
        return self

    def still_move_name(self) -> str | None:
        """The name of a move that holds still, or None when the profile has none.

        The engine does not fix a move's name: any move that neither zooms nor slides counts as
        still.
        A moving scene (a clip) gets this move instead of its camera move (README 87).
        """
        for name, move in self.moves.items():
            if move.is_still:
                return name
        return None


class TimingSettings(_Setting):
    """Seconds the renderer needs.

    - `dissolve_seconds`: the length of a dissolve into a scene
    - `text_fade_out_seconds`: a label fades out this long at the end of its scene
    - `title_seconds`: how long the title shows at the start
    - `scene_tail_seconds`: a breath of silence after a scene's last word
    """

    dissolve_seconds: float = Field(gt=0, strict=True)
    text_fade_out_seconds: float = Field(ge=0, strict=True)
    title_seconds: float = Field(gt=0, strict=True)
    scene_tail_seconds: float = Field(ge=0, strict=True)


class TextSettings(TextLook):
    """The `[text]` table: the look of the text (see `TextLook`) plus `font`.

    `font` is an asset name (one font for title and labels), found like any asset.
    """

    font: str = Field(min_length=1, strict=True)


class SoundSettings(_Setting):
    """The sound effects. There is no music.

    - `effects_level`: how loud they are, from 0 (silent) to 1 (full)
    - `fade_out_seconds`: a sound still playing when its scene ends fades out this long before it
    """

    effects_level: float = Field(ge=0, le=1, strict=True)
    fade_out_seconds: float = Field(default=0.3, ge=0, strict=True)


class VoiceScriptSettings(_Setting):
    """What `reel script` puts between two lines, so a voice website pauses there (README 122).

    It is not an option of the voice adapter: those count in "made from", so changing one would
    respeak every line.
    """

    line_break: str = Field(default="\n\n", min_length=1, strict=True)


class ExportSettings(_Setting):
    """Where a page's reels go when `reel export` puts them on a platform (README 150).

    - `ai_label`: tell both platforms the video holds AI-made media
    - `made_for_kids`: YouTube's "made for kids" answer
    - `youtube_channel_id`, `facebook_page_id`: the only channel or Page this page may post to;
      empty until the owner has run `reel connect`, and an export then stops
    - `youtube_playlist_id`: the playlist `reel sync` reads to find the page's videos (the part
      after `list=` in the playlist's link); empty means the sync says what to add
    - `youtube_category`: YouTube's category number, for example 27 is Education
    """

    ai_label: bool = Field(strict=True)
    made_for_kids: bool = Field(strict=True)
    youtube_channel_id: str = Field(default="", strict=True)
    youtube_playlist_id: str = Field(default="", strict=True)
    youtube_category: int = Field(ge=1, strict=True)
    facebook_page_id: str = Field(default="", strict=True)

    def channel_id_for(self, destination: Destination) -> str:
        """The id the page names for a platform; empty when the owner has not connected yet."""
        if destination is Destination.YOUTUBE:
            return self.youtube_channel_id.strip()
        return self.facebook_page_id.strip()


class ThumbnailNumberSettings(_Setting):
    """The `[thumbnail_number]` table: the reel's number on the thumbnail (README 154).

    The number sits on a pill at the top right, in the page's `[text]` label font, colours and
    padding. A page without the table gets no number.

    - `size`: the size of the number's text
    - `from_right`, `from_top`: the space between the pill and the frame's right and top edge
    All three are whole pixels of the finished frame.
    """

    size: int = Field(gt=0, strict=True)
    from_right: int = Field(ge=0, strict=True)
    from_top: int = Field(ge=0, strict=True)


class VoiceTakeSettings(_Setting):
    """The page's voice is one supplied sound file, cut into lines (README 123).

    - `file`: where the take is, from the video's folder
    - `quiet_level`: sound below this (0 to 1, full scale) is quiet
    - `shortest_break_seconds`: a quiet stretch at least this long may be the break between lines
    - `length_tolerance`: how far a line's talking time may be from what its text suggests, as a
      share: 0.3 is 30% shorter or longer
    - `kept_quiet_seconds`: how much of the quiet stays before and after each line
    - `shortest_stop_seconds`: a quiet stretch at least this long is a stop of the voice; a fast
      take is cut by matching its stops to the script's punctuation (README 127)
    - `most_misfit`: how far such a match may be from the script, as a share of all the talk
    - `when_missing`: "stop" the run when there is no take, or "speak" the lines with the page's
      own voice after a warning (README 143)
    """

    file: str = Field(min_length=1, strict=True)
    quiet_level: float = Field(gt=0, lt=1, strict=True)
    shortest_break_seconds: float = Field(gt=0, strict=True)
    length_tolerance: float = Field(gt=0, lt=1, strict=True)
    kept_quiet_seconds: float = Field(ge=0, strict=True)
    shortest_stop_seconds: float = Field(default=0.1, gt=0, strict=True)
    most_misfit: float = Field(default=0.12, gt=0, lt=1, strict=True)
    when_missing: Literal["stop", "speak"] = "stop"

    @field_validator("file")
    @classmethod
    def _stays_in_the_video_folder(cls, file: str) -> str:
        path = PurePosixPath(file)
        if path.is_absolute() or ".." in path.parts:
            raise ValueError("the voice take must be inside the video's folder")
        return file


class EndCardSettings(_Setting):
    """The closing picture: an asset name, looked up like any asset, and how long it shows."""

    file: str = Field(min_length=1)
    seconds: float = Field(gt=0, strict=True)


class FactsSettings(_Setting):
    """Whether this page needs a source for every fact (a fiction page says no)."""

    required: bool = Field(strict=True)


class WaitingSettings(_Setting):
    """How the manager waits and retries after a temporary error (B93)."""

    retries: int = Field(ge=0, strict=True)  # how many temporary errors it waits out
    extra_minutes: float = Field(ge=0, strict=True)  # added to the time a usage limit names
    default_minutes: float = Field(gt=0, strict=True)  # the wait when the error names no time
    give_up_after_hours: float = Field(gt=0, strict=True)  # the longest the run may be waiting


class PicturesSettings(_Setting):
    """How the pictures are painted and chosen.

    - `options`: how many options a description gets before the station settles (README 80)
    - `rank_hook`: the hook (scene 1) gets every option and the vision model ranks the passing
      ones (B12). When false, the hook stops at its first pass like any other scene (README 115)
    - `paper_colour`: the colour of bare paper in this page's paintings; a painting with paper
      showing at an edge does not pass (README 116). Left out: the edges are not looked at.
      On a page with a `style`, the style's own paper colour is used instead
    - `style`: the picture style a brief gets when it names none (README 119). Left out: the
      page keeps its whole look in `prompts/picture-style.md`, and its briefs may not name one
    - `when_painter_changes`: "repaint" (the default) paints a finished picture again when the
      page's painter or its options change; "keep" leaves finished pictures as they are and
      only new or changed work gets the new painter (README 147). The painter's `width` and
      `height` are among its options, so with "keep" old pictures stay at their old size
      Trap: records keep the name of the painter that made them, so once a page has changed its
      painter under "keep", the line must stay; without it every earlier picture is painted again
    """

    options: int = Field(ge=1, strict=True)
    rank_hook: bool = Field(default=True, strict=True)
    paper_colour: Colour | None = None
    style: str | None = Field(default=None, min_length=1, strict=True)
    when_painter_changes: Literal["repaint", "keep"] = "repaint"


class MotionSettings(_Setting):
    """Words that keep a scene from moving: a motion tool draws people badly (README 90)."""

    people_words: list[str] = Field(strict=True)

    @field_validator("people_words")
    @classmethod
    def _no_blank_word(cls, words: list[str]) -> list[str]:
        """A blank word would match every description, so it is a profile error."""
        if any(not word.strip() for word in words):
            raise ValueError("a people word may not be empty or blank")
        return words


class ReviewSettings(_Setting):
    """The `[review]` table: the reference the art review compares with, and its bar (README 100).

    - `reference`: the asset name of a finished video the owner approved
    - `sheet_seconds`: the seconds between two frames on a frame sheet
    - `ready_overall`: the overall score the video needs
    - `ready_min_part`: the lowest score any one part may have
    - `parts`: each part's name and what it means; the prompt lists them, the answer scores them
    """

    reference: str = Field(min_length=1)
    sheet_seconds: float = Field(gt=0, strict=True)
    ready_overall: float = Field(ge=1, le=10, strict=True)
    ready_min_part: float = Field(ge=1, le=10, strict=True)
    parts: dict[str, str] = Field(min_length=1)


class CheckSettings(_Setting):
    """One named check: switched on or off, with optional limits and, for one check, words."""

    on: bool = Field(default=True, strict=True)
    min: float | None = Field(default=None, strict=True)
    max: float | None = Field(default=None, strict=True)
    words: list[str] = Field(default_factory=list, strict=True)


class AdapterSettings(_Setting):
    """Which adapter fills a tool port, and that adapter's own options."""

    use: str = Field(min_length=1)
    options: dict[str, OptionValue] = Field(default_factory=dict)

    @field_validator("options", mode="before")
    @classmethod
    def _options_are_plain_values(cls, options: object) -> object:
        """Say it in one plain line when an option is a table or anything else not allowed."""
        if not isinstance(options, dict):
            return options  # Pydantic reports that it is not a table
        table = cast("dict[str, object]", options)
        for key, value in table.items():
            if not _is_plain_value(value):
                raise ValueError(f"'{key}' must be text, a number, true/false or a list of them")
        return table


class ProfileSettings(_Setting):
    """Everything in `settings.toml`."""

    language: str = Field(min_length=1)
    video: VideoSettings
    camera: CameraSettings
    journey: JourneyLook | None = None  # left out: a brief of this page may not have a Traveller
    effects: EffectsLook | None = None  # left out: a brief of this page may not have an Effect
    timing: TimingSettings
    text: TextSettings
    sound: SoundSettings
    voice_script: VoiceScriptSettings = Field(default_factory=VoiceScriptSettings)
    voice_take: VoiceTakeSettings | None = None  # left out: the voice adapter speaks every line
    sheets: SheetLook
    finish: FinishTargets
    end_card: EndCardSettings | None = None  # left out: the video has no end card
    export: ExportSettings | None = None  # left out: the page cannot export
    thumbnail_number: ThumbnailNumberSettings | None = None  # left out: no number on thumbnails
    facts: FactsSettings
    waiting: WaitingSettings
    pictures: PicturesSettings
    motion: MotionSettings
    review: ReviewSettings
    checks: dict[str, CheckSettings] = Field(default_factory=dict)
    adapters: dict[ToolPort, AdapterSettings]

    @model_validator(mode="after")
    def _every_tool_port_has_an_adapter(self) -> Self:
        missing = [
            port.value
            for port in ToolPort
            if port not in self.adapters and port not in OPTIONAL_PORTS
        ]
        if missing:
            raise ValueError(f"no adapter chosen for: {', '.join(missing)}")
        return self

    @model_validator(mode="after")
    def _text_with_its_pill_and_outline_fits_the_video(self) -> Self:
        """The pill and outline sit outside `widest_line`, so a full line must still fit (98)."""
        video_width = self.video.width
        text = self.text
        too_wide = [
            f"text.widest_line {text.widest_line} plus twice text.{name} {extra} is "
            f"{text.widest_line + 2 * extra}, wider than the video width {video_width}"
            for name, extra in (
                ("label_padding", text.label_padding),
                ("title_outline_width", text.title_outline_width),
            )
            if text.widest_line + 2 * extra > video_width
        ]
        if too_wide:
            raise ValueError(
                "; ".join(too_wide) + ", so a word that fits its line would still run off the frame"
            )
        return self


class VideoCheckPrompt(BaseModel):
    """What `prompts/video-check.md` says: the judging prompt and the questions (README 94).

    The scene questions are asked of a frame near the end of each scene, once its labels are all
    on screen, the hook questions of the first frame, and the whole video questions of the
    contact sheet.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    judging_prompt: str
    scene_questions: tuple[PictureQuestion, ...]
    hook_questions: tuple[PictureQuestion, ...]
    whole_video_questions: tuple[PictureQuestion, ...]


class PictureChangePrompt(BaseModel):
    """What `prompts/picture-change.md` says (README 134): what the picture changer is asked, and
    the questions about the result. `{change}` stands for the text of the brief's `Change`."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    request: str
    questions: tuple[PictureQuestion, ...]

    def request_for(self, change: str) -> str:
        return self.request.replace(CHANGE_PLACE, change)

    def questions_for(self, change: str) -> tuple[PictureQuestion, ...]:
        return tuple(
            question.model_copy(update={"text": question.text.replace(CHANGE_PLACE, change)})
            for question in self.questions
        )


class Profile(BaseModel):
    """A loaded profile. The theme folder is always `theme/` inside the profile folder."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str = Field(min_length=1)
    settings: ProfileSettings
    picture_style: str
    can_be_filmed: bool = True  # false when the picture style is one the motion tool cannot match
    motion_look: str = ""  # the picture style's whole look, for a filmed scene
    picture_check: str  # the judging prompt: the file without its two question lists
    check_questions: tuple[PictureQuestion, ...]
    fact_questions: tuple[PictureQuestion, ...]
    picture_rank: str
    picture_change: PictureChangePrompt
    video_check: VideoCheckPrompt
    review: str
    guide: str
