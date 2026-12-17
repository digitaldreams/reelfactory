"""The project's `.env` reader (README 104, 107): plain lines, environment wins, nothing else."""

from pathlib import Path

import pytest

from reelfactory.domain.errors import ProfileWrongError
from reelfactory.wiring.secrets import read_secrets

NAME = "ELEVENLABS_API_KEY"


def test_a_key_is_read_from_the_env_file(tmp_path: Path) -> None:
    (tmp_path / ".env").write_text(f"{NAME}=from-file\n", encoding="utf-8")

    assert read_secrets(tmp_path, [NAME], {}) == {NAME: "from-file"}


def test_comments_blank_lines_quotes_and_other_names_are_handled(tmp_path: Path) -> None:
    (tmp_path / ".env").write_text(
        f'# my keys\n\nOTHER=x\n  {NAME} = "quoted=value"  \n', encoding="utf-8"
    )

    assert read_secrets(tmp_path, [NAME], {}) == {NAME: "quoted=value"}


def test_an_environment_variable_wins_over_the_file(tmp_path: Path) -> None:
    (tmp_path / ".env").write_text(f"{NAME}=from-file\n", encoding="utf-8")

    assert read_secrets(tmp_path, [NAME], {NAME: "from-environment"}) == {NAME: "from-environment"}


def test_the_environment_alone_is_enough(tmp_path: Path) -> None:
    assert read_secrets(tmp_path, [NAME], {NAME: "from-environment"}) == {NAME: "from-environment"}


def test_a_missing_file_or_empty_value_leaves_the_key_out(tmp_path: Path) -> None:
    assert read_secrets(tmp_path, [NAME], {}) == {}
    (tmp_path / ".env").write_text(f"{NAME}=\n", encoding="utf-8")
    assert read_secrets(tmp_path, [NAME], {}) == {}


def test_only_the_asked_for_names_are_returned(tmp_path: Path) -> None:
    (tmp_path / ".env").write_text("OPENAI_API_KEY=other\n", encoding="utf-8")

    assert read_secrets(tmp_path, [NAME], {}) == {}


def test_export_prefix_and_trailing_comments_are_not_part_of_the_value(tmp_path: Path) -> None:
    (tmp_path / ".env").write_text(
        f"export {NAME}=abc#def # my key\nOTHER='quoted # kept' # note\n", encoding="utf-8"
    )

    assert read_secrets(tmp_path, [NAME, "OTHER"], {}) == {
        NAME: "abc#def",
        "OTHER": "quoted # kept",
    }


def test_an_env_file_that_is_not_utf8_text_is_named_in_the_error(tmp_path: Path) -> None:
    (tmp_path / ".env").write_bytes(b"\xff\xfe\x00bad")

    with pytest.raises(ProfileWrongError, match=r"cannot read .*\.env"):
        read_secrets(tmp_path, [NAME], {})
