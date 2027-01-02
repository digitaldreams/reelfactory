"""Overview's list of everything to look at, each with where it links (S6, D23).

Warnings, flags and review fixes are gathered from the job. One of a scene links to that scene's
card; one of the whole video links to the tab that tells about it. The value carries the target
as plain data; the page turns it into an address.
"""

from reelfactory.application.reel_detail_cards import art_review_of
from reelfactory.application.reel_facts import ReelFacts
from reelfactory.domain.job import Job, Station
from reelfactory.domain.reel_detail_tabs import (
    EmptyNote,
    LookAtItem,
    LookAtKind,
    OverviewTab,
    TabName,
)

# D23: where a flag of the whole video links. Pictures, Changes, Motion and Voice are told on the
# storyboard. Intake and Validate are about the brief, and Report about the build's files.
FLAG_TABS = {
    Station.INTAKE: TabName.SCRIPT,
    Station.VALIDATE: TabName.SCRIPT,
    Station.PICTURES: TabName.STORYBOARD,
    Station.CHANGES: TabName.STORYBOARD,
    Station.MOTION: TabName.STORYBOARD,
    Station.VOICE: TabName.STORYBOARD,
    Station.RENDER: TabName.VIDEO,
    Station.CHECK: TabName.VIDEO,
    Station.REVIEW: TabName.REVIEW,
    Station.REPORT: TabName.VIDEO,
}


def overview_tab(facts: ReelFacts) -> OverviewTab:
    job = facts.job
    if job is None:
        sentence = "Nothing to look at yet: the reel has not been built."
        return OverviewTab(items=(), empty=EmptyNote(sentence=sentence))
    items = (*_warnings(job), *_flags(job), *_fixes(job))
    if not items:
        sentence = "Nothing to look at: no warning, no flag and no fix."
        return OverviewTab(items=(), empty=EmptyNote(sentence=sentence))
    return OverviewTab(items=items)


def _warnings(job: Job) -> tuple[LookAtItem, ...]:
    return tuple(
        LookAtItem(
            kind=LookAtKind.WARNING,
            source=warning.check,
            message=warning.message,
            scene_number=warning.scene_number,
            tab=None if warning.scene_number is not None else TabName.SCRIPT,
        )
        for warning in job.warnings
    )


def _flags(job: Job) -> tuple[LookAtItem, ...]:
    return tuple(
        LookAtItem(
            kind=LookAtKind.FLAG,
            source=flag.station.value,
            message=flag.what,
            reasons=flag.reasons,
            scene_number=flag.scene_number,
            tab=None if flag.scene_number is not None else FLAG_TABS[flag.station],
        )
        for flag in job.flags
    )


def _fixes(job: Job) -> tuple[LookAtItem, ...]:
    """A fix names a scene by a number the reviewer gave: one the brief lacks links to Review."""
    review = art_review_of(job)
    if review is None:
        return ()
    numbers = {scene.number for scene in job.brief.scenes}
    items = []
    for fix in review.fixes:
        has_card = fix.scene in numbers
        items.append(
            LookAtItem(
                kind=LookAtKind.FIX,
                source=fix.where(),
                message=f"{fix.problem.rstrip('.')}. {fix.fix}",
                scene_number=fix.scene if has_card else None,
                tab=None if has_card else TabName.REVIEW,
            )
        )
    return tuple(items)
