"""Tests for "made from": digests, adapter text and the up-to-date check (B90, station side)."""

from pathlib import Path

from reelfactory.application.brief_reader import read_brief
from reelfactory.application.made_from import (
    adapter_text,
    digest_of_made_from,
    is_up_to_date,
    short_digest,
)
from reelfactory.application.profile_loader import load_profile
from reelfactory.domain.job import Job, Station, StationRecord
from reelfactory.domain.profile import PROFILE_FILES, ToolPort

SAMPLE = Path(__file__).parents[2] / "profiles" / "sample"
BRIEF = (
    '+++\nschema = 1\nid = "demo"\nprofile = "sample"\ntitle = "T"\n+++\n\n'
    "## Scene 1\n- Line: Hello there.\n- Picture: A ship\n"
)


def sample_profile_text(extra: str = "") -> dict[str, str]:
    texts = {path: (SAMPLE / path).read_text() for path in PROFILE_FILES}
    texts["settings.toml"] += extra
    return texts


def test_a_digest_is_short_and_changes_with_the_text() -> None:
    assert len(short_digest("a long prompt")) == 16
    assert short_digest("a long prompt") == short_digest("a long prompt")
    assert short_digest("a long prompt") != short_digest("another prompt")


def test_the_digest_of_a_made_from_ignores_key_order() -> None:
    assert digest_of_made_from({"a": "1", "b": "2"}) == digest_of_made_from({"b": "2", "a": "1"})
    assert digest_of_made_from({"a": "1"}) != digest_of_made_from({"a": "2"})


def test_the_adapter_text_holds_the_name_and_the_options_in_sorted_order() -> None:
    profile = load_profile("sample", sample_profile_text())
    assert adapter_text(profile, ToolPort.ALIGNER) == "fake()"
    plain = sample_profile_text()["settings.toml"]
    old = '[adapters.aligner]\nuse = "fake"'
    changed = plain.replace(old, old + "\noptions = { b = 2, a = 1 }")
    texts = sample_profile_text() | {"settings.toml": changed}
    assert adapter_text(load_profile("sample", texts), ToolPort.ALIGNER) == "fake(a=1, b=2)"


def test_b90_a_result_is_up_to_date_only_when_its_made_from_is_the_same() -> None:
    record = StationRecord(
        scene_number=1, station=Station.PICTURES, result="x.png", made_from={"scene.picture": "a"}
    )
    job = Job(brief=read_brief(BRIEF)).with_record(record)
    assert is_up_to_date(job, 1, Station.PICTURES, {"scene.picture": "a"})
    assert not is_up_to_date(job, 1, Station.PICTURES, {"scene.picture": "b"})
    assert not is_up_to_date(job, 2, Station.PICTURES, {"scene.picture": "a"})
    assert not is_up_to_date(job, 1, Station.VOICE, {"scene.picture": "a"})
