"""A test helper: a video check's findings as plain (scene, message) pairs.

The video checks return `VideoFinding`s, which also carry the second they are about. Most tests
only care about the scene and the wording, and compare them with a list of pairs.
"""

import re

from reelfactory.application.video_checks import VideoFinding


def pairs(findings: list[VideoFinding]) -> list[tuple[int | None, str]]:
    return [(finding.scene_number, finding.message) for finding in findings]


def second_named_in(finding: VideoFinding) -> float:
    """The time the message writes after "at" or "from", such as 1.50 in "clipping at 1.50 s".

    The message rounds to a hundredth of a second, so compare it with `approx(..., abs=0.005)`.
    """
    match = re.search(r"(?:at|from) (\d+\.\d+) s", finding.message)
    assert match is not None, finding.message
    return float(match.group(1))
