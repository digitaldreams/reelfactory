"""The project's fixed folder names and the lookup order built from them (architecture section 3).

This is the one place that knows where things live, so the profile loader's messages and
every project files adapter agree, and the order is written once.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from reelfactory.domain.errors import BriefWrongError

PROFILES_FOLDER = "profiles"
STYLES_FOLDER = "styles"  # one file per picture style, for every page (README 119)
THEME_FOLDER = "theme"
SHARED_FOLDER = "shared"
VIDEOS_FOLDER = "videos"

# Inside one video's folder `videos/<id>/`: what each station writes, by folder.
PICTURES_FOLDER = "pictures"
VOICE_FOLDER = "voice"
CLIPS_FOLDER = "clips"
SOUNDS_FOLDER = "sounds"  # sound effects are assets: `sounds/<name>.wav`
WORK_FOLDER = "work"
FRAMES_FOLDER = "frames"  # inside the work folder
CHECK_FRAMES_FOLDER = "check"  # inside the work folder: the frames the Check station looks at
REVIEW_FRAMES_FOLDER = "review"  # inside the work folder: the frames the Review station looks at
AUDIO_FILE = "audio.wav"  # inside the work folder; the mix is always a WAV file
# The frames, from second 0 at the frame rate: `frame-000001.png` is the first (README decision 66).
# The renderer writes them and the finisher reads them, so the names are fixed here, once.
FRAME_FILE_PATTERN = "frame-%06d.png"  # numbered from 1, six digits
FRAME_FILES_GLOB = "frame-*.png"  # every frame in a folder
# A clip is a folder `clips/scene-N/` of numbered frames (README 87).
CLIP_FRAME_PATTERN = "%04d.jpg"  # numbered from 0, four digits
CLIP_FRAMES_GLOB = "*.jpg"  # every frame in a clip folder
OUTPUT_FOLDER = "output"
JOB_FILE = "job.json"  # directly in the video's folder: the saved job
BRIEF_FILE = "brief.md"  # directly in the video's folder: the brief the human wrote
ERROR_LOG_FILE = "error.log"  # directly in the video's folder: the log of an unknown error
PREVIEW_FILE = "preview.png"  # directly in the video's folder: the still pictures before rendering
OLD_POST_FILE = "post.md"  # the old form: only named in a message, never read
POST_FILE = "post.toml"  # directly in the video's folder: the text that goes with the reel (B119)
THUMBNAIL_FILE = "input/thumbnail.png"  # in the video's folder: the owner's own thumbnail (B126)
EXPORTS_FILE = "exports.json"  # directly in the video's folder: where each build was sent (B122)
CHANNELS_FILE = "channels.json"  # directly in `videos/`: what the last sync read from the channels
INSIGHTS_FILE = (
    "insights.json"  # directly in the video's folder: the numbers read from the places (B131)
)
REPORT_FILE = "report.md"  # directly in the video's folder: what the human reads
DETAIL_FILE = "detail.html"  # directly in the video's folder: the page of reel detail (README 155)


def clip_folder_name(scene_number: int) -> str:
    """The clip folder of a scene, relative to the video's folder."""
    return f"{CLIPS_FOLDER}/scene-{scene_number}"


def clip_frame_file_name(number: int) -> str:
    """The file name of clip frame `number`, counting from 0: frame 0 is the still picture."""
    return CLIP_FRAME_PATTERN % number


def frame_file_name(number: int) -> str:
    """The file name of frame `number`, counting from 1: frame 1 shows second 0 of the video."""
    return FRAME_FILE_PATTERN % number


@dataclass(frozen=True)
class BriefPlace:
    """Where one brief lives: its file, its video's folder and the project folder around them."""

    root: Path
    video_folder: Path
    brief_path: Path


def locate_brief(brief_path: Path) -> BriefPlace:
    """Find the project folder from a brief's absolute path: `<project>/videos/<id>/brief.md`.

    Only the shape of the path is checked, so the caller makes it absolute first (the domain
    does not look at the machine). Any other place is a wrong brief, because every other
    file is found from this one.
    """
    video_folder = brief_path.parent
    if brief_path.name != BRIEF_FILE or video_folder.parent.name != VIDEOS_FOLDER:
        raise BriefWrongError(
            [
                f"a brief lives at <project>/{VIDEOS_FOLDER}/<id>/{BRIEF_FILE}, "
                f"but this one is at {brief_path}"
            ]
        )
    return BriefPlace(video_folder.parent.parent, video_folder, brief_path)


def profile_folder(profile_name: str) -> Path:
    """The profile's folder, relative to the project's root."""
    return Path(PROFILES_FOLDER) / profile_name


def style_file(style_name: str) -> Path:
    """The file of a picture style, relative to the project's root."""
    return Path(STYLES_FOLDER) / f"{style_name}.md"


def asset_places(root: Path, video_folder: Path, profile_name: str) -> tuple[Path, ...]:
    """The folders to look in for an asset, best first: video, page theme, then `shared/`.

    The first match wins, so a video or a page can override a global asset.
    """
    return (
        video_folder,
        root / profile_folder(profile_name) / THEME_FOLDER,
        root / SHARED_FOLDER,
    )


def asset_places_as_text(video_id: str, profile_name: str) -> tuple[str, ...]:
    """The same places as `asset_places`, as the human reads them.

    They are relative to the project folder and end in a slash, for example
    `videos/demo/`, `profiles/sample/theme/`, `shared/`.
    """
    places = asset_places(Path(), Path(VIDEOS_FOLDER) / video_id, profile_name)
    return tuple(f"{place.as_posix()}/" for place in places)


def video_file(video_id: str, number: int) -> str:
    """Where build `number` of the video lies, relative to the video's folder (README 38)."""
    return f"{OUTPUT_FOLDER}/{video_id}-{number}.mp4"


def numbered_thumbnail_file(video_id: str) -> str:
    """Where the thumbnail with the reel's number on it lies; each export writes it again."""
    return f"{OUTPUT_FOLDER}/{video_id}-thumbnail.png"


def look_sheet_file(video_id: str, number: int) -> str:
    """Where the look sheet of build `number` lies: it takes the video's number (README 65)."""
    return f"{OUTPUT_FOLDER}/{video_id}-{number}-look.png"


def check_sheet_file(video_id: str, number: int) -> str:
    """Where the contact sheet of build `number` lies: it takes the video's number (README 93)."""
    return f"{OUTPUT_FOLDER}/{video_id}-{number}-check.png"


def check_frame_file(seconds: float) -> str:
    """Where Check saves the frame at `seconds`, relative to the video's folder.

    Named by the millisecond, so one moment is one file however many checks want it.
    """
    return f"{WORK_FOLDER}/{CHECK_FRAMES_FOLDER}/at-{round(seconds * 1000):07d}.png"


def review_frame_file(seconds: float, of_reference: bool) -> str:
    """Where Review saves the frame at `seconds`, of the video or of the reference video."""
    folder = "reference" if of_reference else "video"
    return f"{WORK_FOLDER}/{REVIEW_FRAMES_FOLDER}/{folder}/at-{round(seconds * 1000):07d}.png"


def review_sheet_file(video_id: str, number: int) -> str:
    """Where the frame sheet of build `number` lies: it takes the video's number (README 99)."""
    return f"{OUTPUT_FOLDER}/{video_id}-{number}-review-sheet.png"


def review_reference_sheet_file() -> str:
    """Where the reference video's frame sheet lies, relative to the video's folder."""
    return f"{WORK_FOLDER}/{REVIEW_FRAMES_FOLDER}/reference-sheet.png"


def review_answer_file(video_id: str, number: int) -> str:
    """Where the reviewer's raw answers are kept: they are never thrown away (B73)."""
    return f"{OUTPUT_FOLDER}/{video_id}-{number}-review.txt"


def review_file(video_id: str, number: int) -> str:
    """Where the read review (scores and fixes, as JSON) lies, for the report."""
    return f"{OUTPUT_FOLDER}/{video_id}-{number}-review.json"


def build_number_of(video_id: str, recorded_video: str) -> int | None:
    """Read the build number back from a recorded video path, or None when it has none.

    An old record such as `output/<id>.mp4` has no number. Plain `removeprefix` and
    `removesuffix` read easier than a pattern, and `isdigit` rejects anything but digits.
    `isdigit` alone also accepts Bangla digits such as ২, so `isascii` keeps it to the digits
    this engine writes.
    """
    digits = recorded_video.removeprefix(f"{OUTPUT_FOLDER}/{video_id}-").removesuffix(".mp4")
    if not (digits.isascii() and digits.isdigit()):
        return None
    return int(digits)


def sound_file_name(sound_name: str) -> str:
    """The asset name of a sound effect: `birds` is `sounds/birds.wav`."""
    return f"{SOUNDS_FOLDER}/{sound_name}.wav"


def sound_leaves_project(sound_name: str) -> bool:
    """True when a sound name could reach outside the project folders.

    A sound name is a plain word with no dots or slashes, so any `..`, `/` or `\\` is refused.
    """
    return ".." in sound_name or "/" in sound_name or "\\" in sound_name


def asset_not_found_message(
    kind: Literal["image", "sound", "traveller", "effect"],
    scene_number: int,
    name: str,
    video_id: str,
    profile_name: str,
) -> str:
    """The one wording for a supplied asset the lookup cannot find.

    The name is the file to supply, for example `sounds/birds.wav` for a sound.

    One shared wording means every place that reports it agrees.
    """
    places = ", ".join(asset_places_as_text(video_id, profile_name))
    return f"scene {scene_number}: {kind} '{name}' was not found in any of: {places}"


def work_folder_of(root: Path, video_folder: Path) -> Path:
    """The one folder the engine may delete, `videos/<id>/work` (README 121).

    Refuses a folder that is not a video's own, the same way as `check_writable`.
    """
    work_folder = video_folder / WORK_FOLDER
    _check_inside_video_folder(root, video_folder, work_folder, "delete")
    return work_folder


def check_writable(root: Path, video_folder: Path, path: Path) -> None:
    """Refuse any write that is not inside one video's own folder (README 33).

    This keeps `shared/` and the profiles read-only. A refused write is a programming mistake,
    not a problem of the run, so it raises a plain ValueError.
    """
    _check_inside_video_folder(root, video_folder, path, "write")


def check_readable_in_video(root: Path, video_folder: Path, path: Path) -> None:
    """Refuse a read of a video's own file that points outside that video's folder (README 114)."""
    _check_inside_video_folder(root, video_folder, path, "read")


def _check_inside_video_folder(root: Path, video_folder: Path, path: Path, verb: str) -> None:
    is_a_video_folder = video_folder.parent == root / VIDEOS_FOLDER
    is_below_video_folder = path.is_relative_to(video_folder) and path != video_folder
    has_no_parent_steps = ".." not in path.parts
    if not (is_a_video_folder and is_below_video_folder and has_no_parent_steps):
        raise ValueError(f"refusing to {verb} outside the video's folder {video_folder}: {path}")
