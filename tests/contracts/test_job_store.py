"""Contract tests for the job store port."""

from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple

import pytest

from reelfactory.adapters.fakes import FakeJobStore
from reelfactory.adapters.local_disk import LocalDiskJobStore
from reelfactory.domain.brief import Brief, Scene
from reelfactory.domain.errors import UnknownError
from reelfactory.domain.job import (
    Job,
    PictureAnswer,
    PictureDescription,
    PictureOption,
    Station,
    StationRecord,
)
from reelfactory.domain.picture_questions import QuestionKind
from reelfactory.domain.project_layout import JOB_FILE
from reelfactory.ports.job_store import JobStore


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    return tmp_path / "videos" / "demo"


def make_job() -> Job:
    scene = Scene(number=1, line="Zażółć ✓", picture="A branch")
    brief = Brief(schema=1, id="demo", profile="page", title="T", scenes=(scene,))
    record = StationRecord(
        scene_number=1, station=Station.PICTURES, result="pictures/1.png", made_from={"a": "b"}
    )
    return Job(brief=brief, records=(record,))


def break_fake_job(store: JobStore, folder: Path) -> None:
    """The fake keeps the job as text in memory."""
    assert isinstance(store, FakeJobStore)
    store.texts[folder] = "{not json"


def break_disk_job(store: JobStore, folder: Path) -> None:
    """The disk store keeps the job as a file."""
    folder.mkdir(parents=True)
    (folder / JOB_FILE).write_text("{not json", encoding="utf-8")


class StoreCase(NamedTuple):
    """A store to test, with the way to put broken text where that store keeps its job."""

    store: JobStore
    break_saved_job: Callable[[JobStore, Path], None]


@pytest.fixture(
    params=[(FakeJobStore, break_fake_job), (LocalDiskJobStore, break_disk_job)],
    ids=["fake", "disk"],
)
def case(request: pytest.FixtureRequest) -> StoreCase:
    store_class, break_saved_job = request.param
    return StoreCase(store_class(), break_saved_job)


@pytest.fixture
def store(case: StoreCase) -> JobStore:
    return case.store


def test_save_then_load_gives_an_equal_job(store: JobStore, folder: Path) -> None:
    store.save(folder, make_job())
    assert store.load(folder) == make_job()


def test_b22_picture_options_with_their_answers_survive_save_and_load(
    store: JobStore, folder: Path
) -> None:
    answers = (
        PictureAnswer(question="Is it sharp?", kind=QuestionKind.CHECK, answer=False),
        PictureAnswer(question="Is there a flag?", kind=QuestionKind.FACT, answer=None),
    )
    options = (
        PictureOption(
            file="pictures/scene-1-1.png",
            from_description=PictureDescription.MAIN,
            painted=True,
            answers=answers,
        ),
        PictureOption(
            file="pictures/scene-1-2.png", from_description=PictureDescription.MAIN, painted=False
        ),
    )
    record = StationRecord(
        scene_number=1,
        station=Station.PICTURES,
        result="pictures/scene-1-1.png",
        picture_options=options,
    )
    job = Job(brief=make_job().brief, records=(record,))

    store.save(folder, job)

    assert store.load(folder) == job


def test_load_of_a_video_without_a_job_is_none(store: JobStore, folder: Path) -> None:
    assert store.load(folder) is None


def test_saving_again_replaces_the_job(store: JobStore, folder: Path) -> None:
    store.save(folder, make_job())
    empty = Job(brief=make_job().brief)
    store.save(folder, empty)
    assert store.load(folder) == empty


def test_each_video_has_its_own_job(store: JobStore, folder: Path) -> None:
    store.save(folder, make_job())
    assert store.load(folder.parent / "other") is None


def test_a_broken_job_raises_unknown_error(case: StoreCase, folder: Path) -> None:
    case.break_saved_job(case.store, folder)
    store = case.store
    with pytest.raises(UnknownError, match="broken"):
        store.load(folder)


def test_text_in_other_scripts_survives(store: JobStore, folder: Path) -> None:
    job = make_job()
    bangla = job.brief.scenes[0].model_copy(update={"line": "আমি ভাত খাই"})
    job = job.model_copy(update={"brief": job.brief.model_copy(update={"scenes": (bangla,)})})
    store.save(folder, job)
    assert store.load(folder) == job


def test_the_disk_store_leaves_no_temporary_file_behind(folder: Path) -> None:
    LocalDiskJobStore().save(folder, make_job())
    LocalDiskJobStore().save(folder, make_job())
    assert [path.name for path in folder.iterdir()] == [JOB_FILE]
