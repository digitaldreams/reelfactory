"""`reel sync` through Typer, with fake places and a made-up project, no network (B144-B146)."""

import json
from collections.abc import Callable
from pathlib import Path

import pytest
from export_parts import EXPORT_PART
from sample_project import GOOD_LINE, all_fake_settings, build_project
from typer.testing import CliRunner

from reelfactory.adapters.fakes import FakeInsights
from reelfactory.cli import app
from reelfactory.domain.errors import TemporaryError
from reelfactory.domain.export import Account
from reelfactory.domain.insights import ListedVideo, VideoNumbers, VideoReading, VideoState
from reelfactory.domain.post import Destination
from reelfactory.ports.insights import Insights
from reelfactory.wiring import insights as insights_wiring

runner = CliRunner()
POST_TOML = """[facebook]
text = "Words"

[youtube]
title = "Exact title"
description = "D"
tags = ["one"]
"""


def made_project(tmp_path: Path) -> Path:
    """A project with video `demo` built on fakes, a `post.toml` and a playlist id."""
    settings = all_fake_settings() + EXPORT_PART + 'youtube_playlist_id = "PL1"\n'
    brief = build_project(tmp_path, [GOOD_LINE, GOOD_LINE], settings=settings)
    assert runner.invoke(app, ["make", str(brief)]).exit_code == 0
    (tmp_path / "videos" / "demo" / "post.toml").write_text(POST_TOML, encoding="utf-8")
    return tmp_path


def public(views: int) -> VideoReading:
    return VideoReading(state=VideoState.PUBLIC, numbers=VideoNumbers(views=views))


def use_fakes(
    monkeypatch: pytest.MonkeyPatch, youtube: FakeInsights, facebook: FakeInsights
) -> None:
    def builder(place: FakeInsights) -> Callable[[Path], Insights]:
        return lambda _root: place

    monkeypatch.setitem(insights_wiring.INSIGHTS_BUILDERS, Destination.YOUTUBE, builder(youtube))
    monkeypatch.setitem(insights_wiring.INSIGHTS_BUILDERS, Destination.FACEBOOK, builder(facebook))


def fake_places() -> tuple[FakeInsights, FakeInsights]:
    youtube = FakeInsights(Account(id="UC1", name="Coffee"), {"yt9": public(10)})
    youtube.listed["PL1"] = [ListedVideo(video_id="yt9", text="Exact title", link="https://y/9")]
    facebook = FakeInsights(Account(id="PG1", name="Page"))
    return youtube, facebook


def test_b144_b145_b146_sync_finds_the_reel_and_saves_the_cache(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = made_project(tmp_path)
    use_fakes(monkeypatch, *fake_places())
    monkeypatch.chdir(project)

    result = runner.invoke(app, ["sync"])

    assert result.exit_code == 0
    assert "youtube: 1 video read, 1 is our reel (1 found now: demo)" in result.output
    records = json.loads((project / "videos" / "demo" / "exports.json").read_text("utf-8"))
    assert [r["video_id"] for r in records] == ["yt9"]
    cache = json.loads((project / "videos" / "channels.json").read_text("utf-8"))
    assert set(cache["places"]) == {"youtube", "facebook"}


def test_b146_a_place_that_fails_exits_3_and_the_other_is_kept(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = made_project(tmp_path)
    youtube, facebook = fake_places()
    facebook.list_fails_with = TemporaryError("Facebook is not answering")
    use_fakes(monkeypatch, youtube, facebook)
    monkeypatch.chdir(project)

    result = runner.invoke(app, ["sync"])

    assert result.exit_code == 3
    assert "facebook: not read: Facebook is not answering" in result.output
    cache = json.loads((project / "videos" / "channels.json").read_text("utf-8"))
    assert set(cache["places"]) == {"youtube"}


def test_b144_a_page_without_a_playlist_id_exits_2(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = all_fake_settings() + EXPORT_PART
    brief = build_project(tmp_path, [GOOD_LINE, GOOD_LINE], settings=settings)
    assert runner.invoke(app, ["make", str(brief)]).exit_code == 0
    use_fakes(monkeypatch, *fake_places())
    monkeypatch.chdir(tmp_path)

    result = runner.invoke(app, ["sync"])

    assert result.exit_code == 2
    assert "youtube_playlist_id" in result.output
