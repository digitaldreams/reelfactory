"""The `reel` command exists and reports its version from the package metadata."""

from importlib.metadata import version

from typer.testing import CliRunner

from reelfactory.cli import app

runner = CliRunner()


def test_version_flag_prints_the_package_version() -> None:
    result = runner.invoke(app, ["--version"])

    assert result.exit_code == 0
    assert result.output.strip() == version("reelfactory")
