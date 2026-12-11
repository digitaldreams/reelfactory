"""Turns a picture file into the small JPEG the vision model is shown."""

import base64
import io
from pathlib import Path

from PIL import Image

# 90 keeps the detail the checks look at (a letter, a hand) at about 30 to 110 KB for 768 px.
JPEG_QUALITY = 90


def picture_as_data_url(path: Path, longer_side: int) -> str:
    """The picture shrunk so its longer side is `longer_side`, as a `data:image/jpeg` URL.

    A smaller picture makes the vision model several times quicker with the same answers, so the
    size is an option of the adapter. A picture is never enlarged.
    """
    with Image.open(path) as opened:
        picture = opened.convert("RGB")
    picture.thumbnail((longer_side, longer_side))
    jpeg = io.BytesIO()
    picture.save(jpeg, format="JPEG", quality=JPEG_QUALITY)
    encoded = base64.b64encode(jpeg.getvalue()).decode("ascii")
    return f"data:image/jpeg;base64,{encoded}"
