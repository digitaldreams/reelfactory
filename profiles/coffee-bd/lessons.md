# Where each lesson went (B100)

For humans; the engine does not read this file. Every lesson of the coffee project (`LESSONS.md` there, L01 to
L85, with the numbers the old project left free) ends up in one place where it can act. The test
`tests/test_lessons_map.py` keeps this table true.

The last column names the home. A row may have several, separated by `;` (so a reason never holds one):

- `check: name` is an engine check (`src/reelfactory/application/checks.py`), switched on in `settings.toml`.
- `guide: Heading` is a rule under that heading of `guide.md` (its number left out), which names the L number.
- `prompt: file` is a prompt of this profile in `prompts/`.
- `engine: Bnn` is an engine behaviour in `docs/behaviour.md`.
- `not taken: reason` matches "Not taken" in `docs/behaviour.md`.

| # | Rule in one line | Where |
|---|---|---|
| L01 | A painting made for each shot; one picture at most 3 times and 2 in a row | check: same_picture_per_video; check: same_picture_in_a_row; guide: A picture for each shot |
| L02 | Paint the subject into its scene, one light, real shadows | guide: A picture for each shot; prompt: picture-style.md |
| L03 | Subject big, and vary the angle | guide: A picture for each shot; prompt: picture-style.md; check: empty_frame |
| L04 | Every shot has life | guide: Every shot has life; check: still_seconds; check: frozen_seconds; check: held_view |
| L05 | Hard cut between two halves of a split line; dissolve only between calm, different places | guide: Every shot has life; engine: B44 |
| L06 | Paintings fill the frame; never ask for a blank top | guide: A picture for each shot; prompt: picture-check.md; engine: B18 |
| L07 | No text in a painting | check: printed_words; prompt: picture-check.md; guide: A picture for each shot |
| L08 | Pictures are made at a size that stays sharp | engine: B10 |
| L09 | Lived-in sets | guide: A picture for each shot; prompt: picture-check.md |
| L10 | Flat icons on an empty page look like a slide | not taken: there are no flat scenes, every picture is painted (README decision 5) |
| L11 | Mechanism topics stay flat | guide: A picture for each shot |
| L12 | Something that grows is a set of matching painted steps | guide: A picture for each shot |
| L13 | Never mix flat and painted on one scene | not taken: there is no flat look, pictures are files (README decision 5) |
| L14 | Camera moves are slow and gentle, each with a reason from its line; up to 10 moving scenes, at most 4 special moves and 1 crane, no pan or tilt straight after its opposite | check: camera_moves_per_video; check: special_moves_per_video; check: cranes_per_video; check: opposite_moves_in_a_row; guide: Camera moves |
| L15 | No moving scenes, because there is no motion tool (README 125; it was up to 2); no people, no camera in them | check: moving_scenes_per_video; engine: B43 |
| L16 | Hook: full first frame, title of 5 words or fewer, motion in the first second, voice at once | check: words_in_title; check: hook_full_frame; check: hook_pop_in; check: hook_motion; check: hook_voice; guide: The hook (scene 1) |
| L17 | As few people as possible: hands only, never a face | guide: A picture for each shot; prompt: picture-check.md |
| L18 | Animals in natural colour; a strong model picks among the options | guide: A picture for each shot; prompt: picture-check.md; engine: B12 |
| L19 | Steam is painted and moved, never drawn by code | not taken: nothing is drawn in code (README decision 5), moving steam waits for a motion tool (README 125) |
| L20 | The title must stay readable on frame 0 | guide: The hook (scene 1); engine: B54 |
| L30 | One idea or one hero per video | guide: One idea per video |
| L31 | No background music; effects at 0.2 to 0.4 | check: sound_effects_per_scene; check: loudest_sound_effect; guide: Sound; engine: B55 |
| L32 | Cue labels early, never in the last 0.5 s of a line | check: label_before_line_end; check: label_seconds; guide: Labels and text on screen |
| L33 | A short scene comes in with a hard cut | check: short_scene_dissolve; guide: Labels and text on screen |
| L34 | About 100 to 110 voice words for 55 to 60 s | check: words_per_voice_line; check: video_seconds; guide: Spoken Bangla |
| L50 | Art review after every build, against the approved reference | engine: B70 |
| L51 | Look at a frame sheet; the owner's verdict is recorded | engine: B58; guide: Verdicts |
| L52 | Every scene stays on the topic; facts need a source, not certainty | guide: One idea per video; guide: Facts |
| L53 | Spoken Bangla sounds like talk, not a report | guide: Spoken Bangla |
| L54 | Write how Bangladeshis speak | guide: Spoken Bangla |
| L55 | Never change a video's files while its build runs | engine: B92 |
| L56 | A usage limit is waited out | engine: B93 |
| L57 | Per-picture checks on a cheaper model, the planner and review on the strong one | not taken: the model of each tool is the adapter's option, and there is no planner |
| L58 | Queue at most 3 videos a night | not taken: one brief per run, and the owner decides what runs |
| L59 | Keep the best build; put it back if a fix round is worse | engine: B98 |
| L60 | Only the pictures the brief lists can block a build | engine: B91 |
| L61 | Picture checks never ask for camera effects such as blur | check: question_words; guide: Picture questions (Must show) |
| L62 | A thin blank strip at an edge is cut off | engine: B18 |
| L63 | Never build a scene on a fine texture or size difference | guide: A picture for each shot |
| L64 | The picture shows exactly what the line names | guide: A picture for each shot |
| L65 | Moving scenes use steam, pouring, mist, water, leaves or smoke | guide: Every shot has life |
| L66 | Keep a video to 10 to 12 shots | check: shots_per_video |
| L67 | Local picture checks run on Strata, gemma is the fallback | not taken: one adapter per port, no fallback (Molmo is the vision model, README 117) |
| L68 | Check questions say exactly what is meant | guide: Picture questions (Must show); prompt: picture-check.md |
| L69 | Fact questions name the wrong look and never rely on counts | check: question_words; guide: Picture questions (Must show); engine: B17 |
| L70 | No ambient pollen or dust on paintings | not taken: the engine has no ambient effect |
| L71 | Draw Things is asked 3 times, then that option is skipped | engine: B19 |
| L72 | The first option that passes is taken; the hook gets all options | engine: B11; engine: B12 |
| L73 | Fact questions never ask for a fine shape | check: question_words; guide: Picture questions (Must show) |
| L74 | A "not ready" art review does not start a repaint round | engine: B72 |
| L75 | Warn when the font cannot draw a character | engine: B05; guide: Labels and text on screen |
| L76 | Never write "coffee tree"; coffee is a shrub | check: flagged_words; guide: A picture for each shot; prompt: picture-check.md |
| L77 | Library pictures first, at most 3, never the hook | check: library_pictures; guide: Library pictures |
| L78 | A near pass takes the closest option and is reported | engine: B13; engine: B14 |
| L79 | Checks judge like a viewer on a phone for about 5 s | prompt: picture-check.md; engine: B16 |
| L80 | Avoid printed things in pictures | check: printed_words; guide: A picture for each shot |
| L81 | Painted videos stay painted; a fix round makes a shot easier, never flatter | guide: A picture for each shot |
| L82 | One picture over about 7 s is split; a label sits on calm space | check: picture_seconds; guide: Every shot has life; guide: Labels and text on screen |
| L83 | Hook subject about 40% of the frame; never a must-check for empty space | check: question_words; check: hook_full_frame; guide: The hook (scene 1); guide: Picture questions (Must show) |
| L84 | A broken review answer is asked once more | engine: B73 |
| L85 | An object that returns is described in the same words | guide: A picture for each shot |
