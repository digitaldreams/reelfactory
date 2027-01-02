"""Everything read from one reel's files, so the detail page's rules only look at it (B138).

The top of the page and every tab work from the same facts, so they cannot disagree about where
the reel is. Reading them is `reel_detail.py`'s job; this module only holds them and the few
rules that more than one part of the page needs.
"""

from dataclasses import dataclass
from pathlib import Path

from reelfactory.application.made_from import voice_is_the_rendered_one
from reelfactory.domain.brief import Brief
from reelfactory.domain.export import ExportRecord
from reelfactory.domain.insights import InsightEntry
from reelfactory.domain.job import Job, Station, StationRecord
from reelfactory.domain.post import Destination, PostText
from reelfactory.domain.profile import ExportSettings, Profile, VoiceTakeSettings

# The order the export command names the places in.
EXPORT_FLAG_ORDER = (Destination.YOUTUBE, Destination.FACEBOOK)


@dataclass(frozen=True)
class ReelFacts:
    """Everything read from the reel's files.

    `current` is the brief as `brief.md` says now (None when it cannot be read). `records` are
    all the sends in `exports.json` and `records_problem` is why the file cannot be used.
    `post` is the text of `post.toml` when the file is there and whole, `post_problems` why not.
    `insights` are the entries kept in `insights.json`, `insights_problem` why they cannot be used.
    """

    folder: Path
    job: Job | None
    current: Brief | None
    profile: Profile | None
    post: PostText | None
    post_problems: tuple[str, ...]
    records: tuple[ExportRecord, ...]
    records_problem: str | None
    insights: tuple[InsightEntry, ...]
    insights_problem: str | None

    @property
    def video_id(self) -> str:
        return self.folder.name

    @property
    def post_written(self) -> bool:
        return self.post is not None

    @property
    def named_by(self) -> Brief | None:
        """The brief that names the page: the job's copy when there is a job, else `brief.md`."""
        return self.current if self.job is None else self.job.brief

    @property
    def profile_unreadable(self) -> bool:
        """True when a brief names a profile and it cannot be read (D8)."""
        return self.named_by is not None and self.profile is None

    @property
    def export(self) -> ExportSettings | None:
        return None if self.profile is None else self.profile.settings.export

    @property
    def voice_take(self) -> VoiceTakeSettings | None:
        return None if self.profile is None else self.profile.settings.voice_take

    @property
    def render(self) -> StationRecord | None:
        return None if self.job is None else self.job.record_for(None, Station.RENDER)

    @property
    def build(self) -> str | None:
        """The video of the recorded build, as the Render record names it."""
        return None if self.render is None else self.render.result

    @property
    def sent(self) -> tuple[ExportRecord, ...]:
        """The sends of the recorded build, and the videos found on a channel (B145).

        An older build's send is not this one's. A found record has no build but the reel is
        already there, so it counts.
        """
        return tuple(
            record for record in self.records if record.was_found or record.build == self.build
        )

    @property
    def finished(self) -> bool:
        """D5: the job has a Render and a Report record."""
        return (
            self.job is not None
            and self.render is not None
            and self.job.record_for(None, Station.REPORT) is not None
        )

    @property
    def out_of_date(self) -> bool:
        """D4: the brief now differs from the job's copy. Unknown when `brief.md` cannot be read."""
        return self.job is not None and self.current is not None and self.current != self.job.brief


def make_command(facts: ReelFacts) -> str:
    return f"uv run reel make videos/{facts.video_id}/brief.md"


def check_command(facts: ReelFacts) -> str:
    return f"uv run reel check videos/{facts.video_id}/brief.md"


def export_command(facts: ReelFacts, export: ExportSettings) -> str | None:
    """The export command for the places the page names and this build has not been sent to.

    None when there is no such place.
    """
    named = [place for place in EXPORT_FLAG_ORDER if export.channel_id_for(place)]
    sent_to = {record.destination for record in facts.sent}
    left = [place for place in named if place not in sent_to]
    if not left:
        return None
    flags = " ".join(f"--{place.value}" for place in left)
    return f"uv run reel export {facts.video_id} {flags}"


def insights_command(facts: ReelFacts) -> str:
    return f"uv run reel insights {facts.video_id}"


def video_older_than_voice(facts: ReelFacts) -> bool:
    """D16: the job has a Render record and a scene's voice is not the one the video was made from.

    The rule is the one `reel export` uses. A run that remakes the voice and stops before the
    render leaves such a job: the voice records are new and the recorded video is the old one.
    """
    job, render = facts.job, facts.render
    if job is None or render is None:
        return False
    for scene in job.brief.scenes:
        voice = job.record_for(scene.number, Station.VOICE)
        if not voice_is_the_rendered_one(render, voice, scene.number):
            return True
    return False
