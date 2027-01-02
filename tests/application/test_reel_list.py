"""The rules of `reel list`: status, date and numbers, several folders, the next reel."""

from datetime import UTC, datetime

from list_parts import FACEBOOK, PUBLISHED, SYNCED, YOUTUBE, ListProject, cached

from reelfactory.application.reel_list import EVERY_PLACE, next_reel
from reelfactory.domain.insights import VideoState
from reelfactory.domain.reel_list import ReelStatus

# --- B147: every status of a reel that is on no place ---


def test_b147_a_reel_never_built_needs_pictures_and_says_to_make_it() -> None:
    project = ListProject()
    project.add("03-a", stage=None)

    entry = project.entry("03-a")

    assert entry.making is ReelStatus.NEEDS_PICTURES
    assert entry.needs is not None
    assert entry.needs.command == "uv run reel make videos/03-a/brief.md"
    assert entry.rows[0].place is None


def test_b147_a_reel_whose_brief_cannot_be_read_needs_its_script() -> None:
    project = ListProject()
    project.add("03-a")
    project.write("03-a", "brief.md", "nothing useful")

    assert project.entry("03-a").making is ReelStatus.NEEDS_SCRIPT


def test_b147_a_reel_with_pictures_and_no_voice_needs_the_voice_take() -> None:
    project = ListProject()
    project.add("03-a", stage="pictures")

    assert project.entry("03-a").making is ReelStatus.NEEDS_VOICE_TAKE


def test_b147_a_reel_with_the_draft_voice_needs_the_voice_take() -> None:
    project = ListProject()
    project.add("03-a", take=False)

    assert project.entry("03-a").making is ReelStatus.NEEDS_VOICE_TAKE


def test_b147_a_reel_not_finished_needs_its_video() -> None:
    project = ListProject()
    project.add("03-a", stage="voice")

    assert project.entry("03-a").making is ReelStatus.NEEDS_VIDEO


def test_b147_a_reel_out_of_date_needs_its_video_with_the_make_command() -> None:
    project = ListProject()
    project.add("03-a")
    project.change_brief("03-a")

    entry = project.entry("03-a")

    assert entry.making is ReelStatus.NEEDS_VIDEO
    assert entry.needs is not None
    assert entry.needs.command == "uv run reel make videos/03-a/brief.md"


def test_b147_a_video_made_from_an_older_voice_needs_its_video() -> None:
    project = ListProject()
    project.add("03-a")
    project.cut_the_voice_again("03-a")

    entry = project.entry("03-a")

    assert entry.making is ReelStatus.NEEDS_VIDEO
    assert entry.needs is not None
    assert "older voice" in entry.needs.sentence


def test_b147_a_finished_reel_without_post_toml_needs_its_post_text() -> None:
    project = ListProject()
    project.add("03-a", post=False)

    assert project.entry("03-a").making is ReelStatus.NEEDS_POST_TEXT


def test_b147_a_finished_reel_with_post_toml_is_ready_and_needs_nothing() -> None:
    project = ListProject()
    project.add("03-a")

    entry = project.entry("03-a")

    assert entry.making is ReelStatus.READY
    assert entry.needs is None
    assert [row.status for row in entry.rows] == [ReelStatus.READY]


def test_b147_a_broken_job_shows_as_such_and_is_never_ready() -> None:
    project = ListProject()
    project.add("03-a")
    project.store.texts[project.folder("03-a")] = "{broken"

    entry = project.entry("03-a")

    assert entry.making is ReelStatus.JOB_BROKEN
    assert entry.needs is not None


def test_b147_records_that_cannot_be_read_show_as_such_and_are_never_ready() -> None:
    project = ListProject()
    project.add("03-a")
    project.write("03-a", "exports.json", "[{broken")

    entry = project.entry("03-a")

    assert entry.making is ReelStatus.RECORDS_UNREADABLE
    assert entry.needs is not None


def test_b147_a_folder_whose_page_has_no_export_is_not_listed() -> None:
    plain = ListProject(settings_tail="")
    plain.add("05-c")

    assert plain.lists().pages == ()


def test_b147_a_numbered_folder_without_job_or_brief_is_in_the_list_and_needs_its_script() -> None:
    project = ListProject()
    project.add("03-a")
    project.write("04-b", "notes.txt", "x")

    entry = project.entry("04-b")

    assert entry.making is ReelStatus.NEEDS_SCRIPT
    assert entry.needs is not None
    assert entry.needs.command == "uv run reel check videos/04-b/brief.md"
    assert [number.number for number in project.page().numbers] == [3, 4]


def test_b148_a_numbered_folder_whose_brief_cannot_be_read_is_next_and_never_jumped_over() -> None:
    project = ListProject()
    project.add("03-a")
    project.send("03-a", YOUTUBE, "yt3", found=True)
    project.write("04-b", "brief.md", "nothing useful")
    project.add("05-c")

    found = next_reel(project.page(), EVERY_PLACE)

    assert found is not None
    assert found.number.number == 4
    assert found.needs is not None
    assert found.first_ready is not None
    assert found.first_ready.number == 5


def test_b147_a_page_that_cannot_be_read_shows_as_such_in_the_list() -> None:
    project = ListProject()
    project.add("02-ok")
    project.add("03-a", stage=None)
    project.name_profile("03-a", "missing")

    entry = project.entry("03-a")

    assert entry.making is ReelStatus.PAGE_UNREADABLE
    assert entry.needs is not None
    assert [page.page for page in project.lists().pages] == ["sample"]
    found = next_reel(project.page(), EVERY_PLACE)
    assert found is not None
    assert found.number.number == 2


def test_b147_a_numbered_folder_with_no_page_is_in_the_list_of_every_page() -> None:
    project = ListProject()
    project.copy_page("other")
    project.add("02-a", stage=None)
    project.add("03-b", stage=None)
    project.name_profile("03-b", "other")
    project.write("01-x", "notes.txt", "x")

    sample = project.page("sample")
    other = project.page("other")

    assert [number.number for number in sample.numbers] == [1, 2]
    assert [number.number for number in other.numbers] == [1, 3]


def test_b147_a_folder_with_no_number_and_no_known_page_is_named_with_the_reason() -> None:
    project = ListProject()
    project.add("03-a")
    project.write("scratch", "brief.md", "nothing useful")

    lists = project.lists()

    [unplaced] = lists.unplaced
    assert unplaced.folder == "scratch"
    assert "brief.md" in unplaced.reason
    assert [entry.folder for entry in project.page().entries()] == ["03-a"]


# --- B147: on a place ---


def test_b147_a_draft_we_sent_is_a_draft_waiting_before_any_sync() -> None:
    project = ListProject()
    project.add("03-a")
    project.send("03-a", YOUTUBE, "yt3")

    [row] = project.rows("03-a")

    assert (row.place, row.status) == (YOUTUBE, ReelStatus.DRAFT)
    assert (row.views, row.likes, row.comments) == (None, None, None)


def test_b147_a_scheduled_send_shows_its_time_and_a_hand_scheduled_reel_shows_none() -> None:
    project = ListProject()
    project.add("03-a")
    project.send("03-a", YOUTUBE, "yt3", scheduled_for="2026-12-31T08:00:00+00:00")
    project.add("04-b")
    project.send("04-b", YOUTUBE, "yt4")
    project.save_cache(youtube=[cached("yt4", VideoState.SCHEDULED, views=None, published_at=None)])

    [ours] = project.rows("03-a")
    [by_hand] = project.rows("04-b")

    assert ours.status is ReelStatus.SCHEDULED
    assert ours.scheduled_for == datetime(2026, 12, 31, 8, 0, tzinfo=UTC)
    assert by_hand.status is ReelStatus.SCHEDULED
    assert by_hand.scheduled_for is None


def test_b147_a_found_record_with_no_cache_is_published_without_a_date() -> None:
    project = ListProject()
    project.add("03-a")
    project.send("03-a", YOUTUBE, "yt3", found=True)

    [row] = project.rows("03-a")

    assert row.status is ReelStatus.PUBLISHED
    assert row.published_at is None
    assert row.views is None


def test_b147_the_cache_gives_the_date_and_the_numbers_and_a_missing_one_stays_missing() -> None:
    project = ListProject()
    project.add("03-a")
    project.send("03-a", YOUTUBE, "yt3", found=True)
    project.save_cache(youtube=[cached("yt3", views=0)])

    [row] = project.rows("03-a")

    assert row.published_at == PUBLISHED
    assert row.views == 0
    assert row.likes is None
    assert row.comments == 2


def test_b147_the_cache_word_wins_over_our_own_record() -> None:
    project = ListProject()
    project.add("03-a")
    project.send("03-a", YOUTUBE, "yt3")  # we sent a draft; the owner then made it public
    project.save_cache(youtube=[cached("yt3")])

    [row] = project.rows("03-a")

    assert row.status is ReelStatus.PUBLISHED


def test_b147_an_old_cache_that_does_not_know_a_newer_send_takes_our_record() -> None:
    project = ListProject()
    project.add("03-a")
    project.add("04-b")
    project.send("03-a", YOUTUBE, "yt3")
    project.send("04-b", YOUTUBE, "yt4")
    project.save_cache(youtube=[cached("yt3")])

    lists = project.lists()

    assert project.rows("03-a")[0].status is ReelStatus.PUBLISHED
    assert project.rows("04-b")[0].status is ReelStatus.DRAFT
    assert lists.synced_at == {YOUTUBE: SYNCED}


def test_b147_a_cache_that_cannot_be_read_is_told_and_the_list_still_works() -> None:
    project = ListProject()
    project.add("03-a")
    project.send("03-a", YOUTUBE, "yt3")
    project.files.files[project.folder("03-a").parent / "channels.json"] = b"{broken"

    lists = project.lists()

    assert lists.cache_note == (
        "videos/channels.json could not be read: run `uv run reel sync` to make it again"
    )
    assert "made again" not in lists.cache_note
    assert lists.synced_at == {}
    assert project.rows("03-a")[0].status is ReelStatus.DRAFT


def test_b147_no_cache_at_all_is_no_note() -> None:
    project = ListProject()
    project.add("03-a")

    lists = project.lists()

    assert lists.cache_note is None
    assert lists.synced_at == {}


def test_b147_a_reel_on_both_places_has_one_row_for_each() -> None:
    project = ListProject()
    project.add("03-a")
    project.send("03-a", YOUTUBE, "yt3", found=True)
    project.send("03-a", FACEBOOK, "fb3")
    project.save_cache(youtube=[cached("yt3", views=10)], facebook=[cached("fb3", views=7)])

    rows = project.rows("03-a")

    assert [(row.place, row.views) for row in rows] == [(YOUTUBE, 10), (FACEBOOK, 7)]
    assert [row.status for row in rows] == [ReelStatus.PUBLISHED, ReelStatus.PUBLISHED]


def test_b147_the_best_of_several_records_on_a_place_counts_and_a_deleted_one_never() -> None:
    project = ListProject()
    project.add("13-a")
    project.send("13-a", YOUTUBE, "old")  # deleted since
    project.send("13-a", YOUTUBE, "live", found=True)
    project.send("13-a", YOUTUBE, "draft")
    project.save_cache(
        youtube=[
            cached("old", VideoState.DELETED),
            cached("live"),
            cached("draft", VideoState.DRAFT, published_at=None),
        ]
    )

    [row] = project.rows("13-a")

    assert row.status is ReelStatus.PUBLISHED
    assert row.published_at == PUBLISHED


def test_b147_b148_a_deleted_video_does_not_count_as_published() -> None:
    project = ListProject()
    project.add("13-a")
    project.send("13-a", YOUTUBE, "old")
    project.save_cache(youtube=[cached("old", VideoState.DELETED)])

    entry = project.entry("13-a")

    assert [row.place for row in entry.rows] == [None]
    assert entry.making is ReelStatus.READY
    assert (found := next_reel(project.page(), EVERY_PLACE)) is not None
    assert found.number.number == 13


# --- B147: numbers, several folders, reels without a number ---


def test_b147_the_list_is_sorted_by_number_and_a_gap_is_no_reel() -> None:
    project = ListProject()
    for name in ("11-k", "09-i", "02-b", "100-z"):
        project.add(name)

    numbers = [number.number for number in project.page().numbers]

    assert numbers == [2, 9, 11, 100]


def test_b147_of_several_folders_of_a_number_the_one_on_a_place_stands() -> None:
    project = ListProject()
    project.add("16-a")
    project.add("16-b")
    project.send("16-b", YOUTUBE, "yt16", found=True)
    project.add("16-c")

    page = project.page()

    [number] = page.numbers
    assert [reel.folder for reel in number.reels] == ["16-b"]
    assert not number.undecided
    assert page.left_out == ("16-a", "16-c")
    assert next_reel(page, EVERY_PLACE) is None


def test_b147_of_several_folders_the_one_with_a_post_toml_stands() -> None:
    project = ListProject()
    project.add("16-a", post=False)
    project.add("16-b")
    project.add("16-c", post=False)

    page = project.page()

    [number] = page.numbers
    assert [reel.folder for reel in number.reels] == ["16-b"]
    assert not number.undecided
    assert page.left_out == ("16-a", "16-c")
    assert number.is_ready


def test_b147_b148_folders_with_no_post_toml_or_several_are_all_shown_and_not_next() -> None:
    project = ListProject()
    project.add("05-a", post=False)
    project.add("05-b", post=False)
    project.add("06-a")
    project.add("06-b")
    project.add("07-ok")

    page = project.page()
    five, six, seven = page.numbers

    assert five.undecided
    assert six.undecided
    assert [reel.folder for reel in six.reels] == ["06-a", "06-b"]
    assert page.left_out == ()
    found = next_reel(page, EVERY_PLACE)
    assert found is not None
    assert found.number is five
    assert found.needs is not None
    assert "05-a, 05-b" in found.needs.sentence
    assert found.first_ready is seven


def test_b147_a_reel_without_a_number_is_listed_last_and_only_when_on_a_place() -> None:
    project = ListProject()
    project.add("coffeehouse")
    project.send("coffeehouse", YOUTUBE, "yt0", found=True)
    project.add("scratch")
    project.add("02-b")

    page = project.page()

    assert [entry.folder for entry in page.entries()] == ["02-b", "coffeehouse"]
    assert [entry.folder for entry in page.unnumbered] == ["coffeehouse"]


def test_b148_a_reel_without_a_number_is_never_next() -> None:
    project = ListProject()
    project.add("coffeehouse")
    project.add("02-b")
    project.send("02-b", YOUTUBE, "yt2", found=True)

    assert next_reel(project.page(), EVERY_PLACE) is None


# --- B148: the next reel ---


def test_b148_the_next_reel_is_the_lowest_number_on_no_place_and_a_gap_is_skipped() -> None:
    project = ListProject()
    project.add("08-a")
    project.send("08-a", YOUTUBE, "yt8", found=True)
    project.add("09-a")
    project.send("09-a", FACEBOOK, "fb9")  # a draft waiting counts
    project.add("11-a")
    project.add("12-a")

    found = next_reel(project.page(), EVERY_PLACE)

    assert found is not None
    assert found.number.number == 11
    assert found.needs is None
    assert found.first_ready is None
    assert found.number.reels[0].folder == "11-a"


def test_b148_a_scheduled_reel_is_not_next() -> None:
    project = ListProject()
    project.add("03-a")
    project.send("03-a", YOUTUBE, "yt3", scheduled_for="2026-12-31T08:00:00+00:00")
    project.add("04-b")

    found = next_reel(project.page(), EVERY_PLACE)

    assert found is not None
    assert found.number.number == 4


def test_b148_a_next_reel_that_is_not_ready_is_still_next_and_names_the_first_ready() -> None:
    project = ListProject()
    project.add("03-a")
    project.send("03-a", YOUTUBE, "yt3", found=True)
    project.add("04-b", take=False)
    project.add("05-c", post=False)
    project.add("06-d")
    project.add("07-e")

    found = next_reel(project.page(), EVERY_PLACE)

    assert found is not None
    assert found.number.number == 4
    assert found.needs is not None
    assert "voice take" in found.needs.sentence
    assert found.needs.command == "uv run reel make videos/04-b/brief.md"
    assert found.first_ready is not None
    assert found.first_ready.number == 6


def test_b148_a_reel_that_cannot_be_sent_is_not_jumped_over() -> None:
    project = ListProject()
    project.add("04-b")
    project.write("04-b", "exports.json", "[{broken")
    project.add("05-c")

    found = next_reel(project.page(), EVERY_PLACE)

    assert found is not None
    assert found.number.number == 4
    assert found.first_ready is not None
    assert found.first_ready.number == 5


def test_b148_the_next_reel_for_some_places_ignores_the_other_places() -> None:
    project = ListProject()
    project.add("03-a")
    project.send("03-a", YOUTUBE, "yt3", found=True)
    project.add("04-b")
    project.send("04-b", YOUTUBE, "yt4", found=True)
    project.send("04-b", FACEBOOK, "fb4")
    project.add("05-c")
    page = project.page()

    for_youtube = next_reel(page, (YOUTUBE,))
    for_facebook = next_reel(page, (FACEBOOK,))
    for_both = next_reel(page, (YOUTUBE, FACEBOOK))

    assert for_youtube is not None
    assert for_youtube.number.number == 5
    assert for_facebook is not None
    assert for_facebook.number.number == 3
    assert for_both is not None
    assert for_both.number.number == 5


def test_b148_nothing_left_to_publish_is_no_next_reel() -> None:
    project = ListProject()
    project.add("03-a")
    project.send("03-a", YOUTUBE, "yt3", found=True)
    project.add("04-b")
    project.send("04-b", FACEBOOK, "fb4")

    assert next_reel(project.page(), EVERY_PLACE) is None


def test_b148_a_page_with_no_reels_has_no_next_reel() -> None:
    project = ListProject()

    assert project.lists().pages == ()
