"""Reading and writing the cache `videos/channels.json` (B146).

A cache that is missing is empty. One that cannot be used is made again and the human is told
in one line: it is only a copy of what the places said, so it never stops a run. The reader
only says it could not be read; each caller adds what it does about it.
"""

from pydantic import ValidationError

from reelfactory.domain.channels import ChannelsCache
from reelfactory.domain.project_layout import CHANNELS_FILE, VIDEOS_FOLDER
from reelfactory.ports.project_files import ProjectFiles


def read_channels_cache(files: ProjectFiles) -> tuple[ChannelsCache, str | None]:
    """The cache, and a line saying so when it was there but could not be used."""
    text = files.read_channels_cache()
    if text is None:
        return ChannelsCache(), None
    try:
        return ChannelsCache.model_validate_json(text), None
    except ValidationError:
        return ChannelsCache(), f"{VIDEOS_FOLDER}/{CHANNELS_FILE} could not be read"


def write_channels_cache(files: ProjectFiles, cache: ChannelsCache) -> None:
    """Save the cache as readable JSON."""
    files.write_channels_cache(cache.model_dump_json(indent=2) + "\n")
