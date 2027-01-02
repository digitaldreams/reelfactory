"""`reel detail` through Typer on a made-up project: the page, the browser, the codes (B143)."""

import webbrowser
from pathlib import Path

import pytest
from sample_project import GOOD_LINE, all_fake_settings, build_project
from typer.testing import CliRunner

from reelfactory.cli import app

runner = CliRunner()


def made_project(tmp_path: Path) -> Path:
    """A project with video `demo` built by `reel make` (every tool a fake)."""
    brief = build_project(tmp_path, [GOOD_LINE, GOOD_LINE], settings=all_fake_settings())
    assert runner.invoke(app, ["make", str(brief)]).exit_code == 0
    return tmp_path


def listing(project: Path) -> dict[Path, tuple[int, int]]:
    """Every file under the project with its size and modification time."""
    return {
        path.relative_to(project): (path.stat().st_size, path.stat().st_mtime_ns)
        for path in sorted(project.rglob("*"))
        if path.is_file()
    }


def test_b143_writes_the_page_opens_it_and_exits_0(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, opened_links: list[str]
) -> None:
    project = made_project(tmp_path)
    monkeypatch.chdir(project)

    result = runner.invoke(app, ["detail", "demo"])

    page = (project / "videos" / "demo" / "detail.html").resolve()
    assert result.exit_code == 0
    assert str(page) in result.output
    assert "Coffee hills" in page.read_text(encoding="utf-8")
    assert opened_links == [page.as_uri()]


def test_b143_a_browser_that_does_not_open_still_exits_0_and_prints_the_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = made_project(tmp_path)
    monkeypatch.chdir(project)
    monkeypatch.setattr(webbrowser, "open", lambda _address: False)

    result = runner.invoke(app, ["detail", "demo"])

    page = (project / "videos" / "demo" / "detail.html").resolve()
    assert result.exit_code == 0
    assert str(page) in result.output
    assert "open this file by hand" in result.output


def test_b143_a_browser_that_raises_still_exits_0(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = made_project(tmp_path)
    monkeypatch.chdir(project)

    def fails(_address: str) -> bool:
        raise webbrowser.Error("no browser")

    monkeypatch.setattr(webbrowser, "open", fails)

    result = runner.invoke(app, ["detail", "demo"])

    assert result.exit_code == 0
    assert "open this file by hand" in result.output


def test_b143_a_reel_that_is_not_there_exits_2_and_writes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, opened_links: list[str]
) -> None:
    project = made_project(tmp_path)
    monkeypatch.chdir(project)
    before = listing(project)

    result = runner.invoke(app, ["detail", "nope"])

    assert result.exit_code == 2
    assert "nope" in result.output
    assert listing(project) == before
    assert opened_links == []


def test_b143_a_broken_job_file_exits_3_and_writes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, opened_links: list[str]
) -> None:
    project = made_project(tmp_path)
    (project / "videos" / "demo" / "job.json").write_text("{ not a job", encoding="utf-8")
    monkeypatch.chdir(project)
    before = listing(project)

    result = runner.invoke(app, ["detail", "demo"])

    assert result.exit_code == 3
    assert "not written" in result.output
    assert listing(project) == before
    assert opened_links == []


def test_b143_a_second_run_replaces_the_page(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = made_project(tmp_path)
    monkeypatch.chdir(project)
    page = project / "videos" / "demo" / "detail.html"
    assert runner.invoke(app, ["detail", "demo"]).exit_code == 0
    first = page.read_text(encoding="utf-8")
    brief = project / "videos" / "demo" / "brief.md"
    brief.write_text(brief.read_text(encoding="utf-8") + "\nA new note.\n", encoding="utf-8")

    result = runner.invoke(app, ["detail", "demo"])

    assert result.exit_code == 0
    assert page.read_text(encoding="utf-8") != first
    assert sorted(path.name for path in page.parent.glob("detail*")) == ["detail.html"]


def test_b143_no_other_file_changes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    project = made_project(tmp_path)
    monkeypatch.chdir(project)
    before = listing(project)

    assert runner.invoke(app, ["detail", "demo"]).exit_code == 0
    assert runner.invoke(app, ["detail", "demo"]).exit_code == 0

    after = listing(project)
    page = Path("videos") / "demo" / "detail.html"
    assert set(after) - set(before) == {page}
    assert {path: value for path, value in after.items() if path != page} == before
