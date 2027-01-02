"""`reel export next` through Typer: fake places and channels, a made-up project (B149, B150)."""

import json
import shutil
from pathlib import Path

import pytest
from export_parts import EXPORT_PART
from sample_project import GOOD_LINE, all_fake_settings, build_project
from test_cli_export import NUMBER_PART
from test_cli_export import use_fakes as use_channels
from test_cli_sync import fake_places, public, use_fakes
from typer.testing import CliRunner

from reelfactory.adapters.fakes import FakeChannel
from reelfactory.cli import app
from reelfactory.domain.errors import TemporaryError
from reelfactory.domain.export import Account
from reelfactory.domain.insights import ListedVideo, VideoReading, VideoState

runner = CliRunner()
POST = """[facebook]
text = "{text}"

[youtube]
title = "{title}"
description = "A description"
tags = ["one", "two"]
"""


def write_post(reel: Path, title: str) -> None:
    (reel / "post.toml").write_text(POST.format(title=title, text=f"Text of {title}"), "utf-8")


def two_reels(tmp_path: Path) -> Path:
    """Two finished reels, `01-demo` and `02-demo`, each with its own post text; nothing sent."""
    settings = all_fake_settings() + EXPORT_PART + 'youtube_playlist_id = "PL1"\n' + NUMBER_PART
    brief = build_project(tmp_path, [GOOD_LINE, GOOD_LINE], settings=settings)
    assert runner.invoke(app, ["make", str(brief)]).exit_code == 0
    videos = tmp_path / "videos"
    (videos / "demo").rename(videos / "01-demo")
    shutil.copytree(videos / "01-demo", videos / "02-demo")
    write_post(videos / "01-demo", "Title One")
    write_post(videos / "02-demo", "Title Two")
    return tmp_path


class Places:
    """The fake channels and the fake places (insights) of a run, made fresh for each test."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.youtube = FakeChannel(Account(id="UC1", name="Coffee"))
        self.facebook = FakeChannel(Account(id="PG1", name="Page"))
        self.youtube_reads, self.facebook_reads = fake_places()
        self.youtube_reads.listed["PL1"] = []  # nothing on the channel unless a test says so
        use_channels(monkeypatch, self.youtube, self.facebook)
        use_fakes(monkeypatch, self.youtube_reads, self.facebook_reads)


def hold_as_drafts(places: Places) -> None:
    """After a send the channel knows the video as a draft, as a real place would say."""
    draft = VideoReading(state=VideoState.DRAFT)
    for number in range(1, 3):
        places.youtube_reads.readings[f"fake-{number}"] = draft
        places.facebook_reads.readings[f"fake-{number}"] = draft


def video_files(project: Path) -> dict[str, bytes]:
    """Every file under `videos/` with its bytes, but what a sync is allowed to write."""
    allowed = {"channels.json", "insights.json"}
    return {
        str(path): path.read_bytes()
        for path in sorted((project / "videos").rglob("*"))
        if path.is_file() and path.name not in allowed
    }


def test_b149_exactly_one_reel_is_sent_and_the_next_run_sends_the_following_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = two_reels(tmp_path)
    places = Places(monkeypatch)
    monkeypatch.chdir(project)

    first = runner.invoke(app, ["export", "next", "--youtube", "--facebook"])

    assert first.exit_code == 0, first.output
    assert "youtube: 0 videos read" in first.output  # the sync came first
    assert len(places.youtube.sent) == len(places.facebook.sent) == 1
    assert places.youtube.sent[0].video.parent.parent.name == "01-demo"
    assert (project / "videos" / "01-demo" / "exports.json").exists()
    assert not (project / "videos" / "02-demo" / "exports.json").exists()

    hold_as_drafts(places)
    second = runner.invoke(app, ["export", "next", "--youtube", "--facebook"])

    assert second.exit_code == 0, second.output
    assert [sent.video.parent.parent.name for sent in places.youtube.sent] == [
        "01-demo",
        "02-demo",
    ]


def test_b149_a_failed_sync_sends_nothing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    project = two_reels(tmp_path)
    places = Places(monkeypatch)
    places.facebook_reads.list_fails_with = TemporaryError("Facebook is not answering")
    monkeypatch.chdir(project)

    result = runner.invoke(app, ["export", "next", "--youtube", "--facebook"])

    assert result.exit_code == 3
    assert "facebook: not read: Facebook is not answering" in result.output
    assert "Nothing was sent: the sync did not end well." in result.output
    assert places.youtube.sent == places.facebook.sent == []
    assert not (project / "videos" / "01-demo" / "exports.json").exists()


def test_b149_a_next_reel_that_is_not_ready_sends_nothing_and_names_the_first_ready_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = two_reels(tmp_path)
    (project / "videos" / "01-demo" / "post.toml").unlink()
    places = Places(monkeypatch)
    monkeypatch.chdir(project)

    result = runner.invoke(app, ["export", "next", "--youtube", "--facebook"])

    assert result.exit_code == 2
    assert "Next is #1 01-demo: " in result.output
    assert "The first ready one is #2 02-demo: uv run reel export 02-demo --youtube --facebook" in (
        result.output
    )
    assert places.youtube.sent == places.facebook.sent == []


def test_b149_a_reel_uploaded_by_hand_since_the_last_sync_is_not_sent_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = two_reels(tmp_path)
    places = Places(monkeypatch)
    hand = ListedVideo(video_id="by-hand", text="Title One", link="https://y/hand")
    places.youtube_reads.listed["PL1"] = [hand]
    places.youtube_reads.readings["by-hand"] = public(10)
    monkeypatch.chdir(project)
    assert not (project / "videos" / "channels.json").exists()  # no sync has run yet

    result = runner.invoke(app, ["export", "next", "--youtube"])

    assert result.exit_code == 0, result.output
    assert "1 found now: 01-demo" in result.output
    [record] = json.loads((project / "videos" / "01-demo" / "exports.json").read_text("utf-8"))
    assert record["video_id"] == "by-hand"
    assert [sent.video.parent.parent.name for sent in places.youtube.sent] == ["02-demo"]


def test_b149_only_the_asked_places_are_synced(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = two_reels(tmp_path)
    places = Places(monkeypatch)
    monkeypatch.chdir(project)

    result = runner.invoke(app, ["export", "next", "--youtube"])

    assert result.exit_code == 0, result.output
    assert places.facebook_reads.asked_lists == []
    assert places.facebook_reads.asked == []
    assert places.facebook.sent == []
    assert len(places.youtube.sent) == 1


def test_b149_at_schedules_the_one_reel(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    project = two_reels(tmp_path)
    places = Places(monkeypatch)
    monkeypatch.chdir(project)

    result = runner.invoke(app, ["export", "next", "--youtube", "--at", "2099-01-05 19:00"])

    assert result.exit_code == 0, result.output
    assert len(places.youtube.sent) == 1
    assert places.youtube.sent[0].at is not None
    assert places.youtube.sent[0].at.year == 2099


def test_b149_at_in_the_past_is_refused_and_nothing_is_sent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = two_reels(tmp_path)
    places = Places(monkeypatch)
    monkeypatch.chdir(project)

    result = runner.invoke(app, ["export", "next", "--youtube", "--at", "2020-01-05 19:00"])

    assert result.exit_code == 2
    assert "in the past" in result.output
    assert places.youtube.sent == []


def test_b149_no_place_asked_is_refused_and_nothing_is_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = two_reels(tmp_path)
    places = Places(monkeypatch)
    monkeypatch.chdir(project)

    result = runner.invoke(app, ["export", "next"])

    assert result.exit_code == 2
    assert "say where to send it" in result.output
    assert places.youtube_reads.asked_lists == []


def test_b149_again_with_next_is_refused_and_nothing_is_read_or_written(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = two_reels(tmp_path)
    places = Places(monkeypatch)
    monkeypatch.chdir(project)
    before = video_files(project)

    result = runner.invoke(app, ["export", "next", "--youtube", "--again"])

    assert result.exit_code == 2
    assert "--again cannot be used with next: send that reel by its id" in result.output
    assert places.youtube_reads.asked_lists == []
    assert places.youtube.sent == []
    assert video_files(project) == before
    assert not (project / "videos" / "channels.json").exists()


def test_b150_show_without_next_is_refused_and_nothing_is_read_or_written(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = two_reels(tmp_path)
    places = Places(monkeypatch)
    monkeypatch.chdir(project)
    before = video_files(project)

    result = runner.invoke(app, ["export", "01-demo", "--youtube", "--show"])

    assert result.exit_code == 2
    assert "--show works only with `reel export next`" in result.output
    assert places.youtube.sent == []
    assert video_files(project) == before


def test_b150_show_says_what_would_go_and_sends_and_writes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = two_reels(tmp_path)
    places = Places(monkeypatch)
    monkeypatch.chdir(project)
    before = video_files(project)

    result = runner.invoke(app, ["export", "next", "--youtube", "--facebook", "--show"])

    assert result.exit_code == 0, result.output
    assert "Next: #1 01-demo" in result.output
    assert "YouTube title: Title One" in result.output
    assert "Facebook text starts: Text of Title One" in result.output
    assert "Places: youtube and facebook" in result.output
    assert "As a draft" in result.output
    assert "01-demo-thumbnail.png (it would be made" in result.output
    assert result.output.rstrip().endswith(
        "Nothing was sent. To send it: uv run reel export next --youtube --facebook"
    )
    assert places.youtube.sent == places.facebook.sent == []
    assert places.youtube.thumbnails == places.facebook.thumbnails == []
    assert video_files(project) == before  # no thumbnail and no send record
    assert not list((project / "videos" / "01-demo" / "output").glob("*thumbnail*"))


def test_b150_show_with_at_names_the_time_and_repeats_it_in_the_command(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = two_reels(tmp_path)
    Places(monkeypatch)
    monkeypatch.chdir(project)

    result = runner.invoke(
        app, ["export", "next", "--youtube", "--show", "--at", "2099-01-05 19:00"]
    )

    assert result.exit_code == 0, result.output
    assert "Scheduled for 2099-01-05 19:00" in result.output
    assert '--youtube --at "2099-01-05 19:00"' in result.output


def test_b150_show_names_the_problem_a_real_send_would_and_exits_2(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = two_reels(tmp_path)
    places = Places(monkeypatch)
    places.youtube.account = Account(id="UC9", name="Someone else")
    monkeypatch.chdir(project)

    result = runner.invoke(app, ["export", "next", "--youtube", "--show"])

    assert result.exit_code == 2
    assert "Nothing was sent:" in result.output
    assert "belongs to Someone else" in result.output


def test_b150_show_after_a_failed_sync_sends_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = two_reels(tmp_path)
    places = Places(monkeypatch)
    places.youtube_reads.list_fails_with = TemporaryError("YouTube is not answering")
    monkeypatch.chdir(project)

    result = runner.invoke(app, ["export", "next", "--youtube", "--show"])

    assert result.exit_code == 3
    assert "Nothing was sent: the sync did not end well." in result.output


def test_b149_when_nothing_is_left_it_says_so_and_sends_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = two_reels(tmp_path)
    places = Places(monkeypatch)
    monkeypatch.chdir(project)
    for _ in range(2):
        assert runner.invoke(app, ["export", "next", "--youtube"]).exit_code == 0
        hold_as_drafts(places)
    sent_before = len(places.youtube.sent)

    result = runner.invoke(app, ["export", "next", "--youtube"])

    assert result.exit_code == 0
    assert "Nothing left to publish on youtube." in result.output
    assert len(places.youtube.sent) == sent_before == 2
