"""`reel insights` through Typer, with fake places, a made-up project, no network (B130-B132)."""

import json
import shutil
from collections.abc import Callable
from pathlib import Path

import pytest
from export_parts import EXPORT_PART
from facebook_insights_server import PlayedInsights as PlayedFacebookInsights
from facebook_server import PAGE_TOKEN
from facebook_server import Answer as FacebookAnswer
from google_server import CLIENT_ID, CLIENT_SECRET, REFRESH_TOKEN, Answer
from sample_project import GOOD_LINE, all_fake_settings, build_project
from typer.testing import CliRunner
from youtube_insights_server import PlayedInsights, video_item

from reelfactory.adapters.fakes import FakeInsights, FakeVideoInspector
from reelfactory.cli import app
from reelfactory.domain.errors import UnknownError
from reelfactory.domain.export import Account
from reelfactory.domain.insights import VideoNumbers, VideoReading, VideoState
from reelfactory.domain.inspection import VideoFacts
from reelfactory.domain.post import Destination
from reelfactory.ports.insights import Insights
from reelfactory.wiring import insights as insights_wiring

runner = CliRunner()
BUILD = "output/demo-1.mp4"


def made_project(tmp_path: Path, exported: bool = True) -> Path:
    """A project with video `demo` built on fakes and, when `exported`, sent to both places."""
    brief = build_project(
        tmp_path, [GOOD_LINE, GOOD_LINE], settings=all_fake_settings() + EXPORT_PART
    )
    assert runner.invoke(app, ["make", str(brief)]).exit_code == 0
    folder = tmp_path / "videos" / "demo"
    (folder / BUILD).parent.mkdir(parents=True, exist_ok=True)
    (folder / BUILD).write_bytes(b"video")
    if exported:
        records = [
            {
                "destination": place,
                "build": BUILD,
                "sent_at": "2026-12-29T10:00:00+00:00",
                "scheduled_for": None,
                "video_id": video_id,
                "link": f"https://example.com/{video_id}",
            }
            for place, video_id in [("youtube", "yt1"), ("facebook", "fb1")]
        ]
        (folder / "exports.json").write_text(json.dumps(records), encoding="utf-8")
    return tmp_path


def reading(views: float) -> VideoReading:
    numbers = VideoNumbers.model_validate({"views": views})
    return VideoReading(state=VideoState.PUBLIC, numbers=numbers)


def use_youtube_fake(monkeypatch: pytest.MonkeyPatch) -> None:
    """YouTube and the inspector on fakes, so a test can put another reader on Facebook."""
    youtube = FakeInsights(Account(id="UC1", name="Coffee"), {"yt1": reading(111)})
    monkeypatch.setitem(
        insights_wiring.INSIGHTS_BUILDERS, Destination.YOUTUBE, lambda _root: youtube
    )
    monkeypatch.setattr(
        insights_wiring, "build_video_inspector", lambda: FakeVideoInspector(seconds=20.0)
    )


def use_fakes(
    monkeypatch: pytest.MonkeyPatch,
    youtube: FakeInsights | None = None,
    facebook: FakeInsights | None = None,
    inspector: FakeVideoInspector | None = None,
) -> None:
    def builder(place: FakeInsights) -> Callable[[Path], Insights]:
        return lambda _root: place

    youtube = youtube or FakeInsights(Account(id="UC1", name="Coffee"), {"yt1": reading(111)})
    facebook = facebook or FakeInsights(Account(id="PG1", name="Page"), {"fb1": reading(222)})
    chosen = inspector or FakeVideoInspector(seconds=20.0)
    monkeypatch.setitem(insights_wiring.INSIGHTS_BUILDERS, Destination.YOUTUBE, builder(youtube))
    monkeypatch.setitem(insights_wiring.INSIGHTS_BUILDERS, Destination.FACEBOOK, builder(facebook))
    monkeypatch.setattr(insights_wiring, "build_video_inspector", lambda: chosen)


def test_b130_b131_all_reels_exit_0_with_rows_and_insights_json(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = made_project(tmp_path)
    use_fakes(monkeypatch)
    monkeypatch.chdir(project)

    result = runner.invoke(app, ["insights"])

    assert result.exit_code == 0
    assert "111" in result.output
    assert "222" in result.output
    kept = json.loads((project / "videos" / "demo" / "insights.json").read_text(encoding="utf-8"))
    assert len(kept) == 2


def test_b130_one_reel_by_its_folder_name(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    project = made_project(tmp_path)
    other = project / "videos" / "other"
    shutil.copytree(project / "videos" / "demo", other)
    text = (other / "exports.json").read_text(encoding="utf-8")
    (other / "exports.json").write_text(text.replace("yt1", "yt2"), encoding="utf-8")
    youtube = FakeInsights(Account(id="UC1", name="Coffee"), {"yt1": reading(111)})
    use_fakes(monkeypatch, youtube=youtube)
    monkeypatch.chdir(project)

    result = runner.invoke(app, ["insights", "demo"])

    assert result.exit_code == 0
    assert "demo" in result.output
    assert "other" not in result.output
    assert youtube.asked == [("yt1",)]


def test_b130_nothing_exported_exits_0(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    project = made_project(tmp_path, exported=False)
    use_fakes(monkeypatch)
    monkeypatch.chdir(project)

    result = runner.invoke(app, ["insights"])

    assert result.exit_code == 0
    assert "Nothing was exported yet" in result.output
    assert not (project / "videos" / "demo" / "insights.json").exists()


def test_b132_an_unknown_id_exits_2(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    project = made_project(tmp_path)
    use_fakes(monkeypatch)
    monkeypatch.chdir(project)

    result = runner.invoke(app, ["insights", "nope"])

    assert result.exit_code == 2
    assert "nope" in result.output


def test_b132_a_place_that_fails_exits_3_and_the_other_rows_still_print(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = made_project(tmp_path)
    facebook = FakeInsights(Account(id="PG1", name="Page"))
    facebook.read_fails_with = UnknownError("the Page cannot be reached")
    use_fakes(monkeypatch, facebook=facebook)
    monkeypatch.chdir(project)

    result = runner.invoke(app, ["insights"])

    assert result.exit_code == 3
    assert "111" in result.output
    assert "facebook: not read" in result.output


class BrokenInspector(FakeVideoInspector):
    """An inspector whose ffmpeg fails when it measures."""

    def measure(self, video: Path) -> VideoFacts:
        raise UnknownError("ffmpeg could not read the video")


def test_b132_an_inspector_error_exits_3_in_one_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = made_project(tmp_path)
    use_fakes(monkeypatch, inspector=BrokenInspector())
    monkeypatch.chdir(project)

    result = runner.invoke(app, ["insights"])

    assert result.exit_code == 3
    assert "Insights stopped:" in result.output
    assert "ffmpeg could not read the video" in result.output
    assert len(result.output.strip().splitlines()) == 1
    assert not (project / "videos" / "demo" / "insights.json").exists()


def test_b132_the_real_readers_without_keys_exit_3_each_saying_what_is_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = made_project(tmp_path)
    for name in (
        "YOUTUBE_CLIENT_ID",
        "YOUTUBE_CLIENT_SECRET",
        "YOUTUBE_REFRESH_TOKEN",
        "FACEBOOK_PAGE_TOKEN",
    ):
        monkeypatch.delenv(name, raising=False)  # so nothing here can reach Google or Facebook
    monkeypatch.setattr(insights_wiring, "build_video_inspector", lambda: FakeVideoInspector())
    monkeypatch.chdir(project)

    result = runner.invoke(app, ["insights"])

    assert result.exit_code == 3
    assert "YOUTUBE_CLIENT_ID and YOUTUBE_CLIENT_SECRET not set" in result.output
    assert "no Facebook login" in result.output


def test_b133_the_wiring_reads_the_three_secrets_from_the_env_in_order(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = made_project(tmp_path)
    (project / ".env").write_text(
        f"YOUTUBE_CLIENT_ID={CLIENT_ID}\nYOUTUBE_CLIENT_SECRET={CLIENT_SECRET}\n"
        f"YOUTUBE_REFRESH_TOKEN={REFRESH_TOKEN}\n",
        encoding="utf-8",
    )
    for name in ("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.delenv("FACEBOOK_PAGE_TOKEN", raising=False)
    google = PlayedInsights()
    google.channel_answer = Answer(200, {"items": [{"id": "UC1", "snippet": {"title": "Coffee"}}]})
    google.items["yt1"] = video_item("yt1", views="321")
    addresses = google.addresses

    def build(root: Path) -> Insights:
        return insights_wiring.build_youtube_insights(root, addresses)

    monkeypatch.setitem(insights_wiring.INSIGHTS_BUILDERS, Destination.YOUTUBE, build)
    monkeypatch.setattr(insights_wiring, "build_video_inspector", lambda: FakeVideoInspector())
    monkeypatch.chdir(project)

    result = runner.invoke(app, ["insights"])
    google.stop()

    assert result.exit_code == 3  # only Facebook fails: its token is not in the made-up `.env`
    assert "321" in result.output
    assert "no Facebook login" in result.output
    token_requests = google.asked("/token")  # the played server keeps the form in `query`
    assert token_requests
    for token_request in token_requests:
        assert token_request.query["client_id"] == CLIENT_ID
        assert token_request.query["client_secret"] == CLIENT_SECRET
        assert token_request.query["refresh_token"] == REFRESH_TOKEN


def test_b134_the_wiring_reads_the_page_token_from_the_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = made_project(tmp_path)
    (project / ".env").write_text(f"FACEBOOK_PAGE_TOKEN={PAGE_TOKEN}\n", encoding="utf-8")
    monkeypatch.delenv("FACEBOOK_PAGE_TOKEN", raising=False)
    facebook = PlayedFacebookInsights()
    facebook.me_answer = FacebookAnswer(200, {"id": "PG1", "name": "Page"})
    facebook.states["fb1"] = "published"
    facebook.values["fb1"] = {"fb_reels_total_plays": 654}
    addresses = facebook.addresses

    def build(root: Path) -> Insights:
        return insights_wiring.build_facebook_insights(root, addresses)

    monkeypatch.setitem(insights_wiring.INSIGHTS_BUILDERS, Destination.FACEBOOK, build)
    use_youtube_fake(monkeypatch)
    monkeypatch.chdir(project)

    result = runner.invoke(app, ["insights"])
    facebook.stop()

    assert result.exit_code == 0
    assert "654" in result.output
    assert facebook.requests
    for seen in facebook.requests:
        assert seen.headers["authorization"] == f"OAuth {PAGE_TOKEN}"
    assert PAGE_TOKEN not in result.output
