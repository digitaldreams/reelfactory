"""Contract tests for the project files port: the fake and the disk adapter must agree."""

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import pytest

from reelfactory.adapters.fakes import FakeProjectFiles
from reelfactory.adapters.local_disk import LocalDiskProjectFiles
from reelfactory.application.profile_loader import load_profile
from reelfactory.domain.errors import BriefWrongError
from reelfactory.ports.project_files import ProjectFiles

REPO_ROOT = Path(__file__).parents[2]


@dataclass(frozen=True)
class Project:
    """A project under test: the adapter, and a way to put a file into its folders."""

    root: Path
    files: ProjectFiles
    write: Callable[[str, str], None]
    read: Callable[[str], str]
    write_bytes: Callable[[str, bytes], None]


def make_fake() -> Project:
    root = Path("/project")
    fake = FakeProjectFiles(root)

    def write(path: str, text: str) -> None:
        fake.files[root / path] = text.encode("utf-8")

    def read(path: str) -> str:
        return fake.files[root / path].decode("utf-8")

    def write_bytes(path: str, content: bytes) -> None:
        fake.files[root / path] = content

    return Project(root, fake, write, read, write_bytes)


def make_disk(root: Path) -> Project:
    def write(path: str, text: str) -> None:
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(text, encoding="utf-8")

    def read(path: str) -> str:
        return (root / path).read_bytes().decode("utf-8")

    def write_bytes(path: str, content: bytes) -> None:
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_bytes(content)

    return Project(root, LocalDiskProjectFiles(root), write, read, write_bytes)


@pytest.fixture(params=["fake", "disk"])
def project(request: pytest.FixtureRequest, tmp_path: Path) -> Project:
    if request.param == "fake":
        return make_fake()
    return make_disk(tmp_path)


def test_read_a_brief(project: Project) -> None:
    project.write("videos/demo/brief.md", "Zażółć ✓")
    assert project.files.read_brief(project.root / "videos/demo/brief.md") == "Zażółć ✓"


def test_a_missing_brief_names_its_path(project: Project) -> None:
    with pytest.raises(BriefWrongError, match=r"videos/demo/brief\.md"):
        project.files.read_brief(project.root / "videos/demo/brief.md")


def test_read_a_profile_returns_only_the_fixed_files_that_exist(project: Project) -> None:
    project.write("profiles/page/settings.toml", "language = 'en'")
    project.write("profiles/page/prompts/review.md", "review")
    project.write("profiles/page/notes.txt", "not a fixed file")
    assert project.files.read_profile("page") == {
        "settings.toml": "language = 'en'",
        "prompts/review.md": "review",
    }


def test_a_missing_profile_is_an_empty_mapping(project: Project) -> None:
    assert project.files.read_profile("nobody") == {}


def test_119_styles_are_read_by_name_and_other_files_are_not(project: Project) -> None:
    assert project.files.read_styles() == {}
    project.write("styles/paper-cut.md", "paper")
    project.write("styles/clay.md", "clay")
    project.write("styles/notes.txt", "not a style")
    assert project.files.read_styles() == {"clay": "clay", "paper-cut": "paper"}


def test_b03_a_file_only_in_shared_is_found(project: Project) -> None:
    project.write("shared/music/calm.mp3", "shared")
    found = project.files.find_asset("music/calm.mp3", project.root / "videos/demo", "page")
    assert found == project.root / "shared/music/calm.mp3"


def test_b03_the_theme_wins_over_shared(project: Project) -> None:
    project.write("shared/logo.png", "shared")
    project.write("profiles/page/theme/logo.png", "theme")
    found = project.files.find_asset("logo.png", project.root / "videos/demo", "page")
    assert found == project.root / "profiles/page/theme/logo.png"


def test_b03_the_video_wins_over_theme_and_shared(project: Project) -> None:
    project.write("shared/logo.png", "shared")
    project.write("profiles/page/theme/logo.png", "theme")
    project.write("videos/demo/logo.png", "video")
    found = project.files.find_asset("logo.png", project.root / "videos/demo", "page")
    assert found == project.root / "videos/demo/logo.png"


def test_b03_a_name_found_nowhere_is_none(project: Project) -> None:
    project.write("profiles/other/theme/logo.png", "another page's theme")
    assert project.files.find_asset("logo.png", project.root / "videos/demo", "page") is None


def test_the_fingerprint_follows_the_content(project: Project) -> None:
    project.write("videos/demo/a.txt", "same")
    project.write("videos/demo/b.txt", "same")
    first = project.files.fingerprint(project.root / "videos/demo/a.txt")
    assert project.files.fingerprint(project.root / "videos/demo/b.txt") == first
    project.write("videos/demo/a.txt", "changed")
    assert project.files.fingerprint(project.root / "videos/demo/a.txt") != first


def test_the_sample_profile_loads_through_the_disk_adapter() -> None:
    files = LocalDiskProjectFiles(REPO_ROOT).read_profile("sample")
    profile = load_profile("sample", files)
    assert profile.name == "sample"


def test_the_fingerprint_of_a_missing_file_is_an_error(project: Project) -> None:
    with pytest.raises(FileNotFoundError):
        project.files.fingerprint(project.root / "videos/demo/none.txt")


def test_write_text_makes_a_report_in_the_video_folder(project: Project) -> None:
    video = project.root / "videos/demo"
    project.files.write_text(video, video / "reports/report.md", "Zażółć ✓\nline two")
    assert project.read("videos/demo/reports/report.md") == "Zażółć ✓\nline two"


def test_write_text_replaces_an_earlier_text(project: Project) -> None:
    video = project.root / "videos/demo"
    project.files.write_text(video, video / "report.md", "first")
    project.files.write_text(video, video / "report.md", "second")
    assert project.read("videos/demo/report.md") == "second"


@pytest.mark.parametrize(
    ("outside", "named"),
    [
        ("shared/logo.txt", r"logo\.txt"),
        ("profiles/page/settings.toml", r"settings\.toml"),
        ("videos/other/report.md", r"other/report\.md"),
        ("videos/demo/../other/report.md", r"\.\./other/report\.md"),
        ("videos/demo", r"videos/demo$"),
    ],
)
def test_write_text_refuses_a_path_outside_the_video_folder(
    project: Project, outside: str, named: str
) -> None:
    video = project.root / "videos/demo"
    with pytest.raises(ValueError, match=named):
        project.files.write_text(video, project.root / outside, "no")


def test_write_text_refuses_a_folder_that_is_not_a_video_folder(project: Project) -> None:
    with pytest.raises(ValueError, match="shared"):
        project.files.write_text(project.root / "shared", project.root / "shared/x.txt", "no")


def test_file_exists_is_true_for_a_file_false_for_a_missing_one_and_for_a_folder(
    project: Project,
) -> None:
    project.write("videos/demo/output/demo-1.mp4", "v")

    assert project.files.file_exists(project.root / "videos/demo/output/demo-1.mp4")
    assert not project.files.file_exists(project.root / "videos/demo/output/demo-2.mp4")
    assert not project.files.file_exists(project.root / "videos/demo/output")


def test_list_video_folders_gives_full_paths_sorted_by_name(project: Project) -> None:
    project.write("videos/zebra/brief.md", "z")
    project.write("videos/demo/input/ship.png", "a")
    project.write("videos/demo/brief.md", "d")
    project.write("profiles/sample/settings.toml", "not a video")

    assert project.files.list_video_folders() == [
        project.root / "videos/demo",
        project.root / "videos/zebra",
    ]


def test_list_video_folders_skips_a_loose_file_under_videos(project: Project) -> None:
    project.write("videos/.DS_Store", "x")
    project.write("videos/demo/brief.md", "d")

    assert project.files.list_video_folders() == [project.root / "videos/demo"]


def test_list_video_folders_is_empty_without_a_videos_folder(project: Project) -> None:
    project.write("profiles/sample/settings.toml", "x")

    assert project.files.list_video_folders() == []


def test_read_text_gives_the_text_of_a_file_in_the_video_folder(project: Project) -> None:
    project.write("videos/demo/pictures/a.png.json", "Zażółć ✓\nline two")
    video = project.root / "videos/demo"

    assert project.files.read_text(video, video / "pictures/a.png.json") == "Zażółć ✓\nline two"


def test_read_text_of_a_missing_file_or_a_folder_is_none(project: Project) -> None:
    project.write("videos/demo/pictures/a.png", "x")
    video = project.root / "videos/demo"

    assert project.files.read_text(video, video / "pictures/none.json") is None
    assert project.files.read_text(video, video / "pictures") is None


def test_read_text_of_a_file_that_is_not_utf8_is_none(project: Project) -> None:
    project.write_bytes("videos/demo/pictures/a.png.json", b"\xff\xfe\x00broken")
    video = project.root / "videos/demo"

    assert project.files.read_text(video, video / "pictures/a.png.json") is None


@pytest.mark.parametrize(
    ("outside", "named"),
    [
        ("shared/logo.txt", r"logo\.txt"),
        ("profiles/page/settings.toml", r"settings\.toml"),
        ("videos/other/report.md", r"other/report\.md"),
        ("videos/demo/../other/report.md", r"\.\./other/report\.md"),
        ("videos/demo", r"videos/demo$"),
    ],
)
def test_read_text_refuses_a_path_outside_the_video_folder(
    project: Project, outside: str, named: str
) -> None:
    project.write(outside, "secret")
    video = project.root / "videos/demo"
    with pytest.raises(ValueError, match=named):
        project.files.read_text(video, project.root / outside)


def test_read_text_refuses_a_folder_that_is_not_a_video_folder(project: Project) -> None:
    with pytest.raises(ValueError, match="shared"):
        project.files.read_text(project.root / "shared", project.root / "shared/x.txt")


def test_121_the_work_folder_size_counts_every_file_below_it(project: Project) -> None:
    video = project.root / "videos/demo"
    assert project.files.work_folder_size(video) == 0
    project.write("videos/demo/work/audio.wav", "12345")
    project.write("videos/demo/work/frames/frame-000001.png", "123")
    project.write("videos/demo/pictures/scene-1-1.png", "not counted")

    assert project.files.work_folder_size(video) == 8


def test_121_only_the_work_folder_of_that_video_is_deleted(project: Project) -> None:
    project.write("videos/demo/brief.md", "brief")
    project.write("videos/demo/output/demo-1.mp4", "video")
    project.write("videos/demo/work/frames/frame-000001.png", "frame")
    project.write("videos/other/work/audio.wav", "sound")
    demo = project.root / "videos/demo"

    project.files.delete_work_folder(demo)
    project.files.delete_work_folder(demo)  # nothing left: does nothing

    assert project.files.work_folder_size(demo) == 0
    assert project.read("videos/demo/brief.md") == "brief"
    assert project.read("videos/demo/output/demo-1.mp4") == "video"
    assert project.read("videos/other/work/audio.wav") == "sound"


@pytest.mark.parametrize("folder", ["shared", "videos", "videos/demo/input", "videos/../videos/x"])
def test_121_a_folder_that_is_not_a_video_is_never_cleaned(project: Project, folder: str) -> None:
    project.write(f"{folder}/work/keep.txt", "keep")

    with pytest.raises(ValueError, match="refusing to delete"):
        project.files.delete_work_folder(project.root / folder)
    with pytest.raises(ValueError, match="refusing to delete"):
        project.files.work_folder_size(project.root / folder)


def test_121_a_work_folder_that_is_a_link_is_not_followed(tmp_path: Path) -> None:
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    (elsewhere / "keep.txt").write_text("keep", encoding="utf-8")
    video = tmp_path / "videos" / "demo"
    video.mkdir(parents=True)
    (video / "work").symlink_to(elsewhere)

    with pytest.raises(OSError, match="videos/demo/work"):
        LocalDiskProjectFiles(tmp_path).delete_work_folder(video)

    assert (elsewhere / "keep.txt").is_file()


def test_b109_the_free_space_is_a_positive_number_of_bytes(project: Project) -> None:
    assert project.files.free_space() > 0


def test_b109_the_fake_has_plenty_of_space_until_a_test_sets_it() -> None:
    fake = FakeProjectFiles(Path("/project"))
    assert fake.free_space() > 10**12
    fake.free_bytes = 5
    assert fake.free_space() == 5


# --- the channels cache: the one file these two calls know (B146) ---


def test_b146_the_channels_cache_is_none_until_written(project: Project) -> None:
    assert project.files.read_channels_cache() is None


def test_b146_the_channels_cache_is_written_and_read_back_and_made_in_a_new_videos_folder(
    project: Project,
) -> None:
    project.files.write_channels_cache('{"a": "বাংলা"}')

    assert project.read("videos/channels.json") == '{"a": "বাংলা"}'
    assert project.files.read_channels_cache() == '{"a": "বাংলা"}'


def test_b146_writing_the_channels_cache_again_replaces_it(project: Project) -> None:
    project.files.write_channels_cache("one")
    project.files.write_channels_cache("two")

    assert project.files.read_channels_cache() == "two"


def test_b146_the_channels_cache_that_is_not_text_reads_as_none(project: Project) -> None:
    project.write_bytes("videos/channels.json", b"\xff\xfe\x00")

    assert project.files.read_channels_cache() is None


def test_b146_the_channels_cache_touches_nothing_else_and_is_no_video(project: Project) -> None:
    project.write("videos/demo/brief.md", "x")

    project.files.write_channels_cache("cache")

    assert project.read("videos/demo/brief.md") == "x"
    assert [folder.name for folder in project.files.list_video_folders()] == ["demo"]
