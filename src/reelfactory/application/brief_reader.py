"""Read the text of a `brief.md` into a Brief.

A small strict reader: every problem it finds is collected, each naming the field as written and
its scene, and raised together as one BriefWrongError. It works on text only; reading the file
is the project files port's job. Field names are English and exact; values may be in any language.
"""

import re
import tomllib
import unicodedata
from dataclasses import dataclass, field

from pydantic import ValidationError

from reelfactory.domain.brief import Brief, Scene, Transition
from reelfactory.domain.errors import BriefWrongError

FRONT_MATTER_FENCE = "+++"
SUPPORTED_SCHEMA = 1
VALUE_ERROR_PREFIX = "Value error, "
FRONT_MATTER_KEYS = ("schema", "id", "profile", "title")

# Field name as written in the brief -> field of the domain Scene.
SCENE_FIELDS = {
    "Line": "line",
    "Mood": "mood",
    "Picture": "picture",
    "Image": "image",
    "Backup": "backup",
    "Must show": "must_show",
    "Camera": "camera",
    "Motion": "motion",
    "Text": "labels",
    "Sound": "sounds",
    "Transition": "transition",
}
REPEATABLE_FIELDS = frozenset({"Must show", "Text", "Sound"})
CUED_FIELDS = frozenset({"Text", "Sound"})
FACTS_HEADING = "Facts and sources"
FACTS_HEADER = ("Claim", "Source", "Sure?")

CUE_SEPARATOR = " @ "
SCENE_HEADING = re.compile(r"^## Scene ([0-9]+)$")
FIELD_LINE = re.compile(r"^- ([^:]+):(.*)$")
SECONDS_CUE = re.compile(r"^([0-9]+(?:\.[0-9]+)?)s$")
LOOKS_LIKE_SECONDS = re.compile(r"^[-+]?[0-9.]+\s*s$")
TABLE_SEPARATOR_CELL = re.compile(r"^:?-+:?$")


@dataclass
class _SceneDraft:
    """The lines of one `## Scene N` section, before they are checked and turned into a Scene.

    `seen` holds every known field name that was written, even with an empty value, so a field
    that was written badly is not also reported as missing. `problems` are this scene's own.
    """

    number: int
    fields: dict[str, list[str]] = field(default_factory=dict)
    seen: set[str] = field(default_factory=set)
    problems: list[str] = field(default_factory=list)

    @property
    def name(self) -> str:
        return f"Scene {self.number}"


def read_brief(text: str) -> Brief:
    """Turn the text of a brief into a Brief, or raise BriefWrongError with every problem."""
    return _BriefReader().read(text)


class _BriefReader:
    def __init__(self) -> None:
        self._problems: list[str] = []

    def read(self, text: str) -> Brief:
        lines = text.splitlines()
        front_matter, body = self._split_front_matter(lines)
        front = self._read_front_matter(front_matter) if front_matter is not None else {}
        scenes, fact_lines = self._read_body(body)
        facts = self._read_facts(fact_lines)
        if not scenes and not self._problems:
            self._problems.append("the brief has no scenes")
        if self._problems:
            raise BriefWrongError(self._problems)
        return Brief.model_validate({**front, "scenes": scenes, "facts": facts})

    # --- front matter ---

    def _split_front_matter(self, lines: list[str]) -> tuple[str | None, list[str]]:
        if not lines or lines[0].strip() != FRONT_MATTER_FENCE:
            self._problems.append("front matter is missing: the brief must start with a +++ line")
            return None, lines
        for index in range(1, len(lines)):
            if lines[index].strip() == FRONT_MATTER_FENCE:
                return "\n".join(lines[1:index]), lines[index + 1 :]
        self._problems.append("front matter is not closed: a second +++ line is missing")
        return None, []

    def _read_front_matter(self, front_matter: str) -> dict[str, object]:
        try:
            values: dict[str, object] = tomllib.loads(front_matter)
        except tomllib.TOMLDecodeError as error:
            self._problems.append(f"front matter is not valid TOML: {error}")
            return {}
        for key in values:
            if key not in FRONT_MATTER_KEYS:
                self._problems.append(f"front matter: unknown key '{key}'")
        for key in FRONT_MATTER_KEYS:
            self._check_front_matter_key(key, values)
        return values

    def _check_front_matter_key(self, key: str, values: dict[str, object]) -> None:
        if key not in values:
            self._problems.append(f"front matter: missing key '{key}'")
        elif key == "schema":
            version = values[key]
            if (
                not isinstance(version, int)
                or isinstance(version, bool)
                or version != SUPPORTED_SCHEMA
            ):
                self._problems.append(
                    f"front matter: schema {values[key]!r} is not supported, "
                    f"only {SUPPORTED_SCHEMA}"
                )
        else:
            value = values[key]
            if not isinstance(value, str) or not value.strip():
                self._problems.append(f"front matter: '{key}' must be non-empty text in quotes")

    # --- scenes ---

    def _read_body(self, body: list[str]) -> tuple[list[Scene], list[str]]:
        scenes: list[Scene] = []
        fact_lines: list[str] = []
        seen_numbers: set[int] = set()
        draft: _SceneDraft | None = None
        in_facts = False

        for raw in body:
            line = raw.strip()
            if not line:
                continue
            if line.startswith("#"):
                self._finish_scene(draft, scenes)
                draft, in_facts = None, False
                scene_match = SCENE_HEADING.match(line)
                if scene_match:
                    number = int(scene_match.group(1))
                    if number in seen_numbers:
                        self._problems.append(f"Scene {number} appears more than once")
                    else:
                        seen_numbers.add(number)
                        draft = _SceneDraft(number)
                elif line == f"## {FACTS_HEADING}":
                    in_facts = True
                else:
                    self._problems.append(
                        f"unknown section '{line}': only '## Scene N' and "
                        f"'## {FACTS_HEADING}' are allowed"
                    )
            elif in_facts:
                fact_lines.append(line)
            elif draft is not None:
                self._read_scene_line(draft, line)
            else:
                self._problems.append(f"line outside any section: '{line}'")
        self._finish_scene(draft, scenes)
        return scenes, fact_lines

    def _finish_scene(self, draft: _SceneDraft | None, scenes: list[Scene]) -> None:
        """Check the finished scene, keep its problems, and add it to `scenes` when it is sound."""
        if draft is None:
            return
        scene = self._build_scene(draft)
        self._problems.extend(draft.problems)
        if scene is not None:
            scenes.append(scene)

    def _read_scene_line(self, draft: _SceneDraft, line: str) -> None:
        match = FIELD_LINE.match(line)
        if match is None:
            draft.problems.append(f"{draft.name}: not a '- Field: value' line: '{line}'")
            return
        name, value = match.group(1).strip(), match.group(2).strip()
        if name not in SCENE_FIELDS:
            draft.problems.append(f"{draft.name}: unknown field '{name}'")
            return
        already_given = name in draft.seen
        draft.seen.add(name)
        if not value:
            draft.problems.append(f"{draft.name}: field '{name}' is empty")
        elif already_given and name not in REPEATABLE_FIELDS:
            draft.problems.append(f"{draft.name}: field '{name}' is given more than once")
        else:
            draft.fields.setdefault(name, []).append(value)

    def _build_scene(self, draft: _SceneDraft) -> Scene | None:
        """Turn the draft into a Scene, adding every problem found to the draft's problems."""
        if "Line" not in draft.seen:
            draft.problems.append(f"{draft.name}: missing field 'Line'")
        if len(draft.seen & {"Picture", "Image"}) != 1:
            draft.problems.append(f"{draft.name}: a scene needs exactly one of picture or image")
        values: dict[str, object] = {"number": draft.number}
        for name, items in draft.fields.items():
            key = SCENE_FIELDS[name]
            if name in CUED_FIELDS:
                values[key] = [self._timed_item(draft, name, item) for item in items]
            elif name == "Must show":
                values[key] = tuple(items)
            elif name == "Transition":
                values[key] = self._transition(draft, items[0])
            else:
                values[key] = items[0]
        if draft.problems:
            return None
        return self._validated_scene(draft, values)

    def _timed_item(self, draft: _SceneDraft, name: str, item: str) -> dict[str, object]:
        # The leading space lets a cue with no text before it (`@ abroad`) still find its separator.
        text, separator, cue = f" {item}".rpartition(CUE_SEPARATOR)
        if not separator:
            return {"text": item}
        text, cue = text.strip(), cue.strip()
        where = f"{draft.name}: field '{name}' ('{item}')"
        line = draft.fields["Line"][0] if "Line" in draft.fields else None
        in_line = line is not None and _words_in(line, cue)
        seconds = SECONDS_CUE.match(cue)
        if not text or not cue:
            draft.problems.append(
                f"{where}: a cue needs a text before it and a word or seconds after it"
            )
        elif seconds and in_line:
            draft.problems.append(
                f"{where}: cue '{cue}' is ambiguous, it looks like seconds but is also a word "
                f"of the line; cue a neighbouring word or write a time such as 2s"
            )
        elif seconds:
            return {"text": text, "cue_seconds": float(seconds.group(1))}
        elif LOOKS_LIKE_SECONDS.match(cue):
            draft.problems.append(f"{where}: cue '{cue}' is not seconds, write for example 0.2s")
        elif line is None:
            return {"text": text, "cue_word": cue}  # the missing Line is reported already
        elif not in_line:
            draft.problems.append(f"{where}: cue word '{cue}' is not in the line")
        else:
            return {"text": text, "cue_word": cue}
        return {"text": item}

    def _transition(self, draft: _SceneDraft, value: str) -> str:
        if value != Transition.DISSOLVE.value:
            draft.problems.append(
                f"{draft.name}: field 'Transition' has unknown value '{value}', write dissolve"
            )
        return value

    def _validated_scene(self, draft: _SceneDraft, values: dict[str, object]) -> Scene | None:
        try:
            return Scene.model_validate(values)
        except ValidationError as error:
            for problem in error.errors():
                where = ".".join(str(part) for part in problem["loc"])
                message = problem["msg"].removeprefix(VALUE_ERROR_PREFIX)
                prefix = f"{draft.name}: {where}: " if where else f"{draft.name}: "
                draft.problems.append(f"{prefix}{message}")
            return None

    # --- facts ---

    def _read_facts(self, fact_lines: list[str]) -> list[dict[str, str]]:
        if not fact_lines:
            return []
        header, *rest = [_table_cells(line) for line in fact_lines]
        if tuple(header) != FACTS_HEADER:
            self._problems.append(
                f"{FACTS_HEADING}: the header must be '| {' | '.join(FACTS_HEADER)} |'"
            )
            return []
        if not rest or not all(TABLE_SEPARATOR_CELL.match(cell) for cell in rest[0]):
            self._problems.append(
                f"{FACTS_HEADING}: the line under the header must be '|---|---|---|'"
            )
            return []
        return [fact for row in rest[1:] if (fact := self._fact(row)) is not None]

    def _fact(self, cells: list[str]) -> dict[str, str] | None:
        if len(cells) != len(FACTS_HEADER):
            self._problems.append(
                f"{FACTS_HEADING}: a row has {len(cells)} cells, expected {len(FACTS_HEADER)}"
            )
            return None
        claim, source, sure = cells
        if not claim:
            self._problems.append(f"{FACTS_HEADING}: a row has an empty Claim")
            return None
        return {"claim": claim, "source": source, "sure": sure}


def _table_cells(line: str) -> list[str]:
    inner = line.strip().removeprefix("|").removesuffix("|")
    return [cell.strip() for cell in inner.split("|")]


def _words_in(line: str, cue: str) -> bool:
    """True when the cue's words appear in the line as a run of whole words.

    Words are split on whitespace and stripped of punctuation by Unicode category, with no
    lowercasing, so it works for any language (Bangla `।` counts as punctuation). Text is put in
    Unicode NFC form first, so letters typed as one code point or as letter plus nukta (Bangla
    ড় and য়) compare equal.
    """
    line_words = _words(line)
    cue_words = _words(cue)
    if not cue_words:
        return False
    size = len(cue_words)
    return any(line_words[start : start + size] == cue_words for start in range(len(line_words)))


def _words(text: str) -> list[str]:
    stripped = (_strip_punctuation(token) for token in unicodedata.normalize("NFC", text).split())
    return [word for word in stripped if word]


def _strip_punctuation(token: str) -> str:
    start, end = 0, len(token)
    while start < end and unicodedata.category(token[start]).startswith("P"):
        start += 1
    while end > start and unicodedata.category(token[end - 1]).startswith("P"):
        end -= 1
    return token[start:end]
