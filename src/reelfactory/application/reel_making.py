"""What a reel still needs before it can go out, by the detail page's rules (B147, B148).

The list and the detail page must never disagree, so the steps and the voice label are the
detail page's own functions; this module only turns them into one status and one next step.
"""

from reelfactory.application.reel_detail import next_step_of, station_step, voice_label_of
from reelfactory.application.reel_facts import ReelFacts, check_command
from reelfactory.domain.project_layout import BRIEF_FILE, EXPORTS_FILE, JOB_FILE
from reelfactory.domain.reel_detail import NextStep, StepKind, StepName, VoiceLabel
from reelfactory.domain.reel_list import ReelStatus
from reelfactory.ports.project_files import ProjectFiles

_DONE = (StepKind.DONE, StepKind.DONE_WITH_FLAGS)


def making_status(facts: ReelFacts) -> ReelStatus:
    """The first thing a reel lacks: script, pictures, voice take, video, post text, else ready.

    A page that wants no voice take has no take to wait for: a voice not made is then part of
    the video. The reel's places are not looked at here.
    """
    if facts.profile_unreadable:
        return ReelStatus.PAGE_UNREADABLE
    if facts.current is None:
        return ReelStatus.NEEDS_SCRIPT
    if station_step(facts, StepName.PICTURES).kind not in _DONE:
        return ReelStatus.NEEDS_PICTURES
    voice_is_made = station_step(facts, StepName.VOICE).kind in _DONE
    if facts.voice_take is not None:
        if voice_label_of(facts) is not VoiceLabel.REAL_TAKE:
            return ReelStatus.NEEDS_VOICE_TAKE
    elif not voice_is_made:
        return ReelStatus.NEEDS_VIDEO
    if not _video_is_current(facts):
        return ReelStatus.NEEDS_VIDEO
    if facts.post is None:
        return ReelStatus.NEEDS_POST_TEXT
    return ReelStatus.READY


def needs_of(facts: ReelFacts, status: ReelStatus, files: ProjectFiles) -> NextStep | None:
    """What to do about a status, with its command; None when the reel is ready."""
    if status is ReelStatus.READY:
        return None
    if status is ReelStatus.JOB_BROKEN:
        return NextStep(sentence=f"Fix {JOB_FILE}, or remove it: it cannot be read.")
    if status is ReelStatus.RECORDS_UNREADABLE:
        return NextStep(sentence=f"Fix {EXPORTS_FILE}: it cannot be read.")
    if status is ReelStatus.NEEDS_SCRIPT:
        sentence = f"Write {BRIEF_FILE}: it is missing or cannot be read."
        return NextStep(sentence=sentence, command=check_command(facts))
    return next_step_of(facts, files)


def _video_is_current(facts: ReelFacts) -> bool:
    """Made, finished, and neither older than its voice nor than the brief."""
    video = station_step(facts, StepName.VIDEO)
    return video.kind in _DONE and facts.finished and not facts.out_of_date
