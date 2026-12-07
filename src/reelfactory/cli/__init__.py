"""The `reel` command line: parses arguments, calls the engine, prints. No business logic."""

from importlib.metadata import version
from typing import Annotated

import typer

app = typer.Typer(help="reelfactory: brief.md in, video and report out.", no_args_is_help=True)


def _print_version_and_exit(requested: bool) -> None:
    if requested:
        typer.echo(version("reelfactory"))
        raise typer.Exit


@app.callback()
def main(
    show_version: Annotated[
        bool,
        typer.Option(
            "--version",
            help="Print the version and exit.",
            is_eager=True,
            callback=_print_version_and_exit,
        ),
    ] = False,
) -> None:
    """Entry point of the `reel` command."""
