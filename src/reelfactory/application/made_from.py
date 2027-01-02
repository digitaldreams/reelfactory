"""What a result was made from, and whether it is still up to date (B90, station side).

A station builds a `made_from` dictionary of everything its result depends on. A rerun builds
it again and compares it with the one saved in the job: the same means the result is skipped.
The keys are plain and readable:

- `scene.line`, `scene.mood`, `scene.picture`, `scene.image`: the scene's fields that were used
- `prompt.<name>`: a short digest of a profile prompt, for example `prompt.picture-style`
- `adapter.<port>`: the adapter chosen for a port with its options, for example
  `adapter.image_generator`. With `[pictures] when_painter_changes = "keep"` the painter's two
  keys, `adapter.image_generator` and `adapter.picture_changer`, are left out of the comparison
  (README 147): see `same_apart_from`. The setting itself is in no `made_from`
- `questions.checks`, `questions.facts`: digests of a scene's picture questions
- `pictures.options`: how many options a description gets
- `language`: the profile's language
- `file.<name>`: the fingerprint of a file that was read, for example `file.sounds/birds.wav`;
  a voice record also holds the one of its own sound file, `file.voice/scene-1.wav`, and an old
  record without it is still good while the file exists (README 138)
- `brief.scene_order`: the scene numbers in brief order, for a result laid out in that order
- `video.size`, `timing`, `sound.effects_level`, `sheets`, `finish`, `end_card`: the profile's
  numbers the timeline and the finisher use
- `brief.title`: the title shown at the start
- `scene.<n>.camera`, `scene.<n>.camera_move`, `scene.<n>.transition`, `scene.<n>.labels`,
  `scene.<n>.sounds`: what the brief and the profile say about one scene's look and sound
- `scene.<n>.stops`, `journey`: a traveller's stops and the profile's journey look, only when a
  scene has a traveller
- `scene.<n>.effects`, `effects`, `sound.fade_out`: a scene's effects, the profile's look for them
  and its sound fade, only when a scene has effects or sounds
- `scene.changes`, `prompt.picture-change`, and at Render `scene.<n>.changes` and
  `depends.changes.<n>`: a scene that changes in steps, only when it has a `Change`
- `depends.voice.<n>`: a scene's voice record, take or draft; see `voice_key`
- `depends.motion.<n>`: a scene's clip, when it has one (the clip, not the picture, is drawn)
- `depends.<station>`: a short digest of another result's `made_from` (used from T1.9b)
"""

import hashlib
from pathlib import Path

from reelfactory.domain.job import Job, Station, StationRecord
from reelfactory.domain.profile import Profile, ToolPort
from reelfactory.ports.project_files import ProjectFiles

DIGEST_LENGTH = 16


def short_digest(text: str) -> str:
    """A short fixed-size stand-in for a long text, so the job does not hold prompts."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:DIGEST_LENGTH]


def digest_of_made_from(made_from: dict[str, str]) -> str:
    """A short digest of a whole `made_from`, for a result that depends on another result."""
    lines = (f"{key}={value}" for key, value in sorted(made_from.items()))
    return short_digest("\n".join(lines))


def voice_key(scene_number: int) -> str:
    """The Render record's key for a scene's voice; the export check reads it back (B121)."""
    return f"depends.voice.{scene_number}"


def voice_is_the_rendered_one(
    render: StationRecord, voice: StationRecord | None, scene_number: int
) -> bool:
    """True when the video was made from this voice record, as it is now (B121, B138, B139).

    The Render record holds a digest of each scene's voice record as it was at render time. A
    scene with no voice record, a Render record with no digest for it, or a voice record that
    changed since (a take cut after the render) is not the one the video was made from.
    `reel export` and the detail page both ask here, so they never disagree.
    """
    rendered = render.made_from.get(voice_key(scene_number))
    if voice is None or rendered is None:
        return False
    return digest_of_made_from(voice.made_from) == rendered


def adapter_text(profile: Profile, port: ToolPort) -> str:
    """The profile's choice for a port as one text: the adapter's name and its options, sorted."""
    choice = profile.settings.adapters[port]
    options = ", ".join(f"{key}={value}" for key, value in sorted(choice.options.items()))
    return f"{choice.use}({options})"


def is_up_to_date(
    job: Job, scene_number: int | None, station: Station, made_from: dict[str, str]
) -> bool:
    """True when the job already holds this station's result for the scene, made from the same."""
    record = job.record_for(scene_number, station)
    return record is not None and record.made_from == made_from


def painter_key_to_ignore(profile: Profile, key: str) -> str | None:
    """The painter's key to leave out of a comparison: only on a page that keeps its pictures.

    Both picture stations ask here, so "keep" means one thing (README 147).
    """
    if profile.settings.pictures.when_painter_changes == "keep":
        return key
    return None


def same_apart_from(first: dict[str, str], second: dict[str, str], ignored_key: str | None) -> bool:
    """True when two records are the same, not counting one named key (README 147).

    The key may be different, or missing on either side; every other key must match exactly.
    `None` ignores nothing, which is how a page that repaints compares. Pictures, Changes and the
    notes beside pictures all compare through this, so "the painter does not count" means one
    thing everywhere.
    """
    return _without(first, ignored_key) == _without(second, ignored_key)


def _without(record: dict[str, str], ignored_key: str | None) -> dict[str, str]:
    return {key: value for key, value in record.items() if key != ignored_key}


def file_key(result: str) -> str:
    """The `made_from` key that holds the fingerprint of a result's own file."""
    return f"file.{result}"


def sound_is_still_good(
    job: Job,
    scene_number: int,
    made_from: dict[str, str],
    video_folder: Path,
    files: ProjectFiles,
) -> bool:
    """True when a scene's voice is made from the same and its sound file is still the one made.

    A deleted file is not good. A record without a fingerprint of its file is an old one: it is
    accepted when the file exists and is never rewritten, because the render's `depends.voice`
    digest is taken from it (README 138).
    """
    record = job.record_for(scene_number, Station.VOICE)
    if record is None:
        return False
    sound = video_folder / record.result
    if not files.file_exists(sound):
        return False
    recorded = dict(record.made_from)
    fingerprint = recorded.pop(file_key(record.result), None)
    if recorded != made_from:
        return False
    return fingerprint is None or fingerprint == files.fingerprint(sound)
