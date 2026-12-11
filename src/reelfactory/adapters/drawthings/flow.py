"""Optical flow: the motion of Wan's frames, applied to the sharp original picture (B40, B41).

Wan's own frames are small, soft and drift in colour. Only their motion is kept: the flow from
the first frame to each later frame says where every point moved, and that bends the original
painting, so its colours and brush detail stay. Frame 0 is the painting itself.

OpenCV and NumPy are imported only by the adapter's flow and motion modules (decision 88).
"""

from collections.abc import Iterator
from dataclasses import dataclass

import cv2
import numpy as np
from cv2.typing import MatLike
from numpy.typing import NDArray

Picture = MatLike  # height x width x 3 colours, in OpenCV's blue-green-red order
Map = MatLike  # one number for each pixel

# How the flow is measured and calmed. They are the tuned values of the coffee project and
# describe the method, not the look, so they are not profile options.
FLOW_BLUR = 6  # smooths each flow field, in pixels of Wan's frame
FRAMES_AVERAGED_EACH_SIDE = 3  # averaging neighbouring frames keeps the slow sway, drops the jitter
WEIGHT_BLUR = 8  # softens the edge between the part that moves and the part that stays, in pixels


@dataclass(frozen=True)
class Strength:
    """How far the picture may move: the movement aimed for, and the most Wan's is scaled."""

    target_pixels: float
    max_gain: float


def motion_weights(width: int, height: int, ground_line: float, full_motion_at: float) -> Map:
    """How much each pixel may move, 0 to 1: a vertical ramp (decision 89, B41).

    `ground_line` and `full_motion_at` are shares of the height counted from the top. At and
    below the ground line nothing moves; from there the weight grows to 1 at `full_motion_at`
    and stays 1 above it.
    """
    rows = np.arange(height, dtype=np.float32) / height
    ramp = np.clip((ground_line - rows) / (ground_line - full_motion_at), 0, 1)
    weights = np.repeat(ramp[:, np.newaxis], width, axis=1).astype(np.float32)
    return cv2.GaussianBlur(weights, (0, 0), WEIGHT_BLUR)


def match_colours(frame: Picture, reference: Picture) -> Picture:
    """Give `frame` the reference's mean and spread per colour, so drift is not read as motion."""
    matched = frame.astype(np.float32)
    target = reference.astype(np.float32)
    for channel in range(3):
        colour = matched[..., channel]
        wanted = target[..., channel]
        matched[..., channel] = (colour - colour.mean()) / (
            colour.std() + 1e-6
        ) * wanted.std() + wanted.mean()
    return np.clip(matched, 0, 255).astype(np.uint8)


def bend_the_still(
    still: Picture, wan_frames: list[Picture], weights: Map, strength: Strength
) -> Iterator[Picture]:
    """The still bent by each Wan frame's motion, one picture per Wan frame, frame 0 unbent."""
    flows = _calm(_flows_from_the_first(wan_frames))
    flows -= flows[0]  # frame 0 is exactly the still, so the scene opens on it
    height, width = still.shape[:2]
    flow_height, flow_width = flows.shape[1:3]
    scale_x, scale_y = width / flow_width, height / flow_height
    gain = _gain(
        flows,
        cv2.resize(weights, (flow_width, flow_height), interpolation=cv2.INTER_AREA),
        (scale_x, scale_y),
        strength,
    )
    columns, rows = np.meshgrid(
        np.arange(width, dtype=np.float32), np.arange(height, dtype=np.float32)
    )
    for flow in flows:
        big = cv2.resize(flow, (width, height), interpolation=cv2.INTER_CUBIC) * gain
        move_x = big[..., 0] * scale_x * weights
        move_y = big[..., 1] * scale_y * weights
        # Each output pixel is taken from the still at the position the flow moved it to.
        yield cv2.remap(
            still, columns + move_x, rows + move_y, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT
        )


def _flows_from_the_first(wan_frames: list[Picture]) -> NDArray[np.float32]:
    """For each frame t, where each of its pixels sits in the first frame (Farneback flow).

    The flow runs from frame t to frame 0: it says, for every pixel of frame t, where that
    content was in frame 0. That is the direction `remap` needs to pull pixels from the still.
    """
    reference = wan_frames[0]
    reference_grey = cv2.cvtColor(reference, cv2.COLOR_BGR2GRAY)
    height, width = reference_grey.shape
    flows = np.empty((len(wan_frames), height, width, 2), np.float32)
    for number, frame in enumerate(wan_frames):
        grey = cv2.cvtColor(match_colours(frame, reference), cv2.COLOR_BGR2GRAY)
        flow = cv2.calcOpticalFlowFarneback(
            grey,
            reference_grey,
            None,
            # The tuned values of the coffee project.
            pyr_scale=0.5,
            levels=4,
            winsize=21,
            iterations=5,
            poly_n=7,
            poly_sigma=1.5,
            flags=0,
        )
        flows[number] = cv2.GaussianBlur(flow, (0, 0), FLOW_BLUR)
    return flows


def _calm(flows: NDArray[np.float32]) -> NDArray[np.float32]:
    """Each flow averaged with its neighbours in time."""
    each_side = FRAMES_AVERAGED_EACH_SIDE
    calmed = np.empty_like(flows)
    for number in range(len(flows)):
        neighbours = flows[max(0, number - each_side) : number + each_side + 1]
        calmed[number] = neighbours.mean(axis=0)
    return calmed


def _gain(
    flows: NDArray[np.float32], weights: Map, scale: tuple[float, float], strength: Strength
) -> float:
    """Wan's motion varies from run to run: scale it so the biggest movement is near the target."""
    scale_x, scale_y = scale
    biggest = max(
        float((np.hypot(flow[..., 0] * scale_x, flow[..., 1] * scale_y) * weights).max())
        for flow in flows
    )
    wanted = strength.target_pixels / max(biggest, 1e-3)
    return min(strength.max_gain, max(1.0, wanted))
