# Behaviour list

What the old coffee project does that works, and how we will know the new engine does it too.
A rewrite fails quietly when it loses a hard-won fix, so this list is the acceptance test of the rewrite.

Sources: `~/Sites/coffee`: `LESSONS.md` (L numbers), `HANDOFF.md`, `produce.py`, `assets.py`, `check_reel.py`,
`validate_story.py`, `make_reel.py`, `engine.py`, `move.py`, `art_review.py`, `plan_reel.py`, `claude_cli.py`,
and `teachvid` for the voice.

## How to read it

- **Home** says where the behaviour lives in the new design: a station, an adapter, the profile, or the studio.
  Numbers and taste (sizes, limits, prompts) always go to the profile, never into engine code.
- **Proof** is how a step in `docs/build-order.md` shows that the behaviour works. Most proofs become tests.
- **Open** marks a behaviour whose home depends on a decision that is not made yet (see the end of this file).
- A behaviour leaves this list only by moving to "Not taken", with a reason.

## 1. Intake and validation

| # | Behaviour | From | Home | Proof |
|---|---|---|---|---|
| B01 | An unknown field is caught, so a typo never passes silently | validate_story | Intake | a brief with `Lien:` fails `reel check` |
| B02 | The brief's id must match its folder name | produce.py | Validate | a mismatch fails `reel check` |
| B03 | Every image named in the brief exists, looked up video → page theme → `shared/` | produce.py (ai: keys) | Validate | a missing file fails, a file in `shared/` passes |
| B04 | Every fact has a source link, when the profile asks for facts | produce.py check_facts | Validate | facts without a link fail for coffee, pass for a fiction profile |
| B05 | A warning when the font cannot draw a character of the on-screen text | L75 | Validate | a Bangla label with Inter warns; with Hind Siliguri it does not (decision 62: these Hind Siliguri files do have the en dash) |
| B06 | Validation alone runs in seconds, so the studio agent can fix its own brief before the factory starts | plan_reel.py | `reel check` | `reel check` on a 12-scene brief finishes in under 5 s |
| B07 | Taste checks warn and never stop the build; their limits come from the profile (list below) | validate_story | Validate (brief checks), Render (timing checks, decision 55) + profile | each check has a sample brief that triggers it; changing the profile limit changes the result |

Taste checks to carry over (B07). Each one is a named engine check with its limit in the profile:

| Check | Coffee limit | From |
|---|---|---|
| words in one voice line | 8 to 22, about 8 s | L53 |
| words in the hook line, words in the title | hook short, title ≤ 5 | L16 |
| shots in a video | 10 to 12 | L66 |
| labels in one scene, words in one label | 1 to 3, short | validate_story |
| a label on screen at least this long, never cued in the last part of a line | 2 s, 0.5 s | L32 |
| one picture held at most this long | 7 s | L82 |
| nothing changing at most this long | 4.5 s | HANDOFF 6 Dec |
| the same picture: times in a video, times in a row | 3, 2 | L01 |
| camera moves (zoom or slide), moving scenes in a video | 11, 0 (coffee had 8, 6; README 125, 129) | L14, L15 |
| special moves in a video, cranes in a video | 4, 1 (README 128) | L14 |
| a pan or tilt straight after its opposite | warn (README 128) | L14 |
| sound effects in one scene, loudest effect | 3, 0.6 | L31 |
| no effect, change or sound in the whole reel | a reminder (README 135) | owner, 25 Dec |
| a short scene comes in with a hard cut | under 3 s | L33 |
| must-show questions per picture | at most 3 | planner.md |
| a picture question asks for a count, a camera effect (blur), a fine shape (oval), or empty space | warn | L69, L61, L73, L83 |
| a description names text, a logo or printed things (newspapers, books) | warn | L07, L80 |
| a description uses words the profile flags (coffee: "coffee tree") | warn | L76 |
| a generated scene picture without a backup description | warn | planner.md |
| reused library pictures: at most this many, never the hook | 3 | L77 |

## 2. Pictures

| # | Behaviour | From | Home | Proof |
|---|---|---|---|---|
| B10 | Scene pictures are generated at a size that stays sharp at 1080×1920 (coffee: 864×1536; here 896×1600, decision 74) | L08 | profile → image adapter | the generated file has the profile's size |
| B11 | Options are painted one at a time; the first that passes the checks and the facts is taken, and no more are painted | L72 | Pictures station | with a fake that passes option 1, only one picture is generated |
| B12 | The hook picture (scene 1) gets all options, and a strong model ranks the ones that pass; a page whose checker cannot rank turns this off and the hook stops at its first pass (`rank_hook`, decision 115) | L18, L72 | Pictures station + vision port (the vision model at the facts level, decision 76) | with fakes, scene 1 generates every option and asks for a ranking |
| B13 | Near pass, at most 2 descriptions. After the main description's options: if nothing passes, take an option only if it missed exactly one must-show question and passes every profile check (so never the no-text one) and the facts. Then the backup description's options; after them, take the closest option of both descriptions, whatever it missed; on a tie, the one that breaks the fewest page rules (decision 118). No picture ever waits for a human (decision 81) | L78 | Pictures station | fake answers drive each of the three paths; the job never stops for a picture |
| B14 | A near pass is flagged, and the report lists what it missed | L78 | Pictures station → Report | the report shows the missed questions |
| B15 | Every picture gets the profile's standard questions on top of the brief's: no readable words (tick marks and patterns are fine), painted to every edge, natural hands when people are shown, a lived-in room around a table. The edges are checked by code when the page names its paper colour (decision 116) | L06, L07, L09, L17, L68, L79 | profile prompts | changing the prompt file changes the questions asked |
| B16 | Questions are judged like a viewer on a phone for about 5 s, not pixel by pixel | L79 | profile prompt | wording lives in the profile's picture-checking prompt |
| B17 | Fact questions are asked together with the picture's description; without it the checker mistook cherries for blossoms | L69 | Pictures station | the vision request carries the description |
| B18 | A thin blank strip at an edge (up to 8% of a side) is cut off and the frame refilled before checking | L62 | image generator adapter, its last step (decision 71) | a picture with a blank top strip passes after trimming |
| B19 | When the image tool returns nothing, it is asked 3 times, 30 s apart; then that one option is skipped and the run goes on | L71 | image adapter + Pictures station | a fake that fails 3 times skips one option; the job continues |
| B21 | The checker's thinking level is fixed in settings, so an app setting cannot silently change the checker (checks low, facts medium) | assets.py | profile → vision adapter options | the request carries the profile's level |
| B22 | Every option and every answer is kept; the chosen picture is marked | assets-status.json | Pictures station + job store | all options are in `pictures/`, answers in the job; a note beside each painted picture keeps it for the next run (decision 114) |
| B23 | A supplied image is used as it is: no generation, no checks | brief-format | Pictures station | a brief with only images makes no image-generator call |
| B24 | Pictures are generated in rounds across all scenes, so the image model and the checker are not loaded together | L71, 16 GB | Pictures station | with fakes, the call order in every round is all paints, the painter's release, then all checks; nothing to check means no release (README 145) |

## 3. Voice

| # | Behaviour | From | Home | Proof |
|---|---|---|---|---|
| B30 | Each line is spoken into its own file | produce.py | Voice station | one audio file per scene |
| B31 | A line is spoken again only when its spoken text or the voice settings change | produce.py vo/texts.json | resume rule | editing one line respeaks one file; a deleted or swapped sound file is made again too (decision 138) |
| B32 | A pronunciation list in the profile rewrites names and odd words in the spoken text only | teachvid pronounce.py | Text normalizer + profile | the voice gets the rewritten word; the screen keeps the spelling |
| B33 | A line has a mood; the voice maps a mood it lacks to the nearest one it has (softly → warmly) | produce.py MOOD_NEAR | brief + voice adapter options | an unknown mood is mapped, not rejected |
| B34 | Word timings without speech recognition: split the line at the profile's sentence punctuation (`.,!?…।`), snap the splits to pauses of 120 ms or more, share each phrase's time by word length; a laugh or gasp takes time but shows no words | engine.py word_times | Aligner port, first adapter | a sample WAV gives phrase starts and ends within 0.2 s of hand-marked ones; words share their phrase by length. Still open: the laugh or gasp (17 Dec: the brief cannot write one yet; an owner decision, see docs/tasks.md Step 7, still open) |
| B35 | A voice model with heavy libraries runs as a separate program in its own environment | tts/ | voice adapter | the engine package does not depend on the voice libraries |

## 4. Motion

| # | Behaviour | From | Home | Proof |
|---|---|---|---|---|
| B42 | A clip plays forward, again and again, and never runs backward | move.py, changed by README 124 | Renderer | the fake clip's frames are shown in order, then from the first again |
| B43 | A moving scene has no people, no camera move and no timing cues | L15, move.py | Validate | a brief breaking this fails `reel check` |
| B44 | Clips are kept and reused on a rebuild | move.py cache | resume rule | a rebuild makes no motion call |

## 5. Render and finish

| # | Behaviour | From | Home | Proof |
|---|---|---|---|---|
| B50 | Vertical 1080×1920 at 30 fps | engine.py | profile | the output has the profile's size and rate |
| B51 | Hard cut by default; a soft dissolve only between calm, different places | L05 | profile default + brief (`Transition: dissolve`) | default scenes join with cuts |
| B52 | Camera moves are slow and gentle: zoom, slide or both, between zoom 1 and 1.25 over 3 to 5 s, starting and stopping softly; the profile names them (README 128) | L14 | profile default | the timeline shows the profile's values; tests prove each slide's direction, no empty edge and the soft start and stop; `reel check` warns on too many special moves, more than one crane, and opposite moves in a row |
| B53 | Text fades out in the last 0.28 s of a scene | story.py | Renderer | measured on rendered frames |
| B102 | A small picture travels from stop to stop as the voice names them, leaving a dotted trail; each stop's name shows below it | the first coffeehouse reel (old `map` scene), README 131 | brief (`Traveller`, `Stop`) + profile `[journey]` + Renderer | the timeline has the traveller at each stop when its cue is said; drawn frames show it there, the trail behind it and the name |
| B103 | An effect happens inside a painting at its cue: light spreads from the lamps, steam rises, rain falls, an object lands; the painting is never bent | README 132 | brief (`Effect`) + profile `[effects]` + Renderer | drawn frames: dark before the cue and lit after it, steam and rain only at their place, the object from above onto its point; the camera moves them with the painting |
| B105 | An effect may be planned without places; it is not drawn, and a check names it until the places are written | README 133, 141 | brief (`Effect`) + `effects_without_places` | a brief with a planned effect builds without it and warns; `--pictures-only` (B111) paints first, so the places can be written before the one build |
| B106 | A scene that changes in steps cuts to its next held picture on its word; only the changed thing differs and the camera holds still | README 134 | brief (`Change`) + picture changer + Changes station + Renderer | the timeline has each picture at its cue; a drawn frame changes at that second; outside the changed part the new picture equals the old one |
| B108 | A reel with no effect, traveller, change, motion or sound gets one reminder; it asks for nothing and stops nothing | README 135 | `no_effect_change_or_sound` + profile | a calm brief warns once; one scene with any of them is enough |
| B107 | A change nobody can see, or one that is another picture, is painted again; after the last try the closest is used and flagged | README 134 | Changes station (`seen_change.py`) | an unchanged picture is refused without asking the vision model; a change that cannot be made keeps the picture before it, flagged |
| B104 | A sound effect ends with its scene, faded out | README 132 | Renderer (mix), `[sound] fade_out_seconds` | the mix is silent after the scene and quieter just before its end |
| B54 | The hook: a full first frame, the title readable on a calm area of contrasting colour, motion within the first second, voice at once | L16, L20 | Renderer + Check | Check reports an empty or popping first frame |
| B55 | No background music; sound effects quiet (0.2 to 0.4) | L31 | profile | coffee mix has no music track |
| B56 | Finish: under 80 MB, loudness −14 LUFS, true peak −1.5 dBTP | make_reel.py | ffmpeg adapter, values in profile | the platform check passes |
| B57 | Preview sheets (a still at 30% and 85% of each scene) before the full render, for a fast look | make_reel.py --preview | Render station | preview images appear before the video |
| B58 | A look sheet of the finished video | make_reel.py | Render station | one image of 4×3 frames next to the video |

## 6. Check

| # | Behaviour | From | Home | Proof |
|---|---|---|---|---|
| B60 | Technical check of the finished video, by time and scene: too long or too big, one view held too long, a label too short or too wide or low contrast, a mostly empty frame, black frames, a frozen picture, a one-frame jump, a single odd frame, an audio click, clipping (a too big video is refused by the finisher, decision 92; a label too wide or of low contrast is warned by `reel check`, decision 96) | check_reel.py | Check station | a sample video with each fault is reported at the right time |
| B61 | A contact sheet of every scene change and every flagged moment | check_reel.py | Check station | the sheet exists and shows the flagged times |
| B62 | Every scene still is checked by the vision model with the page's questions: subject visible, and on a page without an art review labels, title and one consistent look (decision 115). Problems are listed, never stop the build | produce.py preview | Check station + vision port | a fake "no" answer appears in the report; the job goes on |

## 7. Review

| # | Behaviour | From | Home | Proof |
|---|---|---|---|---|
| B70 | A frame sheet (one frame every 1.5 s) is scored next to the sheet of a video the owner approved | art_review.py | Review station | the review request carries both sheets |
| B71 | Scores 1 to 10 on seven parts (variety, subject, craft, life, flow, set, text); ready = overall 7 or more and no part under 6; every fix names a time, a scene and a lesson | art_review.py | Review station, parts and bar in profile | a fake answer gives the right verdict |
| B72 | The review only advises; it never starts a rebuild | L74 | manager | a "not ready" review ends the job normally |
| B73 | A broken answer is asked once more; the raw answer is kept | L84 | Review station | a fake that answers badly once still gives a review |
| B74 | The reference video and the house lessons come from the profile | art_review.py | profile | another profile uses its own reference |

## 8. Report

| # | Behaviour | From | Home | Proof |
|---|---|---|---|---|
| B80 | `report.md` has four parts: Done, Look at, Art review (decision 101), For a human; and the run time | produce.py | Report station | the sample run's report has the four parts |
| B81 | It lists every near pass, every check finding and every review fix | produce.py | Report station | each appears in the report |
| B82 | It always ends with "watch it, then post it yourself"; nothing is posted | CLAUDE.md | Report station | the line is present |
| B83 | The exit code says how the run ended (brief wrong, built with things to look at, built clean, stopped by an error) | produce.py | CLI | each ending gives its own code |

## 9. Running, resuming, failing

| # | Behaviour | From | Home | Proof |
|---|---|---|---|---|
| B90 | A rerun resumes: finished work is skipped, changed work is redone | produce.py | pipeline + job store | change one scene's description: only that picture, and what depends on it, is redone; a painted picture is also kept after a stop, and a changed checker alone checks again without painting (decision 114); a voice line is done only when its sound file is there and still matches, an old record without the fingerprint is accepted (decision 138); with `when_painter_changes = "keep"` a change of painter alone is no change (B116) |
| B91 | Only what the current brief lists can fail or block a build; leftovers of an older brief are ignored | L60 | job store | remove a scene: its old picture state blocks nothing |
| B92 | Editing the brief during a run cannot break the run | L55 | Intake keeps a copy | edit the brief mid-run with fakes: the run uses the copy |
| B93 | A usage limit is waited out: until the reset time the reply names plus 2 minutes, 30 minutes when it names none, giving up after 6 hours (numbers in the profile, decision 36) | L56 | adapter reports a temporary error; manager waits | a fake limit reply makes the manager wait the right time |
| B94 | One failed option or line never stops a night run unless nothing usable is left | L71 | Pictures station + manager | a single failure is skipped and reported |
| B95 | Before a run, the needed local apps are checked; a missing one gets a clear hint (turn on the Draw Things API, `ollama serve`, pull this model) and the run exits before any work | assets.py preflight | `reel doctor` + adapter readiness check | a stopped app is named with its fix, and nothing is made |
| B97 | A model is released when its station is done, and a painter also between the painting and the checks of a round (README 145) (Strata takes about 11 GB of 16, Molmo 5 to 7, decision 117) | strata skill, assets.py | adapter close + pipeline; the release call is always made and safe, but Strata and Draw Things free their memory only by their own idle settings (decisions 73, 77); Strata's release can wait until its model is unloaded (decision 97); the painted page does not wait, like coffee (decision 102) | the fake adapter records being closed after its station; the painter's own release comes from the Pictures and Changes stations, before each round of checks |
| B98 | A liked build is never overwritten silently | L59, L74 | output folder (decision 38) | a rebuild keeps the earlier video |
| B109 | Before Render draws anything (the preview sheet too), the free disk space is compared with what the frames can need (frames x width x height x 3 bytes); too little stops the run with both sizes and `uv run reel clean --delete`, the pictures and the voice stay saved, and a video that is up to date asks nothing | README 139 | Render station + project files port (`free_space`) + manager (`NotEnoughSpaceError`) | a full fake disk stops before the preview and the first frame, exactly enough and a rebuild that fits only because its old frames go are allowed, and a log that cannot be written still shows the first error |
| B110 | `reel make` says what is happening, one short line at a time on standard error with this Mac's own time in front: each station's start and done (no done when it raises), each picture painted, kept from an earlier run or not made with its count in the round, the start of each round of checking, and before each wait why, until when and which retry; scenes already done and supplied images say nothing; `error.log` starts with the time; the normal output is unchanged | README 140 | progress port + pipeline + Pictures and Changes stations + manager | a whole run on the fakes reads in order, a rerun says only the stations' lines, a wait is said before it starts, a raising station has no done line, the CLI puts the lines on standard error and leaves standard output as it was |
| B111 | `reel make <brief> --pictures-only` runs only Validate, Pictures and Changes, saves the job and stops: no voice, report, preview or video, and an older build's report and videos are left alone; it asks only the tools of those stations and the notifier, so a missing take, voice, ffmpeg or Claude does not stop it and a stopped painter does, before any work; its last lines say where the pictures are, how many things are to look at, the scenes whose effects need places with their picture file, the voice take when the page uses one and it is missing, and the `reel make` command; the exit code counts this run's warnings and the flags of the stations that ran, not an older build's; the normal `reel make` afterwards paints nothing and checks no picture again; waiting, errors and notifying are as in a full run | README 141 | wiring (the kept stations and tools) + manager (the ending it is given) + `application/pictures_only.py` | on the fakes it works without a take, a voice and a finisher; only the three stations run; the full run after it paints nothing; a stopped painter gives exit 3 and saves no job; an old Review flag does not change the exit code; the message names scene and picture file, names the take only when it is missing, and ends with the next command |
| B112 | A lost connection is waited out, not "not running", in every adapter that talks to a server (Ollama, Draw Things, ComfyUI, ElevenLabs, Strata, as OpenAI): a drop while the request is sent, an answer cut off in the middle, and an error answer that stalls or is cut off are a temporary error (Draw Things and ComfyUI: "gave nothing", B19); a refused connection stays "not running" (for ComfyUI it also gives "nothing", because the engine started that program itself and starts it again), a server that does not speak HTTP is "not ready" (Ollama, ElevenLabs, Strata; OpenAI calls it temporary and Draw Things and ComfyUI "gave nothing", unchanged); readiness still says "not ready" for any trouble and `release` raises nothing; ElevenLabs refuses a key a header cannot carry with the `.env` fix and never shows it; with mlx-audio (which the engine starts itself) an answer that is cut off (the connection reset or closed in the body, not a time that runs out) while the program still runs is a refusal, not a lost connection: "not ready" with the last `Error:` line of its log, never asked again, while a program that ended, a connection lost before an answer, or a time that is up (before the headers or while the sound is read: the real server sends its headers first) is started again and asked once more, then a temporary error (B93) | README 142, 146, 149 | the five adapters' request functions and `adapters/mlx_audio/web.py` | for each adapter a real local server that resets while a request of several MB is sent, and one that stalls or cuts off in an error answer; a refused connection still says not running; bad keys appear in no message nor in the traceback text; ComfyUI, on the played program: a dropped connection, a 400 whose words are cut off, an answer that is not JSON, and a program that ends between two questions each give "nothing" and stop the program; mlx-audio, on the played program: an answer that breaks off while it runs is not ready with its log line and is asked once, one that breaks off and ends is started again once and then temporary, as is a program that hangs past its time, before its headers or after them |
| B113 | On a page with a `[voice_take]`, a take that is there is always used; when it is missing, `when_missing = "stop"` (the default) stops the run and `"speak"` warns once on standard error and speaks every line with the page's own voice, which must then be ready; a take added later replaces the draft's voice and paints nothing; `--pictures-only` does not warn; the setting never cuts an old take again | README 143 | wiring (`_missing_take_to_speak_for`, `_voice_of`) + `VoiceTakeSettings.when_missing` | through the wiring on the sample page: each case above |
| B114 | With `use = "comfyui"` (the painter or the picture changer, each with its own program) the engine starts ComfyUI itself when the first picture is asked for, on a free port, for this Mac only, offline and without paid nodes, with every file of it in one temporary folder; `release` (and so the end of the station, an error and Ctrl+C) stops it and deletes the folder, and the next picture starts it again; a program that dies, a lost connection or a painting that fails gives "nothing" and is tried again (B19) with a new seed; a refused workflow (a wrong model, sampler or scheduler) stops the run with ComfyUI's words | README 146 | `adapters/comfyui/` (`program.py`, `painting.py`, `image_generator.py`, `picture_changer.py`) | on a played program: no process and no folder is left after `release`; a crash on the first try followed by a good second one gives a picture, also for the changer, which puts its old picture in again inside each try; every try has its own seed; a refused workflow is a not-ready error and is asked once |
| B115 | A missing part of ComfyUI is named before any work: its folder, `main.py`, its Python, the add-on ComfyUI-GGUF, and the model, text encoder and VAE files, the first missing one with its full path and the option or `docs/setup.md` section 4.1b to look at; nothing is started to find out | README 146 | `ComfyUiProgram.check_ready` through the image generator | on a played folder, each part removed in turn is named; no program is started |
| B116 | With `[pictures] when_painter_changes = "keep"`, a difference only in the painter (its name or options, `width` and `height` too) or only in the picture changer does not make a finished picture or change old: nothing is painted, changed, spoken or drawn again, records and notes are not rewritten, and it works in both directions; changed words, a changed style, and a changed or deleted file still paint again with the new painter (changed questions, checker or option count only check again, as in B90); "repaint" (the default) is as before; the setting is in no "made from"; a supplied image is not affected | README 147 | `same_apart_from` in `made_from.py`, used by the Pictures and Changes stations and `KeptPictures.has` | a whole reel with a Change on fakes, saved to disk and run again with other painter and changer options: nothing asked, `job.json` byte for byte the same, and with "repaint" the same change paints again |
| B117 | The engine starts mlx-audio itself and leaves nothing running: at the first line and not before (checking readiness starts nothing), through the shared start (148), with its own temporary folder as its working folder, a free port on 127.0.0.1, `--log-dir` inside that folder, `--allowed-origins` the same address only, and `HF_HUB_OFFLINE=1`; it is up when `GET /v1/models` answers; a start that fails (cannot start, ended, no answer in `start_timeout_seconds`) is a not-ready error with the end of its log and a hint on the install and the option `folder`; it starts once for many lines; `release` stops it, deletes the folder, raises nothing and is safe twice, and the next line starts it again; the request holds the model's full path, the line as it is (no digit reaches the server), the voice, `response_format` "wav", and `lang_code` and `seed` only when set, never `temperature`, `instruct` or `speed` | README 149 | `adapters/mlx_audio/` (`MlxAudioSpeechSynthesizer`, its `web.py`), `programs/local_server.py` | on a played program that notes its arguments, environment, working folder and each request body: the command line and the environment, a start only at the first line, one start for many lines, a start again after `release`, the body with and without `language` and `seed`, no digit in `input`; a program that never answers its address and one that ends at the start are not ready and leave no process and no temporary folder |
| B118 | A wrong voice is named before any work, where the model lets us know: with the mlx-audio voice, every voice the page uses (the default and the mood voices, no matter the case) is looked up in the model's `voices/` folder (file names) or else in `talker_config.spk_id` of its `config.json`, and a wrong one is a not-ready error that lists the voices there are; a model that tells neither (Ming) cannot be checked and nothing is said; a missing part (its Python, `config.json`, `model.safetensors`) is named first, with its full path and `docs/setup.md` section 2; checking starts nothing | README 149 | `adapters/mlx_audio/` (`MlxAudioSpeechSynthesizer.check_ready`) | on a played folder: each part removed in turn is named in order; voices from file names, from `spk_id` and from neither; a wrong one lists the voices; no process is started |

## 10. Lessons and verdicts

| # | Behaviour | From | Home | Proof |
|---|---|---|---|---|
| B100 | Every lesson ends up where it can act: a check the engine can run (B07), or a rule in the studio guide | LESSONS.md "Where" | engine checks + studio guide | every L number is either a check or in the guide. Done (T5.2): the map is `profiles/coffee-bd/lessons.md`, kept complete by `tests/test_lessons_map.py` |
| B101 | The owner's verdict on a video is recorded with the date, and the next brief is written with it | verdict.py | studio | the studio guide's verdict table grows; no engine code. Done (T5.2): the table is in `profiles/coffee-bd/guide.md`, section Verdicts |

## 11. Export

Step 20 (README 150). The owner, 28 Dec: "Currently we need to manually upload Reels to Facebook and Youtube by hand. I would like you to find a way it can be a simple command [...] It can be draft on the Facebook or Youtube or with schedule date it does not matter." These are new behaviours, not from the old coffee project. Every test uses pretend servers on this Mac; the real places are tested by the owner at gate 20.

| # | Behaviour | From | Home | Proof |
|---|---|---|---|---|
| B119 | A `post.toml` is read into its fields: the Facebook text, the YouTube title, description and tags, the first comment and the "Before posting" reminders. Each place needs only its own part. Every problem is named in one go with what to change. YouTube's limits are checked (title 100, description 5,000, tags 500 with the space and comma count, no `<` or `>`). Bangla text and hashtags are kept exactly | README 150, changed by README 153 (it was `post.md`) | post reader (application) | `tests/application/test_post_reader.py`: each part, each missing or empty part, each limit at its edge, Bangla text, a `#hashtag` or `##` line stays text |
| B120 | `reel export` refuses before any upload, naming every problem at once (exit 2, nothing sent): no finished video or its file gone; a `post.toml` problem; a time that is not written `YYYY-MM-DD HH:MM`, in the past, sooner than 15 minutes, or for Facebook more than 29 days ahead; a page without `[export]` or with an empty id for the place; a login that is missing, ended, or belongs to another channel or Page; the same build already sent to that place, unless `--again`; an `exports.json` that cannot be read, also with `--again` | README 150 | export check (application) | `tests/application/test_export_check.py`, `tests/cli/test_cli_export.py`, `tests/test_coffee_profile.py` (coffee-bd's `[export]`) |
| B121 | `reel export` refuses a build with a scene spoken by the draft voice, on a page with a `[voice_take]`, and a video that is not made from the recorded voice (a take cut after the last render): "run `reel make` again" | README 150, 143 | export check (application) | `tests/application/test_export_check.py`: a draft-voice scene, a take cut after the render |
| B122 | With both flags each place runs alone and one failing does not stop the other; `exports.json` is written after each success; the exit codes are 0 all arrived, 2 refused with nothing sent, 3 a place failed; the end message gives each link, the "Before posting" reminders and the first comment to paste by hand | README 150 | export send (application) + wiring + CLI | `tests/application/test_export_send.py`, `tests/cli/test_cli_export.py`, `tests/contracts/test_channel.py` (the port, on the fake and both real adapters) |
| B123 | `reel connect --youtube` logs in through the browser (an answer on this Mac, PKCE and `state`) and saves the refresh token in `.env`; the YouTube upload is always `private`, sends every field, sends a scheduled time in UTC, goes on after a drop where YouTube says it stopped, and never starts a second session, so a drop after the last byte makes no second video | README 150 | YouTube adapter + wiring | `tests/adapters/youtube/`, `tests/wiring/test_connect_youtube.py`, `tests/wiring/test_secrets.py`, `tests/cli/test_cli_connect.py` |
| B124 | `reel connect --facebook` swaps a copied user token, checks the three permissions, lists the Pages and saves the chosen Page's token in `.env`; the Facebook upload is a draft or scheduled with every field, goes on after a drop, gives a refused video's reason in Facebook's own words, stops at a time limit while processing, and a finish that was lost is never sent again: one ask of the status, else "look in Meta Business Suite before trying again" | README 150 | Facebook adapter + wiring | `tests/adapters/facebook/`, `tests/wiring/test_connect_facebook.py`, `tests/cli/test_cli_connect.py` |
| B125 | No secret is in any message, log or error, also not inside a quoted web address or in Facebook's own words; a login that is missing, ended or for another channel or Page stops with "run `reel connect` ..." | README 150 | adapters + wiring | `tests/adapters/youtube/`, `tests/adapters/facebook/`, `tests/wiring/test_connect_youtube.py`, `tests/wiring/test_connect_facebook.py`, `tests/cli/test_cli_export.py` |
| B126 | The YouTube video gets a thumbnail and its language: the thumbnail is `input/thumbnail.png` when it is there, else the first scene's picture (with the reel's number on it, B135), and no picture at all is refused before any upload (for Facebook too, B136); it is sent only after YouTube has processed the video (at most 10 minutes) and after `exports.json` is written; a thumbnail that fails keeps the arrival, says why and which picture to set by hand, and exits 1; the language of the voice, title and description is the page's `language` | README 151 | export check + export send (application), YouTube adapter | `tests/application/test_export_check.py`, `tests/application/test_export_send.py`, `tests/adapters/youtube/test_youtube_channel.py`, `tests/contracts/test_channel.py`, `tests/test_coffee_profile.py` |
| B127 | When the export ends, the link of every video that arrived opens in the default browser; a place that failed opens nothing | README 151 | export send (application) + wiring | `tests/application/test_export_send.py`, `tests/cli/test_cli_export.py` |
| B135 | The thumbnail shows the reel's number, like `#6`, when the page has `[thumbnail_number]` and the folder's name starts with digits and a hyphen (zeros in front dropped; no number, `0-` or Bangla digits: none, and no fault): a pill at the top right in the page's label look, on the first scene's picture filling the frame, written as `output/<id>-thumbnail.png` after every check has passed; the painted picture is unchanged, the owner's own `input/thumbnail.png` is sent as it is, a missing font is a problem of the check, a refused export writes nothing, and a picture that cannot be made stops the export before any upload (exit 3) | README 154 | export check + `make_thumbnail` (application), Pillow thumbnail maker | `tests/domain/test_thumbnail.py`, `tests/application/test_export_check.py`, `tests/application/test_export_thumbnail.py`, `tests/adapters/pillow/test_pillow_thumbnail.py`, `tests/contracts/test_thumbnail_maker.py`, `tests/cli/test_cli_export.py` |
| B136 | Facebook gets the thumbnail, the same file as YouTube, after `exports.json` is written, as the preferred cover (`POST /<video id>/thumbnails`, `multipart/form-data`, the token only in the header, the file name escaped and the boundary never in the picture); no picture at all is refused before any upload for Facebook too | README 154 | export send (application), Facebook adapter | `tests/application/test_export_send.py`, `tests/application/test_export_check.py`, `tests/adapters/facebook/test_facebook_channel.py`, `tests/contracts/test_channel.py`, `tests/cli/test_cli_export.py` |
| B137 | A thumbnail Facebook refuses, or a lost connection there, keeps the arrival, exits 1 and says what to do (the picture and Meta Business Suite) with no secret in the message; a missing permission names `pages_read_user_content` (the messages of the other calls stay as they are); each place fails alone | README 154 | export send (application), Facebook adapter | `tests/application/test_export_send.py`, `tests/adapters/facebook/test_facebook_channel.py` |

## 12. Insights

Step 21 (README 153). The owner, 30 Dec: "Now we have facebook page and Youtube channel connected. We need command to reels insights only reel that generated by ours application. Once we post to Youtube or facebook , we save the reel id. plus we need to change post.md to something more strict format like toml or yaml." These are new behaviours, not from the old coffee project. Every test uses pretend servers on this Mac; the real places are tested by the owner at gate 21.

| # | Behaviour | From | Home | Proof |
|---|---|---|---|---|
| B128 | A `post.toml` is read strictly: an unknown name, a wrong type or broken TOML (named with its line) is an error with what to change; a tag with a comma is refused; a `post.md` alone is named as the old form; `reel check` checks a `post.toml` that is there, and a missing one or a missing table is no fault | README 153 | post reader (application) + validate | `tests/application/test_post_reader.py`, `tests/application/test_validate.py` (`reel check`), `tests/application/test_export_check.py` (the old form), `tests/cli/test_cli.py` |
| B129 | Each record of `exports.json` holds the video's own id (`video_id`), and it is required; the send gives back the id and the link together | README 153 | export send (application) + both channel adapters | `tests/application/test_export_send.py`, `tests/adapters/youtube/test_youtube_channel.py`, `tests/adapters/facebook/test_facebook_channel.py`, `tests/cli/test_cli_export.py`, `tests/contracts/test_channel.py` |
| B130 | `reel insights` (and `reel insights <id>`) asks only about the ids in `exports.json`, never for a list of the channel or the Page; one row per place and video, never a total; a number a place does not give is `-`, never 0; the share of the reel may be over 100%; with nothing exported it says so and exits 0 | README 153 | insights run + table (application) + CLI | `tests/application/test_insights_run.py`, `tests/cli/test_cli_insights.py`, `tests/contracts/test_insights.py` (the port, on the fake and both real adapters) |
| B131 | The numbers are kept in `insights.json`, one entry per place, video and day; a second run on one day replaces that entry; a deleted YouTube video loses its kept YouTube numbers (YouTube's policy III.E.4) and a deleted Facebook video does not; a failed place removes nothing; an `insights.json` that cannot be read stops the command and is never written over | README 153 | insights run (application) | `tests/application/test_insights_run.py` |
| B132 | Each place is read alone, so one failing does not stop the other; the exit codes are 0 all read (also nothing exported), 2 something asked for is wrong (nothing is asked), 3 a place failed | README 153 | insights run (application) + wiring + CLI | `tests/application/test_insights_run.py`, `tests/cli/test_cli_insights.py` |
| B133 | The YouTube numbers: the state, views, likes and comments from the Data API's video list, and the average watch time, shares and new followers from one Analytics report; a draft, scheduled, public and deleted video, the newest days missing, an old login without the permission, an ended login and the Analytics API not switched on are each told with what to do. `reel connect --youtube` asks for the third scope `yt-analytics.readonly` and saves nothing when Google did not grant all three | README 153 | YouTube adapter + wiring | `tests/adapters/youtube/test_youtube_insights.py`, `tests/adapters/youtube/test_youtube_login.py`, `tests/wiring/test_connect_youtube.py` |
| B134 | The Facebook numbers: the state from the video's status and the totals of `video_insights`; a draft, scheduled, public and deleted video, one number refused while the others answer, a missing permission and a cancelled token are each told with what to do. `reel connect --facebook` checks all five permissions (the three of step 20, `read_insights` and `pages_manage_engagement`) and names each one missing | README 153 | Facebook adapter + wiring | `tests/adapters/facebook/test_facebook_insights.py`, `tests/adapters/facebook/test_facebook_login.py`, `tests/wiring/test_connect_facebook.py` |

## 13. One reel as a page

Step 23 (README 155). The owner, 1 Jan 2027: local only, every action is a command, and a command may open a local page that shows results. `reel detail <id>` writes `videos/<id>/detail.html` and opens it. The page only shows; it builds, sends, spends and deletes nothing.

| # | Behaviour | From | Home | Proof |
|---|---|---|---|---|
| B138 | The details of a reel are collected only from its files and its page (`job.json`, the brief, the profile, the voice take, `exports.json`, `insights.json`, `post.toml`, the Report record in `job.json` and the pictures), never from a tool: each of the five states of a step (done; done with flags, with their count; not run yet; not needed; out of date), a stopped run told as "not finished, no reason saved", which voice the video has (real, draft or none), where the reel is in words (the places named YouTube and Facebook), and the next step as a command; also one card for each scene (from `brief.md` when never built, the last run's copy with one sentence when the brief is out of date) and the list of things to look at, each linking to its card or tab | README 155 | reel detail (application, `collect_reel_detail` and its helpers) | `tests/application/test_reel_detail.py`, `tests/application/test_reel_detail_tabs.py`, `tests/application/test_reel_detail_cards.py`, `tests/application/test_reel_detail_overview.py`, `tests/domain/test_reel_detail_value.py` |
| B139 | The scene times add up as in the video (the same rule as the timeline); no times when a voice or the profile is missing, and none when the video is older than its voice | README 155 | reel detail (application) | `tests/application/test_reel_detail_cards.py` |
| B140 | One file that cannot be read is told in its tab (the profile in the top area) and hides nothing else; a broken `job.json` stops the command, because nothing true can be said without it | README 155 | reel detail (application) | `tests/application/test_reel_detail.py`, `tests/application/test_reel_detail_tabs.py`, `tests/application/test_reel_detail_cards.py` |
| B141 | The page has the top area (which reel, the voice, how far, what next, with the command and a Copy button), and the six tabs (Overview, Storyboard, Script, Video, Review, Post) for a reel in any state, with a storyboard card per scene (the picture or its prompt marked "not painted yet", the line, the voice with its player, flags and fixes, the prompt and answers folded away) and a Play from here that opens Overview at the scene; each state is a mark and a word, and an empty tab keeps its place and says why | README 155 | reel page port, Jinja2 adapter and its templates, the fake | `tests/adapters/jinja/test_jinja_page.py`, `tests/adapters/jinja/test_jinja_tabs.py`, `tests/contracts/test_reel_page_drawer.py` |
| B142 | Every text is escaped; every address is relative and escaped; a file that is gone (a picture, the video) is said in words, never as a broken picture; nothing is loaded from the internet; a link that is not `http` or `https` is text, never a link | README 155 | Jinja2 adapter and its templates | `tests/adapters/jinja/test_jinja_page.py`, `tests/adapters/jinja/test_jinja_tabs.py` |
| B143 | `reel detail <id>` writes only `detail.html` in the reel's folder, opens it, and exits 0 (written, also when the browser did not open: the path is printed), 2 (no such reel) or 3 (an error, such as a broken `job.json`); a failure writes nothing, and a fault of the write is told as a write fault, a fault of reading as a read fault | README 155 | reel detail write (application) + wiring + CLI | `tests/application/test_reel_detail_write.py`, `tests/cli/test_cli_detail.py` |

## Moves to the studio guide

These are writing and design rules a script cannot judge. They go into the coffee profile's studio guide, not the engine (done in T5.2: `profiles/coffee-bd/guide.md`):

- one idea or one hero per video (L30); every scene on the topic, no filler facts (L52)
- spoken Bangla, how people talk, not how they write (L53, L54); about 100 to 110 words for 55 to 60 s (L34)
- facts need a source, not certainty; less sure facts worded softly; no health claims
- a picture for each shot (L01); the subject painted into its scene (L02) and big (L03); vary the angle
- every shot has life (L04); moving scenes use steam, pouring, mist, water, leaves or smoke (L65)
- lived-in sets (L09); as few people as possible, hands only, never a face (L17); animals in natural colour (L18)
- picture questions say exactly what is meant (L68), name the wrong look to rule out (L69), never ask for a count
  (L69), a camera effect (L61), a fine shape (L73) or empty space (L83)
- avoid printed things in pictures (L80); an object that returns is described in the same words each time (L85)
- reuse library pictures first, at most 3, never for the hook (L77)
- hook: the subject fills about 40% of the frame, the title's calm area at most the top quarter (L83)

## Not taken

| What | Why |
|---|---|
| The planner inside the engine, and fix rounds when a picture cannot pass (plan_reel.py) | the studio writes the full brief; a picture that cannot pass becomes a flagged near pass (B13) |
| Code drawings, the flat look, the other looks, the 3D look | pictures are files (README decision 5). Mechanism topics that were flat (L11) use supplied images |
| The local Bangla voice in `tts/` | poor sound; a new Bangla voice adapter was built instead (README 104, 107) |
| Recording lines one by one with ElevenLabs (`--record`) | replaced by one take for the whole reel, cut into lines (README 123) |
| Captions | house style has none; short labels instead |
| `best/` and putting the best build back | only needed because of fix rounds, which are not taken; B98 covers a liked build |
| The fallback checker (gemma when Strata is down) | one adapter per port; a tool that is down stops the run with a clear message (B95) |
| Several briefs in one command (plan_reel.py) | one brief per run; run the command again for the next |
| Every picked picture going into the library automatically | the library grows only by your choice |
| A cheaper model for the per-picture checks and the strong one for the planner (L57) | each tool's model is its adapter's option, and the engine has no planner |
| Queueing at most 3 videos a night (L58) | one brief per run, and the owner decides what runs |
| Ambient pollen and dust on paintings (L70) | an effect happens because its line tells of it (light, steam, rain, an arriving picture: README 132); life comes from the camera, and movement that never stops was refused (README 134) |
| The painting itself moving: bent by optical flow, fixed at its ground, the background moving less (B41 and the old B40, move.py) | bending a still cannot make steam rise or water fall; steam and rain are drawn over the painting (README 132), or the scene changes in steps (README 134) |
| A moving scene is real video, filmed by Wan and repaired where the app swaps pixels, its end blended into its start (B40 and part of B42) | Wan was removed (README 125): slow and weak on a 16 GB Mac. The motion port waits for a better tool |

## Open decisions this list depends on

None at the moment (the blank-edge trim, B18, was decided by README 71).
