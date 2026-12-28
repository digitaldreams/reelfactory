"""The project's `.env` reader (README 104, 107): plain lines, environment wins, nothing else."""

import os
from pathlib import Path

import pytest

from reelfactory.domain.errors import ProfileWrongError
from reelfactory.wiring.secrets import read_secrets, save_secret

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


# Saving one secret (B123): the other lines stay, the file ends private.


def test_b123_a_new_env_file_is_made_private(tmp_path: Path) -> None:
    save_secret(tmp_path, NAME, "the-token")

    assert (tmp_path / ".env").read_text(encoding="utf-8") == f"{NAME}=the-token\n"
    assert (tmp_path / ".env").stat().st_mode & 0o777 == 0o600


def test_b123_an_existing_line_is_replaced_in_place_and_every_other_line_kept(
    tmp_path: Path,
) -> None:
    before = f"# keys\n\nA=1\nexport {NAME}=old # note\n  B = 'two words'\n"
    (tmp_path / ".env").write_text(before, encoding="utf-8")

    save_secret(tmp_path, NAME, "new")

    expected = f"# keys\n\nA=1\nexport {NAME}=new\n  B = 'two words'\n"
    assert (tmp_path / ".env").read_text(encoding="utf-8") == expected


def test_b123_a_missing_line_is_appended_even_after_a_file_without_a_final_newline(
    tmp_path: Path,
) -> None:
    (tmp_path / ".env").write_text("A=1", encoding="utf-8")

    save_secret(tmp_path, NAME, "new")

    assert (tmp_path / ".env").read_text(encoding="utf-8") == f"A=1\n{NAME}=new\n"


def test_b123_a_world_readable_env_file_ends_readable_by_the_owner_only(
    tmp_path: Path,
) -> None:
    env = tmp_path / ".env"
    env.write_text("A=1\n", encoding="utf-8")
    env.chmod(0o644)

    save_secret(tmp_path, NAME, "new")

    assert env.stat().st_mode & 0o777 == 0o600
    assert [path.name for path in tmp_path.iterdir()] == [".env"]


def test_b123_a_value_with_spaces_is_quoted_so_it_reads_back_the_same(tmp_path: Path) -> None:
    save_secret(tmp_path, NAME, "two words # here")

    assert read_secrets(tmp_path, [NAME], {}) == {NAME: "two words # here"}


def test_b123_a_value_over_several_lines_is_refused(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="one-line"):
        save_secret(tmp_path, NAME, "a\nb")


def test_b123_every_line_of_a_repeated_name_is_replaced_so_the_reader_sees_the_new_value(
    tmp_path: Path,
) -> None:
    (tmp_path / ".env").write_text("T=old1\nKEEP=1\nexport T=old2\n", encoding="utf-8")

    save_secret(tmp_path, "T", "new")

    assert read_secrets(tmp_path, ["T", "KEEP"], {}) == {"T": "new", "KEEP": "1"}
    assert (tmp_path / ".env").read_text(encoding="utf-8") == "T=new\nKEEP=1\nexport T=new\n"


def test_b123_a_stale_loose_temporary_file_does_not_loosen_the_env_file(tmp_path: Path) -> None:
    stale = tmp_path / f".env.{os.getpid()}.tmp"
    stale.write_text("old", encoding="utf-8")
    stale.chmod(0o644)

    save_secret(tmp_path, "T", "new")

    assert (tmp_path / ".env").stat().st_mode & 0o777 == 0o600
    assert not [p for p in tmp_path.iterdir() if p.name not in (".env", stale.name)]
