"""The real OpenAI painter for the tests marked `real` and `paid`.

The smallest picture OpenAI takes (655,360 pixels) at the lowest quality, to cost as little as
possible. Only the key comes from the `.env`, as in the wiring.
"""

from pathlib import Path

from reelfactory.adapters.openai import OpenAiImageGenerator
from reelfactory.wiring.secrets import read_secrets

KEY_NAME = "OPENAI_API_KEY"
PROJECT = Path(__file__).parents[1]
SMALLEST_SIZE = (640, 1024)


def real_openai_painter() -> OpenAiImageGenerator:
    secrets = read_secrets(PROJECT, [KEY_NAME])
    width, height = SMALLEST_SIZE
    return OpenAiImageGenerator(
        api_key=secrets.get(KEY_NAME), quality="low", width=width, height=height
    )
