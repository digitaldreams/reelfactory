"""The wiring of `reel insights`: builds the places' readers and the run, and says how it ended.

Each place has its own reader. A secret that is missing is told when the reader is asked, so a
run fails for that place with exit 3 and never crashes. It only reads: nothing is sent.
"""

from collections.abc import Callable
from pathlib import Path

from reelfactory.adapters.facebook import GRAPH, FacebookInsights, GraphAddresses
from reelfactory.adapters.ffmpeg import FfmpegVideoInspector
from reelfactory.adapters.local_disk import LocalDiskJobStore, LocalDiskProjectFiles
from reelfactory.adapters.system import SystemClock
from reelfactory.adapters.youtube import GOOGLE, GoogleAddresses, YoutubeInsights
from reelfactory.application.insights import InsightsRun, stopped_outcome
from reelfactory.application.outcome import RunOutcome
from reelfactory.domain.errors import ReelfactoryError
from reelfactory.domain.post import Destination
from reelfactory.ports.insights import Insights
from reelfactory.ports.video_inspector import VideoInspector
from reelfactory.wiring.connecting import (
    CLIENT_ID,
    CLIENT_SECRET,
    FACEBOOK_PAGE_TOKEN,
    REFRESH_TOKEN,
)
from reelfactory.wiring.secrets import read_secrets


def build_youtube_insights(project_root: Path, addresses: GoogleAddresses = GOOGLE) -> Insights:
    """The reader of YouTube's numbers, with the three secrets of the project's `.env` (B133).

    A secret that is missing is not an error here: the reader says so when it is asked.
    """
    keys = read_secrets(project_root, [CLIENT_ID, CLIENT_SECRET, REFRESH_TOKEN])
    return YoutubeInsights(
        keys.get(CLIENT_ID),
        keys.get(CLIENT_SECRET),
        keys.get(REFRESH_TOKEN),
        SystemClock(),
        addresses,
    )


def build_facebook_insights(project_root: Path, addresses: GraphAddresses = GRAPH) -> Insights:
    """The reader of Facebook's numbers, with the Page token of the project's `.env` (B134).

    A token that is missing is not an error here: the reader says so when it is asked.
    """
    keys = read_secrets(project_root, [FACEBOOK_PAGE_TOKEN])
    return FacebookInsights(keys.get(FACEBOOK_PAGE_TOKEN), addresses)


# From a place to the function that builds its reader from the project folder (the secrets).
INSIGHTS_BUILDERS: dict[Destination, Callable[[Path], Insights]] = {
    Destination.YOUTUBE: build_youtube_insights,
    Destination.FACEBOOK: build_facebook_insights,
}


def build_video_inspector() -> VideoInspector:
    """ffmpeg: it measures each recorded build, for the share of the reel watched."""
    return FfmpegVideoInspector()


def read_insights(project_folder: Path, video_id: str | None) -> RunOutcome:
    """`reel insights`: read the numbers of the exported reels, or of one, show and keep them."""
    root = project_folder.resolve()
    places = {place: build(root) for place, build in INSIGHTS_BUILDERS.items()}
    run = InsightsRun(
        LocalDiskProjectFiles(root),
        LocalDiskJobStore(),
        SystemClock(),
        build_video_inspector(),
        places,
    )
    try:
        return run.run(video_id)
    except ReelfactoryError as error:
        return stopped_outcome(error)
