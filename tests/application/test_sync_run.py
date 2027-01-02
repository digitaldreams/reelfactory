"""`reel sync`: matching, found records, the cache and the exit codes (B144, B145, B146)."""

import json
import unicodedata
from datetime import timedelta
from pathlib import Path

import pytest
from sync_parts import EXPORT_PART, FACEBOOK, NO_PLAYLIST_PART, YOUTUBE, SyncSetup, public

from reelfactory.application.sync import SyncRun
from reelfactory.domain.errors import TemporaryError
from reelfactory.domain.exit_codes import ExitCode
from reelfactory.domain.export import Account
from reelfactory.domain.insights import VideoReading, VideoState


def setup_with_reel(tmp_path: Path, reel: str = "07-a", title: str = "My title") -> SyncSetup:
    """The project with `demo` sent, and a reel that was never sent but has a `post.toml`."""
    setup = SyncSetup(tmp_path)
    setup.add_reel(reel, [])
    setup.post(reel, title)
    return setup


# --- B144: matching ---


def test_b144_a_video_already_in_exports_json_belongs_to_that_reel(tmp_path: Path) -> None:
    setup = SyncSetup(tmp_path)
    setup.list_youtube(("yt1", "Any title at all"))
    before = setup.exports("demo")

    outcome = setup.sync()

    assert outcome.exit_code == ExitCode.BUILT_CLEAN
    assert "youtube: 1 video read, 1 is our reel" in outcome.message
    assert "found now" not in outcome.message
    assert setup.exports("demo") == before


def test_b144_b145_a_video_with_the_exact_title_is_found_and_kept(tmp_path: Path) -> None:
    setup = setup_with_reel(tmp_path)
    setup.list_youtube(("yt9", "My title"))

    outcome = setup.sync()

    assert outcome.exit_code == ExitCode.BUILT_CLEAN
    assert "youtube: 1 video read, 1 is our reel (1 found now: 07-a)" in outcome.message
    [record] = setup.exports("07-a")
    assert record["video_id"] == "yt9"
    assert record["link"] == "https://example.com/yt9"
    assert record["found_at"] == "2026-12-30T12:00:00Z"
    assert record["build"] is None
    assert record["sent_at"] is None


def test_b144_a_facebook_video_is_matched_by_its_description(tmp_path: Path) -> None:
    setup = setup_with_reel(tmp_path)
    setup.post("07-a", "My title", facebook="The words of the post")
    setup.list_facebook(("fb9", "The words of the post"))

    outcome = setup.sync()

    assert "facebook: 1 video read, 1 is our reel (1 found now: 07-a)" in outcome.message
    [record] = setup.exports("07-a")
    assert (record["destination"], record["video_id"]) == ("facebook", "fb9")


def test_b144_a_video_that_fits_no_reel_is_named_and_changes_nothing(tmp_path: Path) -> None:
    setup = setup_with_reel(tmp_path)
    setup.list_youtube(("yt9", "Some other title"))

    outcome = setup.sync()

    assert outcome.exit_code == ExitCode.BUILT_CLEAN
    assert (
        'youtube: "Some other title" (https://example.com/yt9) fits no reel: '
        "give its post.toml this exact title, or leave it"
    ) in outcome.message
    assert setup.exports("07-a") == []
    assert setup.kept("07-a") == []  # a video that is not ours is only in the cache


def test_b144_a_video_that_fits_two_reels_is_named_and_changes_nothing(tmp_path: Path) -> None:
    setup = setup_with_reel(tmp_path)
    setup.add_reel("07-b", [])
    setup.post("07-b", "My title")
    setup.list_youtube(("yt9", "My title"))

    outcome = setup.sync()

    assert "fits 2 reels (07-a, 07-b): keep the title in one post.toml only" in outcome.message
    assert setup.exports("07-a") == []
    assert setup.exports("07-b") == []


def test_b144_the_other_unicode_form_and_blank_edges_still_match(tmp_path: Path) -> None:
    setup = setup_with_reel(tmp_path, title="Caf\u00e9 time")
    decomposed = unicodedata.normalize("NFD", "Caf\u00e9 time")
    assert decomposed != "Caf\u00e9 time"
    setup.list_youtube(("yt9", f"  {decomposed}\n"))

    setup.sync()

    assert [r["video_id"] for r in setup.exports("07-a")] == ["yt9"]


def test_b144_a_deleted_listed_video_is_never_matched(tmp_path: Path) -> None:
    setup = setup_with_reel(tmp_path)
    setup.list_youtube(("yt9", "My title"))
    setup.places[YOUTUBE].readings["yt9"] = VideoReading(state=VideoState.DELETED)

    outcome = setup.sync()

    assert setup.exports("07-a") == []
    assert "fits no reel" not in outcome.message
    assert "0 videos read" in outcome.message


def test_b144_b145_a_deleted_send_and_a_live_video_found_by_hand_both_belong(
    tmp_path: Path,
) -> None:
    """As reel 13: our send is gone from YouTube, the owner uploaded it again by hand."""
    setup = SyncSetup(tmp_path)
    setup.post("demo", "Thirteen")
    setup.places[YOUTUBE].readings.pop("yt1")  # our send: the place says it is deleted
    setup.list_youtube(("yt13", "Thirteen"))

    outcome = setup.sync()

    assert outcome.exit_code == ExitCode.BUILT_CLEAN
    youtube = [r["video_id"] for r in setup.exports("demo") if r["destination"] == "youtube"]
    assert youtube == ["yt1", "yt13"]
    assert "1 found now: demo" in outcome.message


def test_b144_each_page_is_listed_by_its_own_ids(tmp_path: Path) -> None:
    setup = setup_with_reel(tmp_path)

    setup.sync()

    assert setup.places[YOUTUBE].asked_lists == ["PL1"]
    assert setup.places[FACEBOOK].asked_lists == ["PG1"]


# --- B145: what a match does to the files ---


def test_b145_the_day_s_numbers_of_a_found_reel_go_into_insights_json(tmp_path: Path) -> None:
    setup = setup_with_reel(tmp_path)
    setup.list_youtube(("yt9", "My title"))
    setup.places[YOUTUBE].readings["yt9"] = public(views=77)

    setup.sync()

    [entry] = setup.entries("07-a")
    assert (entry["place"], entry["video_id"]) == ("youtube", "yt9")
    assert entry["numbers"]["views"] == 77


def test_b145_the_numbers_of_the_sent_reels_are_kept_as_reel_insights_does(
    tmp_path: Path,
) -> None:
    setup = SyncSetup(tmp_path)
    setup.places[YOUTUBE].readings["yt1"] = public(views=12)

    setup.sync()

    assert [e["video_id"] for e in setup.kept("demo")] == ["fb1", "yt1"]


def test_b145_a_second_sync_with_the_same_answers_changes_nothing(tmp_path: Path) -> None:
    setup = setup_with_reel(tmp_path)
    setup.list_youtube(("yt9", "My title"))
    setup.sync()
    json_files = {path: data for path, data in setup.files.files.items() if path.suffix == ".json"}

    outcome = setup.sync()

    assert "found now" not in outcome.message
    assert len(setup.exports("07-a")) == 1
    for path, data in json_files.items():
        assert setup.files.files[path] == data, path


def test_b145_a_sync_never_removes_a_record(tmp_path: Path) -> None:
    setup = SyncSetup(tmp_path)
    setup.places[YOUTUBE].readings.pop("yt1")  # gone from YouTube, and not in its list
    before = setup.exports("demo")

    setup.sync()

    assert setup.exports("demo") == before


# --- B146: the cache ---


def test_b146_the_cache_holds_each_video_with_its_text_and_numbers(tmp_path: Path) -> None:
    setup = SyncSetup(tmp_path)
    setup.list_youtube(("yt1", "Title one"))

    setup.sync()

    youtube = setup.cache()["youtube"]
    assert youtube["synced_at"] == "2026-12-30T12:00:00Z"
    [video] = youtube["videos"]
    assert video["text"] == "Title one"
    assert video["numbers"]["views"] == 1
    facebook = setup.cache()["facebook"]["videos"]
    assert [(v["video_id"], v["text"]) for v in facebook] == [("fb1", None)]


def test_b146_a_sent_draft_not_in_the_list_is_in_the_cache_without_text(tmp_path: Path) -> None:
    setup = SyncSetup(tmp_path)

    setup.sync()

    [video] = setup.cache()["youtube"]["videos"]
    assert (video["video_id"], video["text"]) == ("yt1", None)


def test_b146_a_place_that_fails_keeps_its_old_part_and_the_other_is_still_read(
    tmp_path: Path,
) -> None:
    setup = SyncSetup(tmp_path)
    setup.list_facebook(("fb1", "Words"))
    setup.sync()
    old_facebook = setup.cache()["facebook"]
    setup.clock.wait_until(setup.clock.now() + timedelta(days=1))
    setup.places[FACEBOOK].list_fails_with = TemporaryError("Facebook is not answering")
    setup.places[YOUTUBE].readings["yt1"] = public(views=99)

    outcome = setup.sync()

    assert outcome.exit_code == ExitCode.STOPPED_BY_ERROR
    assert "facebook: not read: Facebook is not answering" in outcome.message
    assert setup.cache()["facebook"] == old_facebook
    assert setup.cache()["youtube"]["synced_at"] == "2026-12-31T12:00:00Z"
    youtube_views = [
        e["numbers"]["views"] for e in setup.entries("demo") if e["place"] == "youtube"
    ]
    assert youtube_views[-1] == 99


def test_b146_a_place_whose_numbers_fail_has_no_part_yet(tmp_path: Path) -> None:
    setup = SyncSetup(tmp_path)
    setup.places[YOUTUBE].read_fails_with = TemporaryError("down")

    outcome = setup.sync()

    assert outcome.exit_code == ExitCode.STOPPED_BY_ERROR
    assert "youtube: not read: down" in outcome.message
    assert "youtube" not in setup.cache()
    assert "facebook" in setup.cache()


def test_b146_a_login_that_is_another_channels_fails_that_place(tmp_path: Path) -> None:
    setup = SyncSetup(tmp_path)
    setup.places[YOUTUBE].account = Account(id="UCother", name="Other")

    outcome = setup.sync()

    assert outcome.exit_code == ExitCode.STOPPED_BY_ERROR
    assert "youtube: not read:" in outcome.message
    assert "UCother" in outcome.message


def test_b146_a_missing_cache_is_made_without_a_word(tmp_path: Path) -> None:
    setup = SyncSetup(tmp_path)

    outcome = setup.sync()

    assert outcome.exit_code == ExitCode.BUILT_CLEAN
    assert "could not be read" not in outcome.message
    assert set(setup.cache()) == {"youtube", "facebook"}


def test_b146_a_broken_cache_is_made_again_with_one_line_never_a_stop(tmp_path: Path) -> None:
    setup = SyncSetup(tmp_path)
    setup.files.files[tmp_path / "videos" / "channels.json"] = b"{not json"

    outcome = setup.sync()

    assert outcome.exit_code == ExitCode.BUILT_CLEAN
    assert "videos/channels.json could not be read: it was made again" in outcome.message
    assert set(setup.cache()) == {"youtube", "facebook"}


def test_b146_a_cache_of_the_wrong_shape_is_made_again(tmp_path: Path) -> None:
    setup = SyncSetup(tmp_path)
    setup.files.files[tmp_path / "videos" / "channels.json"] = json.dumps({"places": 3}).encode()

    outcome = setup.sync()

    assert outcome.exit_code == ExitCode.BUILT_CLEAN
    assert "it was made again" in outcome.message


# --- the files: every problem first, then nothing is asked ---


def test_b144_a_page_without_a_playlist_id_is_named_and_nothing_is_asked(tmp_path: Path) -> None:
    setup = SyncSetup(tmp_path, NO_PLAYLIST_PART)

    outcome = setup.sync()

    assert outcome.exit_code == ExitCode.BRIEF_WRONG
    assert "the page 'sample' names no youtube_playlist_id in [export]" in outcome.message
    assert "the part after `list=`" in outcome.message
    assert setup.places[YOUTUBE].asked_lists == []
    assert setup.places[FACEBOOK].asked == []
    assert tmp_path / "videos" / "channels.json" not in setup.files.files


def test_b144_an_exports_json_that_cannot_be_read_stops_everything_with_exit_2(
    tmp_path: Path,
) -> None:
    setup = SyncSetup(tmp_path)
    setup.files.files[setup.folder("demo") / "exports.json"] = b"[broken"

    outcome = setup.sync()

    assert outcome.exit_code == ExitCode.BRIEF_WRONG
    assert "demo/exports.json cannot be read: fix it" in outcome.message
    assert setup.places[FACEBOOK].asked == []


def test_b144_an_insights_json_that_cannot_be_read_stops_everything_with_exit_2(
    tmp_path: Path,
) -> None:
    setup = SyncSetup(tmp_path)
    setup.files.files[setup.folder("demo") / "insights.json"] = b"[broken"

    outcome = setup.sync()

    assert outcome.exit_code == ExitCode.BRIEF_WRONG
    assert "demo/insights.json cannot be read: fix it" in outcome.message


def test_b144_a_post_toml_that_cannot_be_read_is_a_line_not_a_stop(tmp_path: Path) -> None:
    setup = setup_with_reel(tmp_path)
    setup.files.files[setup.folder("07-a") / "post.toml"] = b"[youtube]\ntitle = "
    setup.list_youtube(("yt9", "My title"))

    outcome = setup.sync()

    assert outcome.exit_code == ExitCode.BUILT_CLEAN
    assert "07-a: post.toml" in outcome.message
    assert "fits no reel" in outcome.message


def test_b144_a_folder_with_no_job_and_no_brief_is_left_out_silently(tmp_path: Path) -> None:
    setup = SyncSetup(tmp_path)
    setup.files.files[setup.folder("stray") / "notes.txt"] = b"hello"

    outcome = setup.sync()

    assert outcome.exit_code == ExitCode.BUILT_CLEAN
    assert "stray" not in outcome.message


def test_b144_a_place_no_page_names_is_not_asked(tmp_path: Path) -> None:
    youtube_only = EXPORT_PART.replace('facebook_page_id = "PG1"\n', "")
    setup = SyncSetup(tmp_path, youtube_only)

    outcome = setup.sync()

    assert outcome.exit_code == ExitCode.BUILT_CLEAN
    assert setup.places[FACEBOOK].asked == []
    assert setup.places[FACEBOOK].asked_lists == []
    assert "facebook" not in outcome.message
    assert set(setup.cache()) == {"youtube"}


def test_b144_nothing_is_asked_when_no_page_names_a_place(tmp_path: Path) -> None:
    setup = SyncSetup(tmp_path, "")  # a page with no [export] at all

    outcome = setup.sync()

    assert outcome.exit_code == ExitCode.BUILT_CLEAN
    assert "Nothing to read" in outcome.message


def test_b149_a_sync_given_one_place_reads_only_that_place(tmp_path: Path) -> None:
    setup = SyncSetup(tmp_path)
    setup.list_youtube(("yt1", "Any title"))
    setup.list_facebook(("fb1", "Some text"))
    setup.sync()
    old_facebook = setup.cache()["facebook"]
    old_facebook_entries = [e for e in setup.entries("demo") if e["place"] == "facebook"]
    old_exports = setup.exports("demo")
    setup.clock.wait_until(setup.clock.now() + timedelta(days=1))
    setup.places[YOUTUBE].asked = []
    setup.places[YOUTUBE].asked_lists = []
    setup.places[FACEBOOK].asked = []
    setup.places[FACEBOOK].asked_lists = []

    outcome = SyncRun(setup.files, setup.store, setup.clock, {YOUTUBE: setup.places[YOUTUBE]}).run()

    assert outcome.exit_code == ExitCode.BUILT_CLEAN
    assert setup.places[FACEBOOK].asked == []
    assert setup.places[FACEBOOK].asked_lists == []
    assert setup.cache()["facebook"] == old_facebook
    assert setup.cache()["youtube"]["synced_at"] != old_facebook["synced_at"]
    assert [e for e in setup.entries("demo") if e["place"] == "facebook"] == old_facebook_entries
    assert old_facebook_entries != []
    assert setup.exports("demo") == old_exports


def test_b149_a_page_without_a_playlist_is_no_problem_when_youtube_is_not_asked(
    tmp_path: Path,
) -> None:
    setup = SyncSetup(tmp_path, NO_PLAYLIST_PART)

    outcome = SyncRun(
        setup.files, setup.store, setup.clock, {FACEBOOK: setup.places[FACEBOOK]}
    ).run()

    assert outcome.exit_code == ExitCode.BUILT_CLEAN
    assert "youtube_playlist_id" not in outcome.message


# --- the manager's error paths ---


def test_b144_a_broken_job_in_a_folder_with_records_is_exit_2_and_nothing_is_asked(
    tmp_path: Path,
) -> None:
    """Skipping it would lose the reel's ids and could match its video to another reel."""
    setup = SyncSetup(tmp_path)
    setup.store.texts[setup.folder("demo")] = "{not a job"

    outcome = setup.sync()

    assert outcome.exit_code == ExitCode.BRIEF_WRONG
    assert "demo: its job cannot be read" in outcome.message
    assert setup.places[YOUTUBE].asked == []
    assert setup.places[FACEBOOK].asked == []


def test_b144_a_missing_profile_in_a_folder_with_records_is_exit_2(tmp_path: Path) -> None:
    setup = SyncSetup(tmp_path)
    for path in [path for path in setup.files.files if "profiles" in path.parts]:
        del setup.files.files[path]

    outcome = setup.sync()

    assert outcome.exit_code == ExitCode.BRIEF_WRONG
    assert "does not exist" in outcome.message
    assert setup.places[YOUTUBE].asked == []
    assert setup.places[YOUTUBE].asked_lists == []


def test_b144_a_missing_profile_in_a_folder_without_records_is_left_out(tmp_path: Path) -> None:
    setup = setup_with_reel(tmp_path)
    setup.store.texts[setup.folder("07-a")] = setup.store.texts[setup.folder("07-a")].replace(
        '"sample"', '"nosuch"'
    )

    outcome = setup.sync()

    assert outcome.exit_code == ExitCode.BUILT_CLEAN
    assert "07-a" not in outcome.message


def test_b145_a_found_record_that_cannot_be_written_is_exit_3_and_the_cache_is_saved(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    setup = setup_with_reel(tmp_path)
    setup.list_youtube(("yt9", "My title"))
    write_text = setup.files.write_text

    def failing_write(video_folder: Path, path: Path, text: str) -> None:
        if path.name == "exports.json":
            raise OSError("disk full")
        write_text(video_folder, path, text)

    monkeypatch.setattr(setup.files, "write_text", failing_write)

    outcome = setup.sync()

    assert outcome.exit_code == ExitCode.STOPPED_BY_ERROR
    assert "07-a: OSError for" in outcome.message
    assert "look at it before the next sync or send" in outcome.message
    assert setup.exports("07-a") == []
    assert [v["video_id"] for v in setup.cache()["youtube"]["videos"]] == ["yt9", "yt1"]


def test_b146_a_place_whose_numbers_fail_adds_no_found_record(tmp_path: Path) -> None:
    setup = setup_with_reel(tmp_path)
    setup.list_youtube(("yt9", "My title"))
    setup.places[YOUTUBE].read_fails_with = TemporaryError("down")

    outcome = setup.sync()

    assert outcome.exit_code == ExitCode.STOPPED_BY_ERROR
    assert setup.exports("07-a") == []
    assert "youtube" not in setup.cache()


def test_b144_a_page_with_export_but_no_channel_id_is_left_out(tmp_path: Path) -> None:
    no_ids = "[export]\nai_label = true\nmade_for_kids = false\nyoutube_category = 27\n"
    setup = SyncSetup(tmp_path, no_ids)

    outcome = setup.sync()

    assert outcome.exit_code == ExitCode.BUILT_CLEAN
    assert "Nothing to read" in outcome.message
    assert setup.places[YOUTUBE].asked == []
    assert setup.places[FACEBOOK].asked == []


def test_b144_two_videos_with_the_same_text_both_become_records_of_that_reel(
    tmp_path: Path,
) -> None:
    """Two uploads by hand of one reel: each is that reel's video."""
    setup = setup_with_reel(tmp_path)
    setup.list_youtube(("yt8", "My title"), ("yt9", "My title"))

    outcome = setup.sync()

    assert "2 found now: 07-a)" in outcome.message
    assert [r["video_id"] for r in setup.exports("07-a")] == ["yt8", "yt9"]
