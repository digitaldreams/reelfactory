"""A made-up project with many reels for the tests of `reel list`: files in memory, no network."""

import json
from datetime import UTC, datetime
from pathlib import Path

from detail_parts import BUILD, EXPORT_PART, NOW, TAKE_KEY, VOICE_TAKE_PART, Reel
from export_parts import POST
from sample_profile_files import sample_files

from reelfactory.adapters.fakes import FakeClock, FakeJobStore, FakeProjectFiles
from reelfactory.application.channels_cache import write_channels_cache
from reelfactory.application.reel_list import read_reel_lists
from reelfactory.domain.channels import CachedPlace, CachedVideo, ChannelsCache
from reelfactory.domain.insights import VideoNumbers, VideoState
from reelfactory.domain.job import Station, StationRecord
from reelfactory.domain.post import Destination
from reelfactory.domain.reel_list import ListRow, PageList, ReelEntry, ReelLists

ROOT = Path("/project")
YOUTUBE = Destination.YOUTUBE
FACEBOOK = Destination.FACEBOOK
SYNCED = datetime(2026, 12, 29, 9, 0, tzinfo=UTC)
PUBLISHED = datetime(2026, 12, 20, 8, 30, tzinfo=UTC)
PLAIN_SETTINGS = EXPORT_PART + VOICE_TAKE_PART


def cached(
    video_id: str,
    state: VideoState = VideoState.PUBLIC,
    views: int | None = 10,
    published_at: datetime | None = PUBLISHED,
) -> CachedVideo:
    """A video as a place said it at the last sync."""
    return CachedVideo(
        video_id=video_id,
        text="T",
        link=f"https://example.com/{video_id}",
        published_at=published_at,
        state=state,
        numbers=VideoNumbers(views=views, likes=None, comments=2),
    )


class ListProject:
    """Reels are added with a stage; a reel is `ready` when it is finished and has a post text."""

    def __init__(self, settings_tail: str = PLAIN_SETTINGS) -> None:
        self.files = FakeProjectFiles(ROOT)
        self.store = FakeJobStore()
        for path, text in sample_files().items():
            if path == "settings.toml":
                text += settings_tail
            self.files.files[ROOT / "profiles" / "sample" / path] = text.encode()

    def folder(self, name: str) -> Path:
        return ROOT / "videos" / name

    def write(self, name: str, file: str, text: str) -> None:
        self.files.files[self.folder(name) / file] = text.encode()

    def add(
        self, name: str, stage: str | None = "report", take: bool = True, post: bool = True
    ) -> None:
        """A reel made up to `stage` (None: only `brief.md`), with a `post.toml` when asked."""
        reel = Reel(PLAIN_SETTINGS)
        if stage is not None:
            reel.make_until(stage, take)
            self.store.save(self.folder(name), reel.job)
        self.write(name, "brief.md", reel.brief_text)
        if post:
            self.write(name, "post.toml", POST)

    def name_profile(self, name: str, profile: str) -> None:
        """Make the brief of a folder without a job name another profile."""
        path = self.folder(name) / "brief.md"
        text = (
            self.files.files[path].decode().replace('profile = "sample"', f'profile = "{profile}"')
        )
        self.files.files[path] = text.encode()

    def copy_page(self, profile: str) -> None:
        """A second page with the same files as the sample, under another name."""
        source = ROOT / "profiles" / "sample"
        for path, data in list(self.files.files.items()):
            if path.is_relative_to(source):
                target = ROOT / "profiles" / profile / path.relative_to(source)
                self.files.files[target] = data

    def cut_the_voice_again(self, name: str) -> None:
        """Keep a new voice record for a scene: the video was made from the old one."""
        job = self.store.load(self.folder(name))
        assert job is not None
        newer = StationRecord(
            scene_number=2, station=Station.VOICE, result="v", made_from={TAKE_KEY: "newer"}
        )
        self.store.save(self.folder(name), job.with_record(newer))

    def change_brief(self, name: str) -> None:
        """Make `brief.md` differ from the job's copy, so the reel is out of date."""
        path = self.folder(name) / "brief.md"
        text = self.files.files[path].decode().replace("One two three.", "Other words here.")
        self.files.files[path] = text.encode()

    def break_profile(self) -> None:
        self.files.files[ROOT / "profiles" / "sample" / "settings.toml"] = b"not = [valid"

    def send(
        self,
        name: str,
        place: Destination,
        video_id: str,
        scheduled_for: str | None = None,
        found: bool = False,
    ) -> None:
        """Add a record to the reel's `exports.json`: sent by us (draft or scheduled) or found."""
        records = self.records_of(name)
        record: dict[str, object] = {
            "destination": place.value,
            "video_id": video_id,
            "link": f"https://example.com/{video_id}",
        }
        if found:
            record["found_at"] = "2026-12-29T09:00:00+00:00"
        else:
            record.update(build=BUILD, sent_at="2026-12-27T10:00:00+00:00")
            record["scheduled_for"] = scheduled_for
        self.write(name, "exports.json", json.dumps([*records, record]))

    def records_of(self, name: str) -> list[object]:
        raw = self.files.files.get(self.folder(name) / "exports.json")
        return [] if raw is None else json.loads(raw)

    def save_cache(self, **parts: list[CachedVideo]) -> None:
        """Write the cache: `youtube=[...]`, `facebook=[...]`, each synced at `SYNCED`."""
        places = {
            Destination(place): CachedPlace(synced_at=SYNCED, videos=tuple(videos))
            for place, videos in parts.items()
        }
        write_channels_cache(self.files, ChannelsCache(places=places))

    def lists(self) -> ReelLists:
        return read_reel_lists(self.files, self.store, FakeClock(NOW))

    def page(self, name: str | None = None) -> PageList:
        """The only page, or the page of that profile."""
        pages = self.lists().pages
        if name is None:
            [page] = pages
            return page
        return next(page for page in pages if page.page == name)

    def entry(self, name: str) -> ReelEntry:
        return next(entry for entry in self.page().entries() if entry.folder == name)

    def rows(self, name: str) -> tuple[ListRow, ...]:
        return self.entry(name).rows
