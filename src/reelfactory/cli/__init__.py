"""The `reel` command line: parses arguments, calls the engine, prints. No business logic."""

from importlib.metadata import version
from pathlib import Path
from typing import Annotated

import typer

from reelfactory.application.outcome import RunOutcome
from reelfactory.domain.exit_codes import ExitCode
from reelfactory.wiring import (
    check_brief,
    check_tools,
    clean_up,
    connect_login,
    export_video,
    make_video,
    read_insights,
    show_reel_detail,
    show_reel_list,
    show_script,
    show_status,
    sync_channels,
)

app = typer.Typer(help="reelfactory: brief.md in, video and report out.", no_args_is_help=True)

BriefArgument = Annotated[Path, typer.Argument(help="The brief: <project>/videos/<id>/brief.md")]
ProjectArgument = Annotated[Path, typer.Argument(help="The project folder (default: this one)")]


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
def make(
    brief: BriefArgument,
    pictures_only: Annotated[
        bool,
        typer.Option(
            "--pictures-only",
            help="Only paint the pictures and stop: no voice take, report or video yet.",
        ),
    ] = False,
) -> None:
    """Build the video of the brief and write its report."""
    _print_and_exit(make_video(brief, pictures_only))


@app.command()
def script(brief: BriefArgument) -> None:
    """Print the reel's whole spoken text, to paste into a voice website. Nothing is spoken."""
    outcome = show_script(brief)
    if outcome.exit_code is not ExitCode.BUILT_CLEAN:
        # Not on the normal output: `reel script ... | pbcopy` must never copy an error.
        typer.echo(outcome.message, err=True)
        raise typer.Exit(outcome.exit_code)
    _print_and_exit(outcome)


@app.command()
def doctor(brief: BriefArgument) -> None:
    """Ask every tool the brief's profile needs if it is ready. Exit 0 means all are ready."""
    _print_and_exit(check_tools(brief))


@app.command()
def status(project: ProjectArgument = Path()) -> None:
    """Show where each video's job is and what was flagged."""
    _print_and_exit(show_status(project))


@app.command()
def clean(
    project: ProjectArgument = Path(),
    delete: Annotated[
        bool, typer.Option("--delete", help="Really delete. Without it, only show what would go.")
    ] = False,
) -> None:
    """Free the temporary frames (work/) of finished videos whose last run was before today."""
    _print_and_exit(clean_up(project, delete))


@app.command()
def export(
    video_id: Annotated[
        str,
        typer.Argument(
            help="The video's folder name under videos/, or `next` for the next reel "
            "(a folder named next cannot be sent by its id)"
        ),
    ],
    youtube: Annotated[bool, typer.Option("--youtube", help="Send it to YouTube.")] = False,
    facebook: Annotated[bool, typer.Option("--facebook", help="Send it to Facebook.")] = False,
    at: Annotated[
        str | None,
        typer.Option(
            "--at",
            help='Schedule it, in this Mac\'s time, like "2027-01-05 19:00". Without it: a draft.',
        ),
    ] = None,
    again: Annotated[
        bool, typer.Option("--again", help="Send a build again that was already sent.")
    ] = False,
    show: Annotated[
        bool,
        typer.Option(
            "--show", help="With `next`: say which reel would go and what, and send nothing."
        ),
    ] = False,
) -> None:
    """Upload the finished video as a draft, or scheduled. It never publishes at once.

    `reel export next` syncs first, then sends the next reel only.
    """
    _print_and_exit(export_video(Path(), video_id, youtube, facebook, at, again, show))


@app.command()
def insights(
    video_id: Annotated[
        str | None, typer.Argument(help="One video's folder name under videos/ (default: all)")
    ] = None,
) -> None:
    """Show the numbers of the reels you exported. It only reads."""
    _print_and_exit(read_insights(Path(), video_id))


@app.command()
def sync() -> None:
    """Read YouTube and Facebook, match their videos to our reels and save what they said.

    It only reads.
    """
    _print_and_exit(sync_channels(Path()))


@app.command(name="list")
def list_reels(
    sync: Annotated[
        bool, typer.Option("--sync", help="Read YouTube and Facebook first, as `reel sync` does.")
    ] = False,
) -> None:
    """Show every reel by number and the next one to publish.

    Each reel has its status, its published date and its numbers.
    """
    _print_and_exit(show_reel_list(Path(), sync))


@app.command()
def detail(
    video_id: Annotated[str, typer.Argument(help="The video's folder name under videos/")],
) -> None:
    """Write the reel's page (detail.html) and open it. It only reads."""
    _print_and_exit(show_reel_detail(Path(), video_id))


@app.command()
def connect(
    youtube: Annotated[
        bool, typer.Option("--youtube", help="Log in to YouTube in the browser.")
    ] = False,
    facebook: Annotated[
        bool, typer.Option("--facebook", help="Log in to Facebook with a token you paste.")
    ] = False,
) -> None:
    """Log in to a place you export to; the login is saved in the project's .env."""
    _print_and_exit(connect_login(Path(), youtube, facebook))
