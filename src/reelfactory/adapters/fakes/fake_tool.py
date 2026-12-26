"""What every tool fake shares: it records its calls, can fail on demand, and counts releases."""

from dataclasses import dataclass
from pathlib import Path

from reelfactory.domain.errors import TemporaryError, ToolNotReadyError


@dataclass(frozen=True)
class Call:
    """One work call a fake was asked: the method name and the arguments that matter.

    In a list shared by several fakes the method name tells who was called
    (`generate` is the image generator, `answer_yes_no` the vision model).
    """

    method: str
    arguments: tuple[object, ...]


class FakeTool:
    """Base of the tool fakes, so a test can set up a failure and then check what happened.

    `calls` holds the work calls in order (not `check_ready` or `release`).
    `shared_calls`, when given, is one list several fakes append to, so a test sees the order of
    calls across tools (B24). A `release` is noted there too, as a call named `release` whose one
    argument is the fake's class name, so a test sees which tool let go and when (README 145).
    `release_count` counts how many times `release()` was called.
    `not_ready` (a profile option) is a fix hint: the fake then starts out not ready, so a
    profile can show `reel doctor` a stopped tool.
    """

    def __init__(
        self, not_ready: str | None = None, *, shared_calls: list[Call] | None = None
    ) -> None:
        if not_ready is not None and not isinstance(not_ready, str):
            raise ValueError("option 'not_ready' must be text, the fix hint")
        self.calls: list[Call] = []
        self._shared_calls = shared_calls
        self.release_count = 0
        self._fix_hint: str | None = not_ready
        self._queued_failures: list[TemporaryError | ToolNotReadyError] = []

    def set_not_ready(self, fix_hint: str) -> None:
        """From now on `check_ready` raises ToolNotReadyError with this hint."""
        self._fix_hint = fix_hint

    def fail_next(self, error: TemporaryError | ToolNotReadyError) -> None:
        """Queue an error for the next work call. Several queued errors come out in order."""
        self._queued_failures.append(error)

    def check_ready(self) -> None:
        if self._fix_hint is not None:
            raise ToolNotReadyError("the fake tool is not ready", self._fix_hint)

    def release(self) -> None:
        self.release_count += 1
        if self._shared_calls is not None:
            self._shared_calls.append(Call("release", (type(self).__name__,)))

    def _start_work(self, method: str, *arguments: object) -> None:
        """Record the call, then raise the next queued error if there is one."""
        call = Call(method, arguments)
        self.calls.append(call)
        if self._shared_calls is not None:
            self._shared_calls.append(call)
        if self._queued_failures:
            raise self._queued_failures.pop(0)


class FakeMaker(FakeTool):
    """A fake tool whose answer can be "I made nothing" (README 32): voice and image generator.

    `make_nothing=True` (a profile option) makes every call make nothing, to force a failure.
    """

    def __init__(
        self,
        make_nothing: bool = False,
        not_ready: str | None = None,
        *,
        shared_calls: list[Call] | None = None,
    ) -> None:
        super().__init__(not_ready, shared_calls=shared_calls)
        if not isinstance(make_nothing, bool):
            raise ValueError("option 'make_nothing' must be true or false")
        self._always_makes_nothing = make_nothing
        self._makes_nothing_for = 0
        self._makes_nothing_for_paths: set[Path] = set()

    def make_nothing_next(self, times: int = 1) -> None:
        """For the next `times` calls write nothing and answer False."""
        self._makes_nothing_for = times

    def make_nothing_for(self, path: Path) -> None:
        """Make nothing whenever this output file is asked for."""
        self._makes_nothing_for_paths.add(path)

    def _makes_nothing_now(self, output_path: Path | None = None) -> bool:
        """True when this call must make nothing; counts the call off."""
        if self._always_makes_nothing:
            return True
        if output_path in self._makes_nothing_for_paths:
            return True
        if self._makes_nothing_for <= 0:
            return False
        self._makes_nothing_for -= 1
        return True
