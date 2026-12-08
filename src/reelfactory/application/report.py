"""The Report station: writes `report.md`, what the human reads before posting (B80, B82).

The report has three parts: Done, Look at, For a human. It always ends with the same line, and
nothing is ever posted. The station always runs and always writes: the run time changes every run.
"""

from datetime import timedelta
from pathlib import Path

from reelfactory.domain.errors import UnknownError
from reelfactory.domain.job import Job, Station, StationRecord, WeakResultFlag
from reelfactory.domain.project_layout import REPORT_FILE
from reelfactory.domain.validation import ValidationWarning
from reelfactory.ports.clock import Clock
from reelfactory.ports.project_files import ProjectFiles
from reelfactory.ports.tool import Tool

LAST_LINE = "Watch it, then post it yourself."


class ReportStation:
    """Writes the report of the whole video and records that it did."""

    def __init__(self, video_folder: Path, files: ProjectFiles, clock: Clock) -> None:
        self._video_folder = video_folder
        self._files = files
        self._clock = clock

    @property
    def tools_used(self) -> tuple[Tool, ...]:
        return ()

    def run(self, job: Job) -> Job:
        if job.started_at is None:
            raise UnknownError("report ran before the job was started")
        run_time = self._clock.now() - job.started_at
        text = report_text(job, run_time)
        self._files.write_text(self._video_folder, self._video_folder / REPORT_FILE, text)
        record = StationRecord(scene_number=None, station=Station.REPORT, result=REPORT_FILE)
        return job.with_record(record)


def report_text(job: Job, run_time: timedelta) -> str:
    """The whole report as Markdown: title, the three parts, and the last line."""
    parts = [
        f"# Report: {job.brief.title}",
        _done_part(job, run_time),
        _look_at_part(job),
        _for_a_human_part(job),
        LAST_LINE,
    ]
    return "\n\n".join(parts) + "\n"


def _done_part(job: Job, run_time: timedelta) -> str:
    render_record = job.record_for(None, Station.RENDER)
    video = "not rendered" if render_record is None else render_record.result
    seconds = int(run_time.total_seconds())
    return "\n".join(
        [
            "## Done",
            f"- Video: {video}",
            f"- Scenes: {len(job.brief.scenes)}",
            f"- Run time: {seconds // 60} min {seconds % 60} s",
        ]
    )


def _look_at_part(job: Job) -> str:
    lines = [_warning_line(warning) for warning in job.warnings]
    lines += [_flag_line(flag) for flag in job.flags]
    body = lines if lines else ["Nothing to look at."]
    return "\n".join(["## Look at", *body])


def _warning_line(warning: ValidationWarning) -> str:
    return f"- Warning ({warning.check}), {_where(warning.scene_number)}: {warning.message}"


def _flag_line(flag: WeakResultFlag) -> str:
    reasons = "; ".join(flag.reasons)
    detail = f" ({reasons})" if reasons else ""
    return f"- Weak result, {_where(flag.scene_number)}, {flag.station}: {flag.what}{detail}"


def _where(scene_number: int | None) -> str:
    return "whole video" if scene_number is None else f"scene {scene_number}"


def _for_a_human_part(job: Job) -> str:
    lines: list[str] = []
    for scene in job.brief.scenes:
        record = job.record_for(scene.number, Station.VOICE)
        if record is None or record.spoken_text in (None, scene.line):
            continue
        lines.append(f'- Scene {scene.number}: written "{scene.line}"')
        lines.append(f'  -> spoken "{record.spoken_text}"')
    if not lines:
        return "## For a human\nNo spoken line was rewritten."
    return "\n".join(["## For a human", "Rewritten spoken lines:", *lines])
