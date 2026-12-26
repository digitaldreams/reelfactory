"""B112 and B19: a lost connection counts as "gave nothing" for Draw Things (README 142).

`DrawThingsPainting` is shared by the painter and the changer, so its tests cover both. A
picture sent to paint from is the big request that makes the drop certain.
"""

import os
import socket

import pytest
from dropping_server import (
    a_server_that_resets_while_the_request_is_sent,
    a_server_with_a_broken_answer,
)
from PIL import Image

from reelfactory.adapters.drawthings.painting import DrawThingsPainting
from reelfactory.domain.errors import ToolNotReadyError

SIZE = (512, 512)


def painting_at(url: str, tries: int = 1, timeout: float = 0.2) -> DrawThingsPainting:
    return DrawThingsPainting(
        url=url,
        model="m.ckpt",
        steps=4,
        guidance=1.0,
        sampler="Euler",
        tries=tries,
        wait_seconds=0,
        timeout_seconds=timeout,
        ready_timeout_seconds=1,
        sleep=lambda _: None,
        fix_hint="check the options",
    )


def a_big_noisy_picture() -> Image.Image:
    """About 12 MB of noise, which PNG cannot shrink: the request body is huge."""
    return Image.frombytes("RGB", (2000, 2000), os.urandom(2000 * 2000 * 3))


def test_b112_a_drop_while_the_picture_is_sent_gives_nothing() -> None:
    with a_server_that_resets_while_the_request_is_sent() as url:
        picture = painting_at(url, timeout=5).paint("a boat", SIZE, a_big_noisy_picture())

    assert picture is None


@pytest.mark.parametrize("cut_off", [False, True], ids=["stalls", "cut-off"])
@pytest.mark.parametrize("status", [422, 503])
def test_b112_an_error_answer_that_stalls_or_is_cut_off_gives_nothing(
    cut_off: bool, status: int
) -> None:
    """Also a 4xx whose words cannot be read: the next try reads them."""
    with a_server_with_a_broken_answer(status, cut_off) as url:
        assert painting_at(url).paint("a boat", SIZE) is None


def test_b112_a_refused_connection_is_still_not_running() -> None:
    with socket.socket() as taken:
        taken.bind(("127.0.0.1", 0))
        port = taken.getsockname()[1]
    with pytest.raises(ToolNotReadyError, match="is not running"):
        painting_at(f"http://127.0.0.1:{port}").paint("a", SIZE)
