"""How a colour is written: `#RRGGBB`, six hex digits and nothing else."""

from typing import Annotated

from pydantic import Field

type Colour = Annotated[str, Field(pattern=r"^#[0-9a-fA-F]{6}$", strict=True)]
