"""`reel export` through Typer, with fake channels, a made-up project, no network (B120, B122)."""

import json
from collections.abc import Callable
from pathlib import Path

import pytest
from export_parts import EXPORT_PART, POST
from facebook_server import PAGE_TOKEN, UPLOAD_SECRET, PlayedFacebook
from facebook_server import VIDEO_ID as FACEBOOK_VIDEO_ID
from facebook_server import Answer as FacebookAnswer
from google_server import (
    ACCESS_TOKEN,
    CLIENT_ID,
    CLIENT_SECRET,
    REFRESH_TOKEN,
    Answer,
)
from sample_project import GOOD_LINE, all_fake_settings, build_project
from typer.testing import CliRunner
from youtube_server import VIDEO_ID, PlayedYoutube

from reelfactory.adapters.fakes import FakeChannel
from reelfactory.cli import app
from reelfactory.domain.errors import UnknownError
from reelfactory.domain.export import Account
from reelfactory.domain.post import Destination
from reelfactory.domain.profile import ExportSettings
from reelfactory.domain.thumbnail import NumberedThumbnail
from reelfactory.ports.channel import Channel
from reelfactory.wiring import exporting
from reelfactory.wiring.exporting import build_facebook_channel, build_youtube_channel

runner = CliRunner()


def made_project(tmp_path: Path, settings_tail: str = EXPORT_PART) -> Path:
    """A project with one video built by `reel make` (every tool a fake) and a post.toml."""
    brief = build_project(
        tmp_path, [GOOD_LINE, GOOD_LINE], settings=all_fake_settings() + settings_tail
    )
    assert runner.invoke(app, ["make", str(brief)]).exit_code == 0
    (tmp_path / "videos" / "demo" / "post.toml").write_text(POST, encoding="utf-8")
    return tmp_path


def use_fakes(
    monkeypatch: pytest.MonkeyPatch,
    youtube: FakeChannel | None = None,
    facebook: FakeChannel | None = None,
) -> None:
    def builder(channel: FakeChannel) -> Callable[[ExportSettings, str, Path], Channel]:
        def build(_settings: ExportSettings, _language: str, _root: Path) -> Channel:
            return channel

        return build

    youtube = youtube or FakeChannel(Account(id="UC1", name="Coffee"))
    facebook = facebook or FakeChannel(Account(id="PG1", name="Page"))
    monkeypatch.setitem(exporting.CHANNEL_BUILDERS, Destination.YOUTUBE, builder(youtube))
    monkeypatch.setitem(exporting.CHANNEL_BUILDERS, Destination.FACEBOOK, builder(facebook))


def test_b122_export_to_both_exits_0_and_records_each(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = made_project(tmp_path)
    use_fakes(monkeypatch)
    monkeypatch.chdir(project)

    result = runner.invoke(app, ["export", "demo", "--youtube", "--facebook"])

    assert result.exit_code == 0
    assert "youtube: a draft: https://fake.example/video/1" in result.output
    assert "facebook: a draft:" in result.output
    assert "First comment, to paste by hand and pin:" in result.output
    records = json.loads((project / "videos" / "demo" / "exports.json").read_text())
    assert len(records) == 2


def test_b122_a_second_export_is_refused_with_exit_2_until_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = made_project(tmp_path)
    use_fakes(monkeypatch)
    monkeypatch.chdir(project)
    runner.invoke(app, ["export", "demo", "--youtube"])

    refused = runner.invoke(app, ["export", "demo", "--youtube"])
    again = runner.invoke(app, ["export", "demo", "--youtube", "--again"])

    assert refused.exit_code == 2
    assert "Nothing was sent:" in refused.output
    assert "--again" in refused.output
    assert again.exit_code == 0


def test_b120_no_place_asked_exits_2_with_a_clear_message(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(made_project(tmp_path))

    result = runner.invoke(app, ["export", "demo"])

    assert result.exit_code == 2
    assert "say where to send it" in result.output


def test_b120_a_page_without_export_settings_exits_2(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(made_project(tmp_path, settings_tail=""))

    result = runner.invoke(app, ["export", "demo", "--youtube"])

    assert result.exit_code == 2
    assert "no [export] part" in result.output


def test_b120_a_time_in_the_past_exits_2_and_sends_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = made_project(tmp_path)
    youtube = FakeChannel(Account(id="UC1", name="Coffee"))
    use_fakes(monkeypatch, youtube=youtube)
    monkeypatch.chdir(project)

    result = runner.invoke(app, ["export", "demo", "--youtube", "--at", "2020-01-05 19:00"])

    assert result.exit_code == 2
    assert "in the past" in result.output
    assert youtube.sent == []


def test_b122_one_place_failing_exits_3_and_the_other_arrives(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = made_project(tmp_path)
    failing = FakeChannel(Account(id="UC1", name="Coffee"))
    failing.send_fails_with = UnknownError("upload broke")
    use_fakes(monkeypatch, youtube=failing)
    monkeypatch.chdir(project)

    result = runner.invoke(app, ["export", "demo", "--youtube", "--facebook"])

    assert result.exit_code == 3
    assert "youtube: did not arrive: upload broke" in result.output
    assert "facebook: a draft:" in result.output


def test_b122_a_login_of_another_channel_exits_2(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = made_project(tmp_path)
    use_fakes(monkeypatch, youtube=FakeChannel(Account(id="UC9", name="Someone else")))
    monkeypatch.chdir(project)

    result = runner.invoke(app, ["export", "demo", "--youtube"])

    assert result.exit_code == 2
    assert "belongs to Someone else" in result.output


def test_b120_an_unknown_video_exits_2(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(made_project(tmp_path))

    result = runner.invoke(app, ["export", "nothing", "--youtube"])

    assert result.exit_code == 2
    assert "no video folder" in result.output


def test_b122_a_broken_job_file_exits_3_with_nothing_sent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = made_project(tmp_path)
    use_fakes(monkeypatch)
    (project / "videos" / "demo" / "job.json").write_text("{garbage", encoding="utf-8")
    monkeypatch.chdir(project)

    result = runner.invoke(app, ["export", "demo", "--youtube"])

    assert result.exit_code == 3
    assert "Nothing was sent:" in result.output
    assert isinstance(result.exception, SystemExit)


def test_b123_b125_a_whole_export_to_a_played_youtube_through_the_wiring(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, opened_links: list[str]
) -> None:
    project = made_project(tmp_path)
    (project / ".env").write_text(
        f"YOUTUBE_CLIENT_ID={CLIENT_ID}\nYOUTUBE_CLIENT_SECRET={CLIENT_SECRET}\n"
        f"YOUTUBE_REFRESH_TOKEN={REFRESH_TOKEN}\n",
        encoding="utf-8",
    )
    youtube = PlayedYoutube()
    youtube.channel_answer = Answer(200, {"items": [{"id": "UC1", "snippet": {"title": "Coffee"}}]})
    use_played_youtube(monkeypatch, youtube)
    monkeypatch.chdir(project)

    result = runner.invoke(app, ["export", "demo", "--youtube", "--at", "2099-01-05 19:00"])
    youtube.stop()

    assert result.exit_code == 0
    assert f"https://studio.youtube.com/video/{VIDEO_ID}/edit" in result.output
    (session,) = youtube.sessions
    status = session.fields["status"]
    assert isinstance(status, dict)
    assert status["privacyStatus"] == "private"
    assert status["publishAt"].endswith("Z")
    snippet = session.fields["snippet"]
    assert isinstance(snippet, dict)
    assert snippet["defaultAudioLanguage"] == snippet["defaultLanguage"] == "en"
    assert len(youtube.thumbnails) == 1
    assert opened_links == [f"https://studio.youtube.com/video/{VIDEO_ID}/edit"]
    assert (
        bytes(session.data)
        == next((project / "videos" / "demo" / "output").glob("*.mp4")).read_bytes()
    )
    [record] = json.loads((project / "videos" / "demo" / "exports.json").read_text())
    assert record["video_id"] == VIDEO_ID  # B129
    for secret in (CLIENT_ID, CLIENT_SECRET, REFRESH_TOKEN, ACCESS_TOKEN):
        assert secret not in result.output


def test_b125_a_login_of_another_channel_exits_2_and_uploads_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = made_project(tmp_path)
    (project / ".env").write_text(
        f"YOUTUBE_CLIENT_ID={CLIENT_ID}\nYOUTUBE_CLIENT_SECRET={CLIENT_SECRET}\n"
        f"YOUTUBE_REFRESH_TOKEN={REFRESH_TOKEN}\n",
        encoding="utf-8",
    )
    youtube = PlayedYoutube()  # its channel is "UC-made-up", the page names "UC1"
    use_played_youtube(monkeypatch, youtube)
    monkeypatch.chdir(project)

    result = runner.invoke(app, ["export", "demo", "--youtube"])
    youtube.stop()

    assert result.exit_code == 2
    assert "belongs to Café Kolkata" in result.output
    assert youtube.sessions == []


def test_b125_no_login_saved_exits_2_with_the_connect_hint(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = made_project(tmp_path)
    (project / ".env").write_text(
        f"YOUTUBE_CLIENT_ID={CLIENT_ID}\nYOUTUBE_CLIENT_SECRET={CLIENT_SECRET}\n", encoding="utf-8"
    )
    youtube = PlayedYoutube()
    use_played_youtube(monkeypatch, youtube)
    monkeypatch.chdir(project)

    result = runner.invoke(app, ["export", "demo", "--youtube"])
    youtube.stop()

    assert result.exit_code == 2
    assert "reel connect --youtube" in result.output
    assert youtube.requests == []


@pytest.fixture(autouse=True)
def no_keys_from_the_shell(monkeypatch: pytest.MonkeyPatch) -> None:
    """The environment beats `.env`: a real key in the shell must never reach a played server."""
    for name in (
        "YOUTUBE_CLIENT_ID",
        "YOUTUBE_CLIENT_SECRET",
        "YOUTUBE_REFRESH_TOKEN",
        "FACEBOOK_APP_ID",
        "FACEBOOK_APP_SECRET",
        "FACEBOOK_PAGE_TOKEN",
    ):
        monkeypatch.delenv(name, raising=False)


def use_played_youtube(monkeypatch: pytest.MonkeyPatch, youtube: PlayedYoutube) -> None:
    """The real wiring builder, with the played server's addresses instead of Google's."""

    def build(settings: ExportSettings, language: str, root: Path) -> Channel:
        return build_youtube_channel(
            settings, language, root, youtube.addresses, youtube.upload_address
        )

    monkeypatch.setitem(exporting.CHANNEL_BUILDERS, Destination.YOUTUBE, build)


def use_played_facebook(monkeypatch: pytest.MonkeyPatch, facebook: PlayedFacebook) -> None:
    """The real wiring builder, with the played server's addresses instead of Facebook's."""

    def build(settings: ExportSettings, language: str, root: Path) -> Channel:
        return build_facebook_channel(settings, language, root, facebook.addresses)

    monkeypatch.setitem(exporting.CHANNEL_BUILDERS, Destination.FACEBOOK, build)


def page_of_the_settings() -> PlayedFacebook:
    """A played Facebook whose Page is the one the test page's settings name (PG1)."""
    facebook = PlayedFacebook()
    facebook.me_answer = FacebookAnswer(200, {"id": "PG1", "name": "Page"})
    return facebook


def test_b124_b125_a_whole_export_to_a_played_facebook_through_the_wiring(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = made_project(tmp_path)
    (project / ".env").write_text(f"FACEBOOK_PAGE_TOKEN={PAGE_TOKEN}\n", encoding="utf-8")
    facebook = page_of_the_settings()
    use_played_facebook(monkeypatch, facebook)
    monkeypatch.chdir(project)

    result = runner.invoke(app, ["export", "demo", "--facebook"])
    facebook.stop()

    assert result.exit_code == 0
    assert f"https://www.facebook.com/reel/{FACEBOOK_VIDEO_ID}" in result.output
    (finish,) = facebook.finishes()
    assert finish["video_state"] == "DRAFT"
    assert finish["description"] == "Text for Facebook."
    assert finish["is_ai_generated"] == "true"
    assert (
        bytes(facebook.received)
        == next((project / "videos" / "demo" / "output").glob("*.mp4")).read_bytes()
    )
    assert len(json.loads((project / "videos" / "demo" / "exports.json").read_text())) == 1
    for secret in (PAGE_TOKEN, UPLOAD_SECRET):
        assert secret not in result.output


def test_b125_a_login_of_another_page_exits_2_and_uploads_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = made_project(tmp_path)
    (project / ".env").write_text(f"FACEBOOK_PAGE_TOKEN={PAGE_TOKEN}\n", encoding="utf-8")
    facebook = PlayedFacebook()
    facebook.me_answer = FacebookAnswer(
        200, {"id": "9999", "name": "Someone else"}
    )  # the page names PG1
    use_played_facebook(monkeypatch, facebook)
    monkeypatch.chdir(project)

    result = runner.invoke(app, ["export", "demo", "--facebook"])
    facebook.stop()

    assert result.exit_code == 2
    assert "belongs to Someone else" in result.output
    assert facebook.forms == []


def test_b125_no_facebook_login_saved_exits_2_with_the_connect_hint(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = made_project(tmp_path)
    facebook = PlayedFacebook()
    use_played_facebook(monkeypatch, facebook)
    monkeypatch.chdir(project)

    result = runner.invoke(app, ["export", "demo", "--facebook"])
    facebook.stop()

    assert result.exit_code == 2
    assert "reel connect --facebook" in result.output
    assert facebook.requests == []


def test_b124_a_facebook_upload_that_stops_exits_3_with_the_hint_and_no_secret(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = made_project(tmp_path)
    (project / ".env").write_text(f"FACEBOOK_PAGE_TOKEN={PAGE_TOKEN}\n", encoding="utf-8")
    facebook = page_of_the_settings()
    facebook.drop_finish = "before"
    use_played_facebook(monkeypatch, facebook)
    monkeypatch.chdir(project)

    result = runner.invoke(app, ["export", "demo", "--facebook"])
    facebook.stop()

    assert result.exit_code == 3
    assert "look in Meta Business Suite before trying again" in result.output
    assert len(facebook.finishes()) == 1
    assert not (project / "videos" / "demo" / "exports.json").exists()
    for secret in (PAGE_TOKEN, UPLOAD_SECRET):
        assert secret not in result.output


def test_b124_both_places_at_once_each_through_its_played_server(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = made_project(tmp_path)
    (project / ".env").write_text(
        f"YOUTUBE_CLIENT_ID={CLIENT_ID}\nYOUTUBE_CLIENT_SECRET={CLIENT_SECRET}\n"
        f"YOUTUBE_REFRESH_TOKEN={REFRESH_TOKEN}\nFACEBOOK_PAGE_TOKEN={PAGE_TOKEN}\n",
        encoding="utf-8",
    )
    youtube = PlayedYoutube()
    youtube.channel_answer = Answer(200, {"items": [{"id": "UC1", "snippet": {"title": "Coffee"}}]})
    facebook = page_of_the_settings()
    use_played_youtube(monkeypatch, youtube)
    use_played_facebook(monkeypatch, facebook)
    monkeypatch.chdir(project)

    result = runner.invoke(app, ["export", "demo", "--youtube", "--facebook"])
    youtube.stop()
    facebook.stop()

    assert result.exit_code == 0
    assert f"https://studio.youtube.com/video/{VIDEO_ID}/edit" in result.output
    assert f"https://www.facebook.com/reel/{FACEBOOK_VIDEO_ID}" in result.output
    assert len(json.loads((project / "videos" / "demo" / "exports.json").read_text())) == 2


# --- the reel's number on the thumbnail (B135, B136) ---

NUMBER_PART = "\n[thumbnail_number]\nsize = 140\nfrom_right = 60\nfrom_top = 50\n"


def numbered_project(tmp_path: Path) -> Path:
    """The made project, its video folder renamed to start with a number."""
    project = made_project(tmp_path, EXPORT_PART + NUMBER_PART)
    (project / "videos" / "demo").rename(project / "videos" / "7-demo")
    return project


def test_b135_the_numbered_picture_is_made_and_both_places_get_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = numbered_project(tmp_path)
    youtube = FakeChannel(Account(id="UC1", name="Coffee"))
    facebook = FakeChannel(Account(id="PG1", name="Page"))
    use_fakes(monkeypatch, youtube=youtube, facebook=facebook)
    monkeypatch.chdir(project)

    result = runner.invoke(app, ["export", "7-demo", "--youtube", "--facebook"])

    made = project / "videos" / "7-demo" / "output" / "7-demo-thumbnail.png"
    assert result.exit_code == 0
    assert made.is_file()
    assert made.read_bytes().endswith(b"#7")  # the fake maker's mark
    assert [path for _, path in youtube.thumbnails] == [made]
    assert [path for _, path in facebook.thumbnails] == [made]


def test_b135_a_refused_export_writes_no_picture(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = numbered_project(tmp_path)
    use_fakes(monkeypatch, youtube=FakeChannel(Account(id="UC9", name="Someone else")))
    monkeypatch.chdir(project)

    result = runner.invoke(app, ["export", "7-demo", "--youtube"])

    assert result.exit_code == 2
    assert list((project / "videos" / "7-demo" / "output").glob("*thumbnail*")) == []


def test_b135_a_picture_that_cannot_be_made_stops_before_any_upload_with_exit_3(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = numbered_project(tmp_path)
    youtube = FakeChannel(Account(id="UC1", name="Coffee"))
    use_fakes(monkeypatch, youtube=youtube)

    class BrokenMaker:
        def make(self, request: NumberedThumbnail) -> None:
            raise UnknownError(f"the thumbnail {request.output.name} cannot be made: no room")

    monkeypatch.setattr(exporting, "build_thumbnail_maker", lambda _profile: BrokenMaker())
    monkeypatch.chdir(project)

    result = runner.invoke(app, ["export", "7-demo", "--youtube"])

    assert result.exit_code == 3
    assert "Nothing was sent: the thumbnail 7-demo-thumbnail.png cannot be made" in result.output
    assert youtube.sent == []
    assert not (project / "videos" / "7-demo" / "exports.json").exists()


def test_b136_a_facebook_export_with_no_picture_at_all_is_refused_before_any_upload(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = made_project(tmp_path)
    (project / "videos" / "demo" / "input" / "ship.png").unlink()
    facebook = FakeChannel(Account(id="PG1", name="Page"))
    use_fakes(monkeypatch, facebook=facebook)
    monkeypatch.chdir(project)

    result = runner.invoke(app, ["export", "demo", "--facebook"])

    assert result.exit_code == 2
    assert "there is no picture for the thumbnail" in result.output
    assert facebook.sent == []


def test_b136_the_facebook_cover_goes_through_the_wiring_to_a_played_facebook(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = made_project(tmp_path)
    (project / ".env").write_text(f"FACEBOOK_PAGE_TOKEN={PAGE_TOKEN}\n", encoding="utf-8")
    facebook = page_of_the_settings()
    use_played_facebook(monkeypatch, facebook)
    monkeypatch.chdir(project)

    result = runner.invoke(app, ["export", "demo", "--facebook"])
    facebook.stop()

    assert result.exit_code == 0
    (cover,) = facebook.thumbnails
    assert cover.path.endswith(f"/{FACEBOOK_VIDEO_ID}/thumbnails")
    assert cover.fields == {"is_preferred": "true"}
    assert cover.picture == (project / "videos" / "demo" / "input" / "ship.png").read_bytes()
    assert PAGE_TOKEN not in result.output
