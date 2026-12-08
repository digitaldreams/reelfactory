"""Contract tests for the job store port."""

from pathlib import Path

import pytest

from reelfactory.adapters.fakes import FakeJobStore
from reelfactory.domain.brief import Brief, Scene
from reelfactory.domain.job import Job, Station, StationRecord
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


@pytest.fixture(params=[FakeJobStore], ids=["fake"])
def store(request: pytest.FixtureRequest) -> JobStore:
    return request.param()


def test_save_then_load_gives_an_equal_job(store: JobStore, folder: Path) -> None:
    store.save(folder, make_job())
    assert store.load(folder) == make_job()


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
