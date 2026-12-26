"""Small checks of option values, shared by the ComfyUI adapters."""


def is_number(value: object) -> bool:
    """A real number; Python counts True and False as numbers, but a profile means no such thing."""
    return isinstance(value, int | float) and not isinstance(value, bool)
