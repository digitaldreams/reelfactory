"""Contract tests for the reel page port: the fake and the Jinja2 adapter."""

import pytest
from detail_parts import Reel, finished_reel

from reelfactory.adapters.fakes import FakeReelPageDrawer
from reelfactory.adapters.jinja import JinjaReelPageDrawer
from reelfactory.domain.reel_detail import ReelDetail
from reelfactory.ports.reel_page import ReelPageDrawer


@pytest.fixture(params=[FakeReelPageDrawer, JinjaReelPageDrawer], ids=["fake", "jinja"])
def drawer(request: pytest.FixtureRequest) -> ReelPageDrawer:
    return request.param()


def detail_of_a_reel_never_built() -> ReelDetail:
    return Reel().detail()


def test_b141_the_page_is_text_that_names_the_reel(drawer: ReelPageDrawer) -> None:
    page = drawer.draw(detail_of_a_reel_never_built())

    assert "demo" in page


def test_b141_the_same_value_gives_the_same_page(drawer: ReelPageDrawer) -> None:
    detail = finished_reel().detail()

    assert drawer.draw(detail) == drawer.draw(detail)


def test_b141_a_title_in_bangla_is_kept(drawer: ReelPageDrawer) -> None:
    detail = detail_of_a_reel_never_built().model_copy(update={"title": "কফির গল্প"})

    assert "কফির গল্প" in drawer.draw(detail)
