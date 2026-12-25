"""What a result was made from, and whether it is still up to date (B90, station side).

A station builds a `made_from` dictionary of everything its result depends on. A rerun builds
it again and compares it with the one saved in the job: the same means the result is skipped.
The keys are plain and readable:

- `scene.line`, `scene.mood`, `scene.picture`, `scene.image`: the scene's fields that were used
- `prompt.<name>`: a short digest of a profile prompt, for example `prompt.picture-style`
- `adapter.<port>`: the adapter chosen for a port with its options, for example
  `adapter.image_generator`
- `questions.checks`, `questions.facts`: digests of a scene's picture questions
- `pictures.options`: how many options a description gets
- `language`: the profile's language
- `file.<name>`: the fingerprint of a file that was read, for example `file.sounds/birds.wav`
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
- `depends.motion.<n>`: a scene's clip, when it has one (the clip, not the picture, is drawn)
- `depends.<station>`: a short digest of another result's `made_from` (used from T1.9b)
"""

import hashlib

from reelfactory.domain.job import Job, Station
from reelfactory.domain.profile import Profile, ToolPort

DIGEST_LENGTH = 16


def short_digest(text: str) -> str:
    """A short fixed-size stand-in for a long text, so the job does not hold prompts."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:DIGEST_LENGTH]


def digest_of_made_from(made_from: dict[str, str]) -> str:
    """A short digest of a whole `made_from`, for a result that depends on another result."""
    lines = (f"{key}={value}" for key, value in sorted(made_from.items()))
    return short_digest("\n".join(lines))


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
