"""What the last `reel sync` read from the channels: the cache in `videos/channels.json` (B146).

It is a copy of what each place said, never the only record of anything: it can be deleted and
the next sync makes it again. A place that fails to sync keeps its older part.
"""

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from reelfactory.domain.insights import VideoNumbers, VideoState
from reelfactory.domain.post import Destination


class CachedVideo(BaseModel):
    """One video as a place said it.

    `text` is None when the video is only known from a record of ours and the place's list did
    not name it (a draft is not in a playlist). `published_at` is None until it is public.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    video_id: str = Field(min_length=1)
    text: str | None
    link: str = Field(min_length=1)
    published_at: AwareDatetime | None
    state: VideoState
    numbers: VideoNumbers


class CachedPlace(BaseModel):
    """The videos one place gave at its last good sync, and the moment of that sync."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    synced_at: AwareDatetime
    videos: tuple[CachedVideo, ...]


class ChannelsCache(BaseModel):
    """The cache: one part for each place that was ever read well."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    places: dict[Destination, CachedPlace] = Field(default_factory=dict[Destination, CachedPlace])

    def with_place(self, place: Destination, part: CachedPlace) -> ChannelsCache:
        """A new cache with this place's part replaced; the other places keep theirs."""
        return ChannelsCache(places={**self.places, place: part})
