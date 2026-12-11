"""Tests for the grey frame, the one small picture the video checks compare (B60)."""

import pytest

from reelfactory.domain.inspection import GreyFrame


def test_a_frame_needs_exactly_width_times_height_pixels() -> None:
    with pytest.raises(ValueError, match="width times height"):
        GreyFrame(2, 2, b"abc")


def test_the_mean_level_and_the_mean_difference_are_per_pixel_averages() -> None:
    dark = GreyFrame(2, 1, bytes([0, 10]))
    light = GreyFrame(2, 1, bytes([20, 10]))

    assert dark.mean_level() == 5
    assert dark.mean_difference(light) == 10
    assert dark.mean_difference(dark) == 0


def test_frames_of_different_sizes_cannot_be_compared() -> None:
    with pytest.raises(ValueError, match="different sizes"):
        GreyFrame.flat(0, 2, 2).mean_difference(GreyFrame.flat(0, 3, 3))
