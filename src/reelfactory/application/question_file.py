"""Split a profile prompt file into its judging prompt and its lists of questions.

A prompt file such as `prompts/picture-check.md` holds a judging prompt, plus lists of questions
under fixed `## ` headings, one question per `- ` line (README decisions 79, 94). The headings are
format words, like `## Scene N` in a brief; the questions themselves are in whatever language the
profile uses. Each file says which headings it knows; this one reader serves them all.
"""

from collections.abc import Mapping
from dataclasses import dataclass

SECTION_START = "## "


@dataclass(frozen=True)
class QuestionFile:
    """What a file says: the judging prompt, and the questions under each known heading."""

    judging_prompt: str
    questions: Mapping[str, tuple[str, ...]]


def read_question_file(
    text: str, file_name: str, headings: tuple[str, ...]
) -> tuple[QuestionFile, list[str]]:
    """Return the parsed file and a plain line for each problem found (empty when it is fine).

    `file_name` only names the file in the problem lines. Any other `## ` heading, and every
    line outside a known heading, belongs to the judging prompt.
    """
    judging_lines: list[str] = []
    questions: dict[str, list[str]] = {heading: [] for heading in headings}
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
            question = stripped.removeprefix("-").strip()
            if question:
                questions[section].append(question)
            else:
                problems.append(f"{file_name}, under '{section}': empty question '-'")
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
