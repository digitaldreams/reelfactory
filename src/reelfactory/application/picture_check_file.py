"""Split the profile's `prompts/picture-check.md` into the judging prompt and the questions.

The file holds the judging prompt, plus two optional lists under the fixed headings
`## Check questions` and `## Fact questions`, one question per `- ` line (README decision 79).
"""

from dataclasses import dataclass

from reelfactory.application.question_file import read_question_file
from reelfactory.domain.picture_questions import PictureQuestion
from reelfactory.domain.profile import PICTURE_CHECK_FILE

CHECK_HEADING = "## Check questions"
FACT_HEADING = "## Fact questions"


@dataclass(frozen=True)
class PictureCheckFile:
    """What the file says: the judging prompt and the two question lists."""

    judging_prompt: str
    check_questions: tuple[PictureQuestion, ...]
    fact_questions: tuple[PictureQuestion, ...]


def read_picture_check_file(text: str) -> tuple[PictureCheckFile, list[str]]:
    """Return the parsed file and a plain line for each problem found (empty when it is fine)."""
    parsed, problems = read_question_file(text, PICTURE_CHECK_FILE, (CHECK_HEADING, FACT_HEADING))
    picture_check = PictureCheckFile(
        judging_prompt=parsed.judging_prompt,
        check_questions=parsed.questions[CHECK_HEADING],
        fact_questions=parsed.questions[FACT_HEADING],
    )
    return picture_check, problems
