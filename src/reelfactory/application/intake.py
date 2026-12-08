"""The Intake station: take the brief text into the job when the run starts.

Every later station reads only the brief held by the job, so editing `brief.md` during a run
changes only the next run (decision 18). Reading the file itself comes through the project
files port, so this station takes text.
"""

from reelfactory.application.brief_reader import read_brief
from reelfactory.domain.job import Job


def run_intake(brief_text: str) -> Job:
    """Read the brief text and return a new job that holds the brief as its own copy."""
    return Job(brief=read_brief(brief_text))
