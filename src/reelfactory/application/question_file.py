"""Split a profile prompt file into its judging prompt and its lists of questions.

A prompt file such as `prompts/picture-check.md` holds a judging prompt, plus lists of questions
under fixed `## ` headings, one question per `- ` line (README decisions 79, 94). The headings are
format words, like `## Scene N` in a brief; the questions themselves are in whatever language the
profile uses. Each file says which headings it knows; this one reader serves them all.

A question line may say two more things (README 115), in these fixed words:
- `- Can you read any words? (good answer: no)`: "no" is the good answer.
- `- If yes to "Is a hand visible?": Does the hand look natural?`: the question in quotes is asked
  first, and the second one only when the first answer is yes.
"""

import re
from collections.abc import Mapping
from dataclasses import dataclass

from reelfactory.domain.picture_questions import PictureQuestion

SECTION_START = "## "
GOOD_ANSWER_NO = "(good answer: no)"
CONDITION_START = "If yes to"
CONDITION = re.compile(r'If yes to "([^"]+)":\s*(.+)')


@dataclass(frozen=True)
class QuestionFile:
    """What a file says: the judging prompt, and the questions under each known heading."""

    judging_prompt: str
    questions: Mapping[str, tuple[PictureQuestion, ...]]


def read_question_file(
    text: str, file_name: str, headings: tuple[str, ...]
) -> tuple[QuestionFile, list[str]]:
    """Return the parsed file and a plain line for each problem found (empty when it is fine).

    `file_name` only names the file in the problem lines. Any other `## ` heading, and every
    line outside a known heading, belongs to the judging prompt.
    """
    judging_lines: list[str] = []
    questions: dict[str, list[PictureQuestion]] = {heading: [] for heading in headings}
    problems: list[str] = []
    seen: set[str] = set()
    section: str | None = None

    for line in text.splitlines():
        stripped = line.strip()
        if stripped in headings:
            section = stripped
            if section in seen:
                problems.append(f"{file_name}: the heading '{section}' appears twice")
            seen.add(section)
        elif stripped.startswith(SECTION_START):
            section = None
            judging_lines.append(line)
        elif section is None:
            judging_lines.append(line)
        elif not stripped:
            continue
        elif stripped == "-" or stripped.startswith("- "):
            question = _read_question(stripped.removeprefix("-").strip())
            if isinstance(question, PictureQuestion):
                questions[section].append(question)
            else:
                problems.append(f"{file_name}, under '{section}': {question}")
        else:
            problems.append(
                f"{file_name}, under '{section}': "
                f"every line must be a question starting with '- ', found '{stripped}'"
            )

    parsed = QuestionFile(
        judging_prompt="\n".join(judging_lines).strip(),
        questions={heading: tuple(found) for heading, found in questions.items()},
    )
    return parsed, problems


def _read_question(line: str) -> PictureQuestion | str:
    """The question a line asks, or, as plain text, what is wrong with the line."""
    good_answer = not line.endswith(GOOD_ANSWER_NO)
    text = line.removesuffix(GOOD_ANSWER_NO).strip()
    if not text:
        return "empty question '-'"
    if not text.startswith(CONDITION_START):
        return PictureQuestion(text=text, good_answer=good_answer)
    found = CONDITION.fullmatch(text)
    if found is None:
        return f"write it as: - If yes to \"first question?\": second question?, found '{line}'"
    return PictureQuestion(text=found[2], good_answer=good_answer, only_if=found[1])
