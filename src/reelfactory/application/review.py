"""The Review station, a stub: it only records that it ran. T4.3 fills it in.

It has no ports in step 1, so it uses no tool. Its record depends on the Render record, so it
is skipped while the render is unchanged.
"""

from reelfactory.application.made_from import digest_of_made_from, is_up_to_date
from reelfactory.domain.errors import UnknownError
from reelfactory.domain.job import Job, Station, StationRecord
from reelfactory.ports.tool import Tool


class ReviewStation:
    """Records that the review step ran for the whole video."""

    @property
    def tools_used(self) -> tuple[Tool, ...]:
        return ()

    def run(self, job: Job) -> Job:
        render_record = job.record_for(None, Station.RENDER)
        if render_record is None:
            raise UnknownError("review ran before the video was rendered")
        made_from = {"depends.render": digest_of_made_from(render_record.made_from)}
        if is_up_to_date(job, None, Station.REVIEW, made_from):
            return job
        record = StationRecord(
            scene_number=None, station=Station.REVIEW, result="", made_from=made_from
        )
        return job.with_record(record)
