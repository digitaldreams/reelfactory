"""Writing the reel's page with fakes: the files, the drawer and the exit codes (B143)."""

from pathlib import Path

from detail_parts import FOLDER, NOW, ROOT, Reel

from reelfactory.adapters.fakes import FakeClock, FakeProjectFiles, FakeReelPageDrawer
from reelfactory.application.reel_detail_write import DetailWritten, write_reel_detail
from reelfactory.domain.errors import UnknownError
from reelfactory.domain.exit_codes import ExitCode
from reelfactory.domain.reel_detail import ReelDetail
from reelfactory.ports.reel_page import ReelPageDrawer

PAGE = FOLDER / "detail.html"


class FailingDrawer:
    def draw(self, detail: ReelDetail) -> str:
        raise UnknownError("the template is broken")


class UnreadableDrawer:
    def draw(self, detail: ReelDetail) -> str:
        raise OSError("permission denied")


class FullDisk(FakeProjectFiles):
    def write_text(self, video_folder: Path, path: Path, text: str) -> None:
        raise OSError("no space left")


def run(reel: Reel, video_id: str = "demo", drawer: ReelPageDrawer | None = None) -> DetailWritten:
    reel.save()
    return write_reel_detail(
        video_id,
        reel.files,
        reel.store,
        FakeClock(NOW),
        drawer or FakeReelPageDrawer(),
    )


def test_b143_the_drawn_page_is_written_as_detail_html_and_named() -> None:
    reel = Reel()

    written = run(reel)

    assert written.outcome.exit_code is ExitCode.BUILT_CLEAN
    assert written.page == PAGE
    assert str(PAGE) in written.outcome.message
    assert reel.files.files[PAGE].decode().startswith("Fake page of demo")


def test_b143_no_such_reel_is_exit_2_and_nothing_is_written() -> None:
    reel = Reel()
    before = dict(reel.files.files)

    written = run(reel, "nope")

    assert written.outcome.exit_code is ExitCode.BRIEF_WRONG
    assert "nope" in written.outcome.message
    assert written.page is None
    assert reel.files.files == before


def test_b143_a_drawer_that_fails_is_exit_3_and_nothing_is_written() -> None:
    reel = Reel()
    before = dict(reel.files.files)

    written = run(reel, drawer=FailingDrawer())

    assert written.outcome.exit_code is ExitCode.STOPPED_BY_ERROR
    assert "the template is broken" in written.outcome.message
    assert written.page is None
    assert reel.files.files == before


def test_b143_a_page_that_cannot_be_written_is_exit_3() -> None:
    reel = Reel()
    reel.files = FullDisk(ROOT, reel.files.files)

    written = run(reel)

    assert written.outcome.exit_code is ExitCode.STOPPED_BY_ERROR
    assert "no space left" in written.outcome.message
    assert "detail.html could not be written" in written.outcome.message
    assert written.page is None


def test_b143_a_file_that_cannot_be_read_is_not_told_as_a_write_fault() -> None:
    written = run(Reel(), drawer=UnreadableDrawer())

    assert written.outcome.exit_code is ExitCode.STOPPED_BY_ERROR
    assert "permission denied" in written.outcome.message
    assert "could not be read" in written.outcome.message
    assert "could not be written" not in written.outcome.message
