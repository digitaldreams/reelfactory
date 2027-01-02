"""The Overview list and the Script, Video and Review tabs of a reel's page.

Like the top of the page, it only reads, and it decides everything the page says: each part that
has nothing carries one sentence, why and which command fills it (D15). A part of a reel that was
never built is empty, never missing. The storyboard is in `reel_detail_cards.py` and the Post
tab in `reel_detail_post.py`.
"""

from dataclasses import dataclass
from datetime import datetime

from reelfactory.application.reel_detail_cards import fixes_of, storyboard
from reelfactory.application.reel_detail_files import FileFinder, flag_views
from reelfactory.application.reel_detail_look_at import overview_tab
from reelfactory.application.reel_detail_post import post_tab
from reelfactory.application.reel_facts import ReelFacts, check_command, make_command
from reelfactory.domain.art_review import ArtReview
from reelfactory.domain.brief import Brief
from reelfactory.domain.job import Job, Station
from reelfactory.domain.profile import ReviewSettings
from reelfactory.domain.project_layout import (
    PREVIEW_FILE,
    build_number_of,
    check_sheet_file,
    look_sheet_file,
    review_answer_file,
    review_sheet_file,
)
from reelfactory.domain.reel_detail_tabs import (
    EmptyNote,
    FactRow,
    OverviewTab,
    PartScore,
    PostTab,
    ReviewTab,
    ScriptLine,
    ScriptTab,
    Storyboard,
    VideoTab,
    WarningView,
)
from reelfactory.ports.project_files import ProjectFiles


@dataclass(frozen=True)
class Tabs:
    """The Overview's list, the storyboard and every tab, ready for the page."""

    overview: OverviewTab
    storyboard: Storyboard
    script: ScriptTab
    video: VideoTab
    review: ReviewTab
    post: PostTab


def build_tabs(facts: ReelFacts, files: ProjectFiles, now: datetime) -> Tabs:
    """Work out the storyboard and the tabs from the facts read; `now` is the page's own time."""
    brief = facts.named_by
    # Without any brief there are no scenes, so no asset is looked for and the page name is unused.
    finder = FileFinder(files, facts.folder, "" if brief is None else brief.profile)
    return Tabs(
        overview=overview_tab(facts),
        storyboard=storyboard(facts, finder),
        script=_script_tab(facts),
        video=_video_tab(facts, finder),
        review=_review_tab(facts, finder),
        post=post_tab(facts, now),
    )


# --- the Script tab ---


def _script_tab(facts: ReelFacts) -> ScriptTab:
    """D4: the brief of now when it can be read, else the copy the last build used."""
    shown = facts.current if facts.current is not None else _job_copy(facts)
    if shown is None:
        return ScriptTab(
            title="",
            profile="",
            style=None,
            lines=(),
            facts=(),
            warnings=(),
            empty=EmptyNote(
                sentence="There is no brief to show: brief.md cannot be read.",
                command=check_command(facts),
            ),
        )
    return ScriptTab(
        title=shown.title,
        profile=shown.profile,
        style=shown.style,
        lines=tuple(ScriptLine(number=s.number, text=s.line) for s in shown.scenes),
        facts=tuple(FactRow(claim=f.claim, source=f.source, sure=f.sure) for f in shown.facts),
        warnings=_warnings_of(facts.job),
        note=_script_note(facts),
    )


def _job_copy(facts: ReelFacts) -> Brief | None:
    return None if facts.job is None else facts.job.brief


def _script_note(facts: ReelFacts) -> str | None:
    if facts.job is not None and facts.current is None:
        return "brief.md cannot be read, so this is the copy the last build used."
    if facts.out_of_date:
        return "The last build used an older copy of this brief."
    return None


def _warnings_of(job: Job | None) -> tuple[WarningView, ...]:
    if job is None:
        return ()
    return tuple(
        WarningView(scene_number=warning.scene_number, message=warning.message)
        for warning in job.warnings
    )


# --- the Video tab ---


def _video_tab(facts: ReelFacts, finder: FileFinder) -> VideoTab:
    job, build = facts.job, facts.build
    if job is None or build is None:
        sentence = "No video is built yet: the build makes it."
        return VideoTab(
            video=None,
            build_number=None,
            look_sheet=None,
            check_sheet=None,
            preview=None,
            empty=EmptyNote(sentence=sentence, command=make_command(facts)),
        )
    brief_id = job.brief.id
    number = build_number_of(brief_id, build)
    has_check = job.record_for(None, Station.CHECK) is not None
    look = None if number is None else finder.generated(look_sheet_file(brief_id, number))
    check = None
    if number is not None and has_check:
        check = finder.generated(check_sheet_file(brief_id, number))
    return VideoTab(
        video=finder.generated(build),
        build_number=number,
        look_sheet=look,
        check_sheet=check,
        preview=finder.generated(PREVIEW_FILE),
        flags=flag_views(job.flags_from((Station.RENDER, Station.CHECK))),
    )


# --- the Review tab ---


def _review_tab(facts: ReelFacts, finder: FileFinder) -> ReviewTab:
    job = facts.job
    record = None if job is None else job.record_for(None, Station.REVIEW)
    if job is None or record is None:
        sentence = "No review is made yet: the build makes it."
        empty = EmptyNote(sentence=sentence, command=make_command(facts))
        return ReviewTab(overall=None, empty=empty)
    number = None if facts.build is None else build_number_of(job.brief.id, facts.build)
    sheet = text = None
    if number is not None:
        sheet = finder.generated(review_sheet_file(job.brief.id, number))
        text = finder.generated(review_answer_file(job.brief.id, number))
    flags = flag_views(job.flags_from((Station.REVIEW,)))
    review = record.art_review
    if review is None:
        verdict = "The reviewer's answer could not be read: its text is kept."
        return ReviewTab(overall=None, verdict=verdict, sheet=sheet, text=text, flags=flags)
    ready, verdict = _ready_words(review, facts)
    return ReviewTab(
        overall=review.overall,
        parts=tuple(PartScore(name=name, score=score) for name, score in review.scores.items()),
        best=review.best,
        fixes=fixes_of(job, None),
        ready=ready,
        verdict=verdict,
        sheet=sheet,
        text=text,
        flags=flags,
    )


def _ready_words(review: ArtReview, facts: ReelFacts) -> tuple[bool | None, str]:
    """Whether the review reaches the profile's bar, and a calm sentence on it."""
    if facts.profile is None:
        return None, "Whether it is ready cannot be told: the page's profile cannot be read."
    bar = facts.profile.settings.review
    if not set(bar.parts) & set(review.scores):
        return (
            None,
            "Whether it is ready cannot be told: the review scores none of the page's parts.",
        )
    if review.is_ready(bar):
        return True, "Ready: the score and every part reach the page's bar."
    return False, _not_ready_words(bar)


def _not_ready_words(bar: ReviewSettings) -> str:
    return (
        f"Not ready yet: the page asks for {bar.ready_overall:g} overall "
        f"and {bar.ready_min_part:g} for every part."
    )
