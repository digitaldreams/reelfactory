"""`reel connect` through Typer: the flag is needed, and a missing key stops with exit 2 (B123)."""

from pathlib import Path

import pytest
from typer.testing import CliRunner

from reelfactory.cli import app

runner = CliRunner()


def test_b123_connect_without_a_place_says_to_add_youtube() -> None:
    result = runner.invoke(app, ["connect"])

    assert result.exit_code == 2
    assert "--youtube" in result.output


def test_b123_connect_youtube_without_keys_names_them_and_shows_no_value(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("YOUTUBE_CLIENT_ID", raising=False)
    monkeypatch.delenv("YOUTUBE_CLIENT_SECRET", raising=False)

    result = runner.invoke(app, ["connect", "--youtube"])

    assert result.exit_code == 2
    assert "YOUTUBE_CLIENT_ID" in result.output
    assert "YOUTUBE_CLIENT_SECRET" in result.output
    assert not (tmp_path / ".env").exists()


def test_b124_connect_without_a_place_says_to_add_either_flag() -> None:
    result = runner.invoke(app, ["connect"])

    assert result.exit_code == 2
    assert "--facebook" in result.output


def test_b124_connect_with_both_flags_says_one_place_at_a_time() -> None:
    result = runner.invoke(app, ["connect", "--youtube", "--facebook"])

    assert result.exit_code == 2
    assert "one place at a time" in result.output


def test_b124_connect_facebook_without_keys_names_them_and_asks_for_no_token(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("FACEBOOK_APP_ID", raising=False)
    monkeypatch.delenv("FACEBOOK_APP_SECRET", raising=False)
    monkeypatch.delenv("FACEBOOK_PAGE_TOKEN", raising=False)

    result = runner.invoke(app, ["connect", "--facebook"])

    assert result.exit_code == 2
    assert "FACEBOOK_APP_ID" in result.output
    assert "FACEBOOK_APP_SECRET" in result.output
    assert not (tmp_path / ".env").exists()
