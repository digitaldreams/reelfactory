"""The Post tab of a reel's page: the post text, the sends of every build and the numbers kept.

A file that cannot be read is told in the reel's post problems and hides nothing else; here each
part only says it is empty, with the command that fills it (D10, D15).
"""

from datetime import datetime

from reelfactory.application.local_time import local_time_text
from reelfactory.application.reel_facts import (
    ReelFacts,
    check_command,
    export_command,
    insights_command,
)
from reelfactory.domain.export import ExportRecord
from reelfactory.domain.insights import InsightEntry
from reelfactory.domain.project_layout import EXPORTS_FILE, POST_FILE
from reelfactory.domain.reel_detail_tabs import EmptyNote, InsightView, PostTab, SendView


def post_tab(facts: ReelFacts, now: datetime) -> PostTab:
    """The Post tab; a page that does not export has nothing in it but one sentence."""
    export = facts.export
    if export is None:
        return PostTab(post=None, empty=_does_not_export(facts))
    sends = tuple(_send_view(facts, record, now) for record in facts.records)
    insights = tuple(_insight_view(entry, now) for entry in _newest(facts.insights))
    return PostTab(
        post=facts.post,
        post_note=_post_note(facts),
        sends=sends,
        sends_note=_sends_note(facts),
        insights=insights,
        insights_note=_insights_note(facts, insights),
    )


def _does_not_export(facts: ReelFacts) -> EmptyNote:
    if facts.profile_unreadable:
        sentence = "The page's profile cannot be read, so it is not known whether it exports."
        return EmptyNote(sentence=sentence, command=check_command(facts))
    return EmptyNote(sentence="This page does not export: its settings have no [export] part.")


def _post_note(facts: ReelFacts) -> EmptyNote | None:
    if facts.post_written:
        return None
    if facts.post_problems:
        sentence = f"{POST_FILE} cannot be read, so its text is not shown: fix it, then check it."
    else:
        sentence = f"There is no {POST_FILE}: write it, then check it."
    return EmptyNote(sentence=sentence, command=check_command(facts))


def _send_view(facts: ReelFacts, record: ExportRecord, now: datetime) -> SendView:
    scheduled = record.scheduled_for
    sent_at, found_at = record.sent_at, record.found_at
    return SendView(
        place=record.destination,
        build=record.build,
        is_current_build=record.build is not None and record.build == facts.build,
        sent_at=None if sent_at is None else local_time_text(sent_at, now),
        found_at=None if found_at is None else local_time_text(found_at, now),
        scheduled_for=None if scheduled is None else local_time_text(scheduled, now),
        video_id=record.video_id,
        link=record.link,
    )


def _sends_note(facts: ReelFacts) -> EmptyNote | None:
    if facts.records_problem is not None:
        return EmptyNote(
            sentence=f"{EXPORTS_FILE} cannot be read, so the sends are not shown: fix it."
        )
    if facts.sent:
        return None
    command = None
    export = facts.export
    if export is not None and facts.post_written:
        command = export_command(facts, export)
    return EmptyNote(sentence="This build has not been sent yet.", command=command)


def _newest(entries: tuple[InsightEntry, ...]) -> list[InsightEntry]:
    """D10: the newest entry for each place and video, as `reel insights` keeps them."""
    newest: dict[tuple[str, str], InsightEntry] = {}
    for entry in entries:
        key = (entry.place.value, entry.video_id)
        kept = newest.get(key)
        if kept is None or (entry.day, entry.read_at) > (kept.day, kept.read_at):
            newest[key] = entry
    return [newest[key] for key in sorted(newest)]


def _insight_view(entry: InsightEntry, now: datetime) -> InsightView:
    numbers = entry.numbers
    return InsightView(
        place=entry.place,
        video_id=entry.video_id,
        day=entry.day.isoformat(),
        read_at=local_time_text(entry.read_at, now),
        state=entry.state,
        views=numbers.views,
        average_watch_seconds=numbers.average_watch_seconds,
        likes=numbers.likes,
        comments=numbers.comments,
        shares=numbers.shares,
        new_followers=numbers.new_followers,
    )


def _insights_note(facts: ReelFacts, insights: tuple[InsightView, ...]) -> EmptyNote | None:
    if facts.insights_problem is not None:
        return EmptyNote(
            sentence="insights.json cannot be read, so the numbers are not shown: fix it."
        )
    if insights:
        return None
    if not facts.records:
        return EmptyNote(sentence="No numbers yet: the reel has not been sent.")
    return EmptyNote(sentence="No numbers are kept yet.", command=insights_command(facts))
