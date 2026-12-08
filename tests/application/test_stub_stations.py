"""Tests for the stub stations Check, Review and Report: they only record that they ran."""

import pytest
from factory_line import FactoryLine, job_of

from reelfactory.application.check import CheckStation
from reelfactory.application.report import ReportStation
from reelfactory.application.review import ReviewStation
from reelfactory.application.station import StationRunner
from reelfactory.domain.errors import UnknownError
from reelfactory.domain.job import Job, Station

STUBS: list[tuple[StationRunner, Station]] = [
    (CheckStation(), Station.CHECK),
    (ReviewStation(), Station.REVIEW),
    (ReportStation(), Station.REPORT),
]
STATIONS = [station for station, _ in STUBS]


@pytest.fixture
def rendered(factory: FactoryLine) -> Job:
    return factory.render.run(factory.made_before_motion(job_of("One.|A ship")))


@pytest.mark.parametrize(("station", "name"), STUBS)
def test_a_stub_records_that_it_ran_and_uses_no_tool(
    station: StationRunner, name: Station, rendered: Job
) -> None:
    result = station.run(rendered)

    record = result.record_for(None, name)
    assert record is not None
    assert record.result == ""
    assert "depends.render" in record.made_from
    assert station.tools_used == ()


@pytest.mark.parametrize("station", STATIONS)
def test_b90_station_side_a_stub_is_skipped_while_the_render_is_unchanged(
    station: StationRunner, rendered: Job
) -> None:
    first = station.run(rendered)

    assert station.run(first) == first


@pytest.mark.parametrize("station", STATIONS)
def test_a_stub_before_the_render_is_an_unknown_error(
    station: StationRunner,
) -> None:
    with pytest.raises(UnknownError, match="rendered"):
        station.run(job_of("One.|A ship"))
