"""`reel list` and `reel list --sync` through Typer, with fake places, no network (B147)."""

import json
from pathlib import Path

import pytest
from test_cli_sync import fake_places, made_project, use_fakes
from typer.testing import CliRunner

from reelfactory.cli import app
from reelfactory.domain.errors import TemporaryError

runner = CliRunner()


def numbered_project(tmp_path: Path) -> Path:
    """The sync tests' project with its reel renamed `01-demo`: a reel is listed by its number."""
    project = made_project(tmp_path)
    (project / "videos" / "demo").rename(project / "videos" / "01-demo")
    return project


def test_b147_list_shows_the_reels_without_asking_a_place(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = numbered_project(tmp_path)
    youtube, facebook = fake_places()
    use_fakes(monkeypatch, youtube, facebook)
    monkeypatch.chdir(project)

    result = runner.invoke(app, ["list"])

    assert result.exit_code == 0
    assert "01-demo" in result.output
    assert "youtube: not read yet: run uv run reel sync" in result.output
    assert youtube.asked == []
    assert facebook.asked == []


def test_b147_list_sync_reads_the_places_first_and_shows_what_it_found(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = numbered_project(tmp_path)
    use_fakes(monkeypatch, *fake_places())
    monkeypatch.chdir(project)

    result = runner.invoke(app, ["list", "--sync"])

    assert result.exit_code == 0
    assert "youtube: 1 video read, 1 is our reel (1 found now: 01-demo)" in result.output
    assert "  1  01-demo  youtube  published" in result.output
    assert "youtube: read " in result.output
    assert (project / "videos" / "channels.json").exists()


def test_b147_list_sync_with_a_place_failing_still_shows_the_list_and_exits_3(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = numbered_project(tmp_path)
    youtube, facebook = fake_places()
    facebook.list_fails_with = TemporaryError("Facebook is not answering")
    use_fakes(monkeypatch, youtube, facebook)
    monkeypatch.chdir(project)

    result = runner.invoke(app, ["list", "--sync"])

    assert result.exit_code == 3
    assert "facebook: not read: Facebook is not answering" in result.output
    assert "youtube: read " in result.output
    assert "facebook: not read yet: run uv run reel sync" in result.output
    assert "Next:" in result.output


def test_b147_list_sync_with_a_wrong_setting_exits_2_and_still_shows_the_list(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from export_parts import EXPORT_PART
    from sample_project import GOOD_LINE, all_fake_settings, build_project

    brief = build_project(
        tmp_path, [GOOD_LINE, GOOD_LINE], settings=all_fake_settings() + EXPORT_PART
    )
    assert runner.invoke(app, ["make", str(brief)]).exit_code == 0
    use_fakes(monkeypatch, *fake_places())
    monkeypatch.chdir(tmp_path)

    result = runner.invoke(app, ["list", "--sync"])

    assert result.exit_code == 2
    assert "youtube_playlist_id" in result.output
    assert "Next:" in result.output


def test_b147_list_keeps_a_cache_the_sync_saved(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = numbered_project(tmp_path)
    use_fakes(monkeypatch, *fake_places())
    monkeypatch.chdir(project)
    assert runner.invoke(app, ["sync"]).exit_code == 0
    before = (project / "videos" / "channels.json").read_text("utf-8")

    result = runner.invoke(app, ["list"])

    assert result.exit_code == 0
    assert "01-demo  youtube  published" in result.output
    assert (project / "videos" / "channels.json").read_text("utf-8") == before
    assert json.loads(before)["places"]["youtube"]["videos"][0]["video_id"] == "yt9"
