"""What `reel export` checks before it sends anything (B120, B121).

Every local check runs first and every problem is collected, so one run names all of them with
what to do. Only when none failed is each asked channel asked who is logged in, because that
may use the network. An error a channel raises for any other reason is not caught here: the
manager decides on it.
"""

from collections.abc import Collection, Mapping
from datetime import datetime, timedelta
from pathlib import Path

from pydantic import TypeAdapter, ValidationError

from reelfactory.application.local_time import read_local_time
from reelfactory.application.made_from import voice_is_the_rendered_one, voice_key
from reelfactory.application.post_reader import read_post
from reelfactory.application.profile_loader import load_profile_named_by_brief
from reelfactory.application.voice_take import is_cut_from_take
from reelfactory.domain.errors import BriefWrongError, ReelfactoryError, ToolNotReadyError
from reelfactory.domain.export import Account, ExportPlan, ExportRecord
from reelfactory.domain.job import Job, Station, StationRecord
from reelfactory.domain.post import Destination, PostText
from reelfactory.domain.profile import ExportSettings, Profile
from reelfactory.domain.project_layout import (
    EXPORTS_FILE,
    OLD_POST_FILE,
    POST_FILE,
    THUMBNAIL_FILE,
    asset_places_as_text,
    numbered_thumbnail_file,
)
from reelfactory.domain.thumbnail import NumberedThumbnail, number_text, reel_number_of
from reelfactory.domain.timeline import TextStyle
from reelfactory.ports.channel import Channel
from reelfactory.ports.clock import Clock
from reelfactory.ports.job_store import JobStore
from reelfactory.ports.project_files import ProjectFiles

# The platforms' fixed rules, not the page's taste, so they are not settings:
# - 15 minutes: Facebook needs more than 10 minutes ahead; ours adds a margin.
# - 29 days: Facebook's `scheduled_publish_time` is at most 29 days ahead.
# https://developers.facebook.com/documentation/video-api/guides/reels-publishing
SHORTEST_LEAD = timedelta(minutes=15)
FACEBOOK_LONGEST_LEAD = timedelta(days=29)

AT_FORM_TEXT = "YYYY-MM-DD HH:MM"
SAY_WHERE_TO_SEND = "say where to send it: add --youtube, --facebook or both"

EXPORT_RECORDS = TypeAdapter(list[ExportRecord])


class ExportCheck:
    """Checks one export request and gives back the plan to send, or raises every problem."""

    def __init__(
        self,
        files: ProjectFiles,
        job_store: JobStore,
        clock: Clock,
        channels: Mapping[Destination, Channel],
    ) -> None:
        self._files = files
        self._job_store = job_store
        self._clock = clock
        self._channels = channels

    def check(
        self,
        video_id: str,
        destinations: Collection[Destination],
        at_text: str | None,
        again: bool,
    ) -> ExportPlan:
        """Return what to send, or raise one BriefWrongError with every problem found."""
        asked = set(destinations)
        places = tuple(place for place in Destination if place in asked)
        problems: list[str] = []
        if not places:
            problems.append(SAY_WHERE_TO_SEND)
        folder = find_video_folder(self._files, video_id)
        if folder is None:
            problems.append(no_video_folder_message(video_id))
            raise BriefWrongError(problems)
        job = self._job_store.load(folder)
        build = self._build_of(job, folder, problems)
        post = self._post_of(folder, places, problems)
        moment = self._moment_of(at_text, places, problems)
        profile = self._profile_of(job, problems)
        thumbnail: Path | None = None
        numbered: NumberedThumbnail | None = None
        if profile is not None:
            self._check_profile(profile, job, folder, places, build, again, problems)
            if job is not None and build is not None and places:
                thumbnail = self._thumbnail_of(job, folder, profile, problems)
                if thumbnail is not None and thumbnail != folder / THUMBNAIL_FILE:
                    numbered = self._numbered_of(thumbnail, folder, profile, problems)
                    thumbnail = thumbnail if numbered is None else numbered.output
        export = None if profile is None else profile.settings.export
        if problems or build is None or post is None or export is None:
            raise BriefWrongError(problems or ["the video cannot be exported"])
        self._check_logins(export, places, problems)
        if problems:
            raise BriefWrongError(problems)
        return ExportPlan(
            folder=folder,
            video=folder / build,
            build=build,
            post=post,
            destinations=places,
            moment=moment,
            thumbnail=thumbnail,
            numbered=numbered,
        )

    # --- the video ---

    def _build_of(self, job: Job | None, folder: Path, problems: list[str]) -> str | None:
        """The build the job recorded last, when its file is still there."""
        render = None if job is None else job.record_for(None, Station.RENDER)
        if render is None:
            problems.append(f"{folder.name} has no finished video: run `reel make` first")
            return None
        if not self._files.file_exists(folder / render.result):
            problems.append(
                f"the video file {render.result} is gone from {folder.name}: run `reel make`"
            )
            return None
        return render.result

    def _post_of(
        self, folder: Path, places: tuple[Destination, ...], problems: list[str]
    ) -> PostText | None:
        text = self._files.read_text(folder, folder / POST_FILE)
        if text is None:
            problems.append(self._missing_post_problem(folder))
            return None
        try:
            return read_post(text, places)
        except BriefWrongError as error:
            problems.extend(f"{POST_FILE}: {problem}" for problem in error.problems)
            return None

    def _missing_post_problem(self, folder: Path) -> str:
        """Name the old form when only a `post.md` is there, so nobody wonders why it is ignored."""
        if self._files.file_exists(folder / OLD_POST_FILE):
            return (
                f"{folder.name}/{POST_FILE} is missing: {OLD_POST_FILE} is the old form and is "
                f"not read any more, write the text in {POST_FILE}"
            )
        return f"{folder.name}/{POST_FILE} is missing: write the text of the post"

    def _thumbnail_of(
        self, job: Job, folder: Path, profile: Profile, problems: list[str]
    ) -> Path | None:
        """The owner's own thumbnail when there is one, else the picture of the first scene."""
        own = folder / THUMBNAIL_FILE
        if self._files.file_exists(own):
            return own
        first = min(scene.number for scene in job.brief.scenes)
        record = job.record_for(first, Station.PICTURES)
        if record is not None:
            painted = folder / record.result
            if self._files.file_exists(painted):
                return painted
            supplied = self._files.find_asset(record.result, folder, profile.name)
            if supplied is not None:
                return supplied
        problems.append(
            f"there is no picture for the thumbnail: scene {first}'s picture is gone, "
            f"so save one as {folder.name}/{THUMBNAIL_FILE}"
        )
        return None

    def _numbered_of(
        self, picture: Path, folder: Path, profile: Profile, problems: list[str]
    ) -> NumberedThumbnail | None:
        """What to draw for the reel's number, or None when the page or the name wants none (B135).

        Only plans: the picture is made after every check has passed, so a refusal writes nothing.
        """
        look = profile.settings.thumbnail_number
        number = reel_number_of(folder.name)
        if look is None or number is None:
            return None
        text = profile.settings.text
        font_path = self._files.find_asset(text.font, folder, profile.name)
        if font_path is None:
            problems.append(
                f"the font '{text.font}' for the number on the thumbnail is not in any of: "
                + ", ".join(asset_places_as_text(folder.name, profile.name))
            )
            return None
        style = TextStyle(font_path=font_path, **text.model_dump(exclude={"font"}))
        return NumberedThumbnail(
            source=picture,
            output=folder / numbered_thumbnail_file(folder.name),
            text=number_text(number),
            style=style.model_copy(update={"label_size": look.size}),
            frame_width=profile.settings.video.width,
            frame_height=profile.settings.video.height,
            from_right=look.from_right,
            from_top=look.from_top,
        )

    # --- the time ---

    def _moment_of(
        self, at_text: str | None, places: tuple[Destination, ...], problems: list[str]
    ) -> datetime | None:
        """The moment asked for in this Mac's time, or None for a draft."""
        if at_text is None:
            return None
        moment = read_local_time(at_text)
        if moment is None:
            problems.append(f'--at "{at_text}" must be written {AT_FORM_TEXT}, in this Mac\'s time')
            return None
        now = self._clock.now()
        if moment <= now:
            problems.append(f"--at {at_text} is in the past")
        elif moment < now + SHORTEST_LEAD:
            minutes = SHORTEST_LEAD // timedelta(minutes=1)
            problems.append(f"--at {at_text} is sooner than {minutes} minutes from now")
        if Destination.FACEBOOK in places and moment > now + FACEBOOK_LONGEST_LEAD:
            days = FACEBOOK_LONGEST_LEAD.days
            problems.append(f"--at {at_text} is more than {days} days ahead, too far for Facebook")
        return moment

    # --- the page, the voice and what was sent ---

    def _profile_of(self, job: Job | None, problems: list[str]) -> Profile | None:
        """The page the job's brief copy names; its problems join the list."""
        if job is None:
            return None
        try:
            return load_profile_named_by_brief(job.brief, self._files)
        except BriefWrongError as error:
            problems.extend(error.problems)
            return None

    def _check_profile(
        self,
        profile: Profile,
        job: Job | None,
        folder: Path,
        places: tuple[Destination, ...],
        build: str | None,
        again: bool,
        problems: list[str],
    ) -> None:
        self._check_export_settings(profile, places, problems)
        render = None if job is None else job.record_for(None, Station.RENDER)
        if job is not None and render is not None and profile.settings.voice_take is not None:
            problems.extend(_voice_problems(job, render))
        if build is not None:
            problems.extend(self._sent_record_problems(folder, places, build, again))

    def _check_export_settings(
        self, profile: Profile, places: tuple[Destination, ...], problems: list[str]
    ) -> None:
        export = profile.settings.export
        if export is None:
            problems.append(
                f"the page '{profile.name}' has no [export] part in its settings.toml, "
                "so it cannot export: add one"
            )
            return
        for place in places:
            if not export.channel_id_for(place):
                problems.append(
                    f"the page '{profile.name}' names no {place.value} id in [export]: "
                    f"run `reel connect --{place.value}` first and paste the id it prints"
                )

    def _sent_record_problems(
        self, folder: Path, places: tuple[Destination, ...], build: str, again: bool
    ) -> list[str]:
        """An unreadable record always stops, as the send must add to it; `again` skips the rest."""
        records = read_export_records(self._files, folder)
        if records is None:
            return [f"{folder.name}/{EXPORTS_FILE} cannot be read as the list of sends: fix it"]
        if again:
            return []
        problems: list[str] = []
        for record in records:
            if record.destination not in places:
                continue
            if record.was_found:
                problems.append(
                    f"{folder.name} is already on {record.destination.value} ({record.link}), "
                    "found on the channel: add --again to send it a second time"
                )
            elif record.build == build:
                problems.append(
                    f"{record.build} was already sent to {record.destination.value} "
                    f"({record.link}): add --again to send it a second time"
                )
        return problems

    # --- the logins ---

    def _check_logins(
        self, export: ExportSettings, places: tuple[Destination, ...], problems: list[str]
    ) -> None:
        """Ask each channel who is logged in; a login that is missing or not the page's stops."""
        for place in places:
            wanted = export.channel_id_for(place)
            try:
                account = self._channels[place].who_is_logged_in()
            except ToolNotReadyError as error:
                problems.append(f"{place.value}: {error} ({error.fix_hint})")
                continue
            if account.id != wanted:
                problems.append(wrong_account_message(place, account, wanted))


def wrong_account_message(place: Destination, account: Account, wanted: str) -> str:
    """The one wording for a login that belongs to another channel or Page than the page's."""
    return (
        f"the {place.value} login belongs to {account.name} ({account.id}), "
        f"but the page names {wanted}: run `reel connect --{place.value}` "
        "with the right account, or fix the id in [export]"
    )


def words_of(error: ReelfactoryError) -> str:
    """An error in words for the human, with its fix hint when it has one."""
    if isinstance(error, ToolNotReadyError):
        return f"{error} ({error.fix_hint})"
    return str(error)


def find_video_folder(files: ProjectFiles, video_id: str) -> Path | None:
    """The folder `videos/<id>/`, or None when there is none (the id is never used as a path)."""
    for folder in files.list_video_folders():
        if folder.name == video_id:
            return folder
    return None


def read_export_records(files: ProjectFiles, folder: Path) -> list[ExportRecord] | None:
    """The records in `exports.json`: none when the file is not there, None when it cannot be used.

    Callers word the fault their own way, as each tells the owner a different thing to do.
    """
    text = files.read_text(folder, folder / EXPORTS_FILE)
    if text is None:
        return None if files.file_exists(folder / EXPORTS_FILE) else []
    try:
        return EXPORT_RECORDS.validate_json(text)
    except ValidationError:
        return None


def no_video_folder_message(video_id: str) -> str:
    if not video_id or video_id in {".", ".."} or "/" in video_id or "\\" in video_id:
        return f"'{video_id}' is not a video id: use the plain name of a folder under videos/"
    return f"there is no video folder videos/{video_id}/"


def _voice_problems(job: Job, render: StationRecord) -> list[str]:
    """B121: the video must be made from the recorded take, never from the draft voice.

    The Render record holds a digest of each scene's voice record as it was at render time. A
    take cut after the render changes the voice record, so the digests differ and the video is
    refused, though the voice record looks right.
    """
    draft: list[int] = []
    changed: list[int] = []
    for scene in job.brief.scenes:
        voice = job.record_for(scene.number, Station.VOICE)
        rendered = render.made_from.get(voice_key(scene.number))
        if voice is not None and rendered is not None and not is_cut_from_take(voice):
            draft.append(scene.number)
        elif not voice_is_the_rendered_one(render, voice, scene.number):
            changed.append(scene.number)
    problems: list[str] = []
    if draft:
        problems.append(
            f"{_scenes_text(draft)} spoken by the draft voice, which must never be posted: "
            "save the voice take and run `reel make` again"
        )
    if changed:
        problems.append(
            f"the video is not made from the recorded voice ({_scenes_text(changed)}): "
            "run `reel make` again"
        )
    return problems


def _scenes_text(numbers: list[int]) -> str:
    joined = ", ".join(str(number) for number in numbers)
    if len(numbers) == 1:
        return f"scene {joined} was"
    return f"scenes {joined} were"
