"""The wiring of `reel export`: builds the channels of the places asked, then checks and sends.

The page's `[export]` settings are read here only to build the channels, which need them. When
the job or the page cannot be loaded, no channel is built and the check refuses with its own
words before any channel is needed.
"""

import webbrowser
from collections.abc import Callable, Collection
from contextlib import suppress
from pathlib import Path

from reelfactory.adapters.facebook import GRAPH, FacebookChannel, GraphAddresses
from reelfactory.adapters.fakes import FakeThumbnailMaker
from reelfactory.adapters.local_disk import LocalDiskJobStore, LocalDiskProjectFiles
from reelfactory.adapters.pillow import PillowThumbnailMaker
from reelfactory.adapters.system import SystemClock
from reelfactory.adapters.terminal import TerminalProgress
from reelfactory.adapters.youtube import GOOGLE, UPLOAD_START, GoogleAddresses, YoutubeChannel
from reelfactory.application.export import ExportCheck
from reelfactory.application.export_send import refusal_outcome, send_plan, stopped_outcome
from reelfactory.application.export_thumbnail import make_thumbnail
from reelfactory.application.outcome import RunOutcome
from reelfactory.application.profile_loader import load_profile_named_by_brief
from reelfactory.domain.errors import BriefWrongError, ReelfactoryError
from reelfactory.domain.post import Destination
from reelfactory.domain.profile import ExportSettings, Profile, ToolPort
from reelfactory.ports.channel import Channel
from reelfactory.ports.job_store import JobStore
from reelfactory.ports.project_files import ProjectFiles
from reelfactory.ports.thumbnail_maker import ThumbnailMaker
from reelfactory.wiring.connecting import (
    CLIENT_ID,
    CLIENT_SECRET,
    FACEBOOK_PAGE_TOKEN,
    REFRESH_TOKEN,
)
from reelfactory.wiring.secrets import read_secrets


def build_youtube_channel(
    settings: ExportSettings,
    language: str,
    project_root: Path,
    addresses: GoogleAddresses = GOOGLE,
    upload_address: str = UPLOAD_START,
) -> Channel:
    """The YouTube channel with the three secrets of the project's `.env` (B123, B125).

    A secret that is missing is not an error here: the channel says so when it is asked.
    """
    keys = read_secrets(project_root, [CLIENT_ID, CLIENT_SECRET, REFRESH_TOKEN])
    return YoutubeChannel(
        keys.get(CLIENT_ID),
        keys.get(CLIENT_SECRET),
        keys.get(REFRESH_TOKEN),
        settings,
        language,
        addresses,
        upload_address,
    )


def build_facebook_channel(
    settings: ExportSettings,
    _language: str,
    project_root: Path,
    addresses: GraphAddresses = GRAPH,
) -> Channel:
    """The Facebook channel with the Page token of the project's `.env` (B124, B125).

    A token that is missing is not an error here: the channel says so when it is asked. The
    language is not used: we send Facebook none.
    """
    keys = read_secrets(project_root, [FACEBOOK_PAGE_TOKEN])
    return FacebookChannel(keys.get(FACEBOOK_PAGE_TOKEN), settings, addresses)


# From a place to the function that builds its channel from the page's export settings, its
# language and the project folder (where the secrets are).
CHANNEL_BUILDERS: dict[Destination, Callable[[ExportSettings, str, Path], Channel]] = {
    Destination.YOUTUBE: build_youtube_channel,
    Destination.FACEBOOK: build_facebook_channel,
}


def export_video(
    project_folder: Path,
    video_id: str,
    youtube: bool,
    facebook: bool,
    at_text: str | None,
    again: bool,
) -> RunOutcome:
    """`reel export`: check, then send to each place asked; draft unless `at_text` is given."""
    files = LocalDiskProjectFiles(project_folder.resolve())
    job_store = LocalDiskJobStore()
    clock = SystemClock()
    places = _places_asked(youtube, facebook)
    try:
        profile = _page_of(files, job_store, video_id)
        channels = _channels_for(profile, places, project_folder.resolve())
        plan = ExportCheck(files, job_store, clock, channels).check(
            video_id, places, at_text, again
        )
        make_thumbnail(plan, build_thumbnail_maker(profile))
    except BriefWrongError as error:
        return refusal_outcome(error)
    except ReelfactoryError as error:
        return stopped_outcome(error)
    return send_plan(plan, channels, files, clock, TerminalProgress(clock), show_in_browser)


def build_thumbnail_maker(profile: Profile | None) -> ThumbnailMaker:
    """Pillow, unless the painter is the fake: its pictures are placeholders, not pictures."""
    if profile is not None and profile.settings.adapters[ToolPort.IMAGE_GENERATOR].use == "fake":
        return FakeThumbnailMaker()
    return PillowThumbnailMaker()


def show_in_browser(link: str) -> None:
    """Open the link in the default browser (B127). A Mac that cannot still printed the link."""
    with suppress(webbrowser.Error):
        webbrowser.open(link)


def _places_asked(youtube: bool, facebook: bool) -> list[Destination]:
    places: list[Destination] = []
    if youtube:
        places.append(Destination.YOUTUBE)
    if facebook:
        places.append(Destination.FACEBOOK)
    return places


def _channels_for(
    profile: Profile | None, places: Collection[Destination], project_root: Path
) -> dict[Destination, Channel]:
    export = None if profile is None else profile.settings.export
    if profile is None or export is None:
        return {}
    channels: dict[Destination, Channel] = {}
    for place in places:
        channels[place] = CHANNEL_BUILDERS[place](export, profile.settings.language, project_root)
    return channels


def _page_of(files: ProjectFiles, job_store: JobStore, video_id: str) -> Profile | None:
    """The page's profile, or None when anything on the way is missing or wrong."""
    for folder in files.list_video_folders():
        if folder.name != video_id:
            continue
        job = job_store.load(folder)
        if job is None:
            return None
        try:
            return load_profile_named_by_brief(job.brief, files)
        except BriefWrongError:
            return None
    return None
