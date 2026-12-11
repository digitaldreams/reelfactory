"""Split the profile's `prompts/picture-check.md` into the judging prompt and the questions.

The file holds the judging prompt, plus two optional lists under the fixed headings
`## Check questions` and `## Fact questions`, one question per `- ` line (README decision 79).
The headings are format words, like `## Scene N` in a brief; the questions themselves are in
whatever language the profile uses.
"""

from dataclasses import dataclass

from reelfactory.domain.picture_questions import QuestionKind
from reelfactory.domain.profile import PICTURE_CHECK_FILE

CHECK_HEADING = "## Check questions"
FACT_HEADING = "## Fact questions"
SECTION_START = "## "

_KIND_OF_HEADING = {CHECK_HEADING: QuestionKind.CHECK, FACT_HEADING: QuestionKind.FACT}


@dataclass(frozen=True)
class PictureCheckFile:
    """What the file says: the judging prompt and the two question lists."""

    judging_prompt: str
    check_questions: tuple[str, ...]
    fact_questions: tuple[str, ...]


def read_picture_check_file(text: str) -> tuple[PictureCheckFile, list[str]]:
    """Return the parsed file and a plain line for each problem found (empty when it is fine)."""
    judging_lines: list[str] = []
    questions: dict[QuestionKind, list[str]] = {kind: [] for kind in QuestionKind}
    problems: list[str] = []
    seen: set[QuestionKind] = set()
    section: QuestionKind | None = None
    heading = ""

    for line in text.splitlines():
        stripped = line.strip()
        if stripped in _KIND_OF_HEADING:
            section, heading = _KIND_OF_HEADING[stripped], stripped
            if section in seen:
                problems.append(f"{PICTURE_CHECK_FILE}: the heading '{heading}' appears twice")
            seen.add(section)
        elif stripped.startswith(SECTION_START):
            section = None
            judging_lines.append(line)
        elif section is None:
            judging_lines.append(line)
        elif not stripped:
            continue
        elif stripped == "-" or stripped.startswith("- "):
            question = stripped.removeprefix("-").strip()
            if question:
                questions[section].append(question)
            else:
                problems.append(f"{PICTURE_CHECK_FILE}, under '{heading}': empty question '-'")
        else:
            problems.append(
                f"{PICTURE_CHECK_FILE}, under '{heading}': "
                f"every line must be a question starting with '- ', found '{stripped}'"
            )

    parsed = PictureCheckFile(
        judging_prompt="\n".join(judging_lines).strip(),
        check_questions=tuple(questions[QuestionKind.CHECK]),
        fact_questions=tuple(questions[QuestionKind.FACT]),
    )
    return parsed, problems
