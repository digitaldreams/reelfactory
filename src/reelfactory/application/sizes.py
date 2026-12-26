"""Sizes in plain words, as the Finder shows them: 1 GB is 1000 MB."""

BYTES_PER_MB = 1_000_000
BYTES_PER_GB = 1_000_000_000


def size_text(size: int) -> str:
    """The size in GB from one GB up, else in MB, with one decimal."""
    if size >= BYTES_PER_GB:
        return f"{size / BYTES_PER_GB:.1f} GB"
    return f"{size / BYTES_PER_MB:.1f} MB"
