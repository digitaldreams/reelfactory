"""Turn a Pydantic validation error into plain "where, reason" pairs.

The brief reader and the profile loader both show problems to a human, so neither prints
Pydantic's own text. A caller may give its own wording for some error types.
"""

from collections.abc import Mapping

from pydantic import ValidationError

VALUE_ERROR_PREFIX = "Value error, "


def plain_problems(
    error: ValidationError, reasons: Mapping[str, str] | None = None
) -> list[tuple[str, str]]:
    """Return one (where, reason) pair per problem; `where` is empty for a whole-object problem.

    `reasons` maps a Pydantic error type (such as "missing") to the wording to use instead.
    """
    own_wording = reasons or {}
    pairs: list[tuple[str, str]] = []
    for problem in error.errors():
        where = ".".join(str(part) for part in problem["loc"] if part != "[key]")
        reason = own_wording.get(problem["type"])
        if reason is None:
            reason = problem["msg"].removeprefix(VALUE_ERROR_PREFIX)
        pairs.append((where, reason))
    return pairs
