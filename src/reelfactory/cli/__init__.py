"""The `reel` command line: parses arguments, calls the engine, prints. No business logic."""

from importlib.metadata import version
from pathlib import Path
from typing import Annotated

import typer

from reelfactory.application.outcome import RunOutcome
from reelfactory.wiring import check_brief, check_tools, make_video, show_status

app = typer.Typer(help="reelfactory: brief.md in, video and report out.", no_args_is_help=True)

BriefArgument = Annotated[Path, typer.Argument(help="The brief: <project>/videos/<id>/brief.md")]


def _print_version_and_exit(requested: bool) -> None:
    if requested:
        typer.echo(version("reelfactory"))
        raise typer.Exit


def _print_and_exit(outcome: RunOutcome) -> None:
    typer.echo(outcome.message)
    raise typer.Exit(outcome.exit_code)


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


@app.command()
def check(brief: BriefArgument) -> None:
    """Check the brief and its profile without building anything."""
    _print_and_exit(check_brief(brief))


@app.command()
def make(brief: BriefArgument) -> None:
    """Build the video of the brief and write its report."""
    _print_and_exit(make_video(brief))


@app.command()
def doctor(brief: BriefArgument) -> None:
    """Ask every tool the brief's profile needs if it is ready. Exit 0 means all are ready."""
    _print_and_exit(check_tools(brief))


@app.command()
def status(
    project: Annotated[
        Path, typer.Argument(help="The project folder (default: this one)")
    ] = Path(),
) -> None:
    """Show where each video's job is and what was flagged."""
    _print_and_exit(show_status(project))
