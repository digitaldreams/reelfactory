# Tasks

The work list for building reelfactory, one task at a time. It follows the steps in
[build-order.md](build-order.md) and proves the behaviours in [behaviour.md](behaviour.md).

**The owner said "start" on 8 Dec 2026.** Tasks run one at a time, in order.

## Status (2 Jan 2027)

This is the only place the status is written. `README.md` and `AGENTS.md` point here.

- **Built:** steps 1 to 23 and step 25, every task (T19.5 not taken for now). Steps 21 and 22 were committed together on the branch `step-21-insights` on 1 Jan 2027, at the owner's word, with gates 21 and 22 open; step 23 was committed on `step-23-detail-page` on 2 Jan, with gate 23 open; none of the three is merged or pushed. Step 17 (engine fixes) was merged into `main` on 26 Dec at the owner's word, before gate 17.
- **Gates:** 1 to 7, 10, 12, 13, 15, 18 and 19 are passed. Gates 17, 20, 21, 22, 23 and 25 are open. Of 20, YouTube works (28 Dec; still to see: its login after 7 days), and two Facebook drafts were sent, on 30 Dec (`06-third-cup-blessing`, public since) and 2 Jan (`03-caffeine-energy-myth`); still to try on Facebook: a scheduled one, and the fields and the AI label in Meta Business Suite.
- **In use:** coffee-bd makes its reels in the flat-lantern look, with one voice take per reel from the ElevenLabs website. `uv run reel status` shows
  which reels are built. A written brief that is "not started" waits for the owner's voice take; without it `reel make` builds a draft with the local voice (README 143).
- **Git:** every step branch up to 20 is merged into `main` (20 on 28 Dec, at the owner's word, before the Facebook half of gate 20). GitHub (`origin`) has `main` up to step 19 (27 Dec). Push only when the owner says so.

**Waits for the owner:**

- The voice takes of the waiting briefs, and the topics of the open positions (`profiles/coffee-bd/marketing/README.md`).
- Before any reel is posted: a paid ElevenLabs plan. Sound from the free plan may not be posted, from the website either. Whether upgrading covers
  sound already made is not known.
- Every OpenAI or ElevenLabs call that costs money: ask first. Never print a key.

**Now:** Step 25, `reel sync`, `reel list` and `reel export next` (every reel in one list, with what is published and what goes out next), built on 2 Jan 2027 on the branch `step-25-reel-list` (at the end of this file): every task done and approved, not committed (the owner has agreed only to the commit of step 23). Owner gate 25 is open; the first real `reel sync` ran on 2 Jan (the Facebook login was renewed before it): 14 of 14 YouTube videos and 6 of 7 Facebook reels matched, and #15 is next. What is left is at the gate. Agreed with the owner to follow it: step 24, saving how each run ended.

**Planned, waits for the owner's "start":** Step 26, the agent finds facts and reels by meaning (`reel index`, `reel find`; at the end of this file, planned 2 Jan 2027).

**Just before it:** Step 23, `reel detail <id>` (one reel as a page), built on 1 Jan 2027 on the branch `step-23-detail-page`, committed 2 Jan. Owner gate 23 is open.

**Before that:** Step 22, the reel's number on the thumbnail and a thumbnail for Facebook, built on 31 Dec (committed 1 Jan; owner gate 22 is open) on the branch `step-21-insights` (at the end of this file).

**Before it:** Step 21, `reel insights` (the numbers of the exported reels; `post.md` becomes `post.toml`), built on 30 Dec on the branch `step-21-insights` (committed 1 Jan). Owner gate 21 is open (at the end of Step 21).

**Earlier:** Step 20, `reel export` (a finished reel goes to Facebook or YouTube as a draft or scheduled), is built and merged into `main` (28 Dec, not pushed). The YouTube half of gate 20 works; on Facebook a first draft arrived on 30 Dec, and the rest of that half waits for the owner (at the end of Step 20). Step 19 (mlx-audio speaks, with phonon as its default voice; Ollama only checks pictures) is done, merged and pushed on 27 Dec.

**Next:** owner gate 25 (at the end of Step 25), owner gate 23 (at the end of Step 23), owner gate 22 (at the end of Step 22), owner gate 21 (at the end of Step 21), owner gate 20 (at the end of Step 20) and owner gate 17 (under Step 17). Everything below is optional, and the owner decides:

- [posting-plan.md](posting-plan.md): posting on a schedule. Step 20 built its first part (`reel export`), step 25 the list and the next reel (`reel list`, `reel export next`); the rest is a plan only.
- The open notes at the top of Step 7: a laugh or gasp in the brief, quieter `[softly]` lines, and code the two text normalizers share.
- A `reel check` warning for a mood the page has no tag for (T6.5 review).

**Good to know:**

- **The two crashes of 18 Dec** (10:33 and 20:04) were kernel panics right after the last picture, when the picture check began. About 15 of 16 GB
  was locked in memory, with Strata's model loaded and Draw Things open: likely out of memory, not proven. Molmo has checked the pictures since
  19 Dec (Step 8), and its test builds had no crash.
- **After a crash,** run `reel make` again: painted pictures are kept (README 114). Do not edit the page's `[adapters.image_generator]` options before
  that rerun, or everything is painted again.
- **Draw Things** does not switch its API server on again after it is closed and reopened: do it by hand in the app (tested 19 Dec).
- **ElevenLabs' built-in voices,** Liam too, expire on 31 Dec 2026. coffee-bd does not need them: its voice is a website take (README 123), or IndicF5 for a draft (README 143).
- OpenAI's voices were tried and not taken (README 104).

## How this file is used

- The **manager** picks the next task, checks its gate, and hands it to the **builder**.
  The **reviewer** checks the result. The manager marks the task done only when the review passes
  and `make check` passes. (The agents live in `.claude/agents/`.)
- Tasks run in order. A task may start only when every task in its "Needs" line is done.
- Each step ends with an **owner gate**: the owner runs the result and says it is good.
  The next step does not start before that.
- Tasks of steps 2 to 7 are written ahead. Before a step starts, the manager reads its tasks again
  against the docs, because decisions may have changed, and updates them.
- If a task turns out too big for one review, the manager splits it here (T1.6a, T1.6b) before handing it out.

### Status values

`todo` · `doing` · `review` · `done` · `blocked (reason)`

### What every task must meet (the shared "done when")

1. Every behaviour the task names has a test that proves it, named after the behaviour (for example, a test about B01 says B01 in its name or description).
2. `make check` passes: ruff, format, pyright, import-linter, pytest.
3. No layer rule, type rule or lint rule was weakened, and no check was switched off to make it pass.
4. Numbers, sizes, limits and prompts live in the profile, never in engine code.
5. Nothing assumes English. Text the voice receives has no digits.
6. Docs still tell the truth: if the task changed a decision, README, the matching doc and AGENTS.md change with it.
7. The reviewer approved it.

---

## Open points to settle with the owner

Each has a recommendation. The manager asks the owner in the numbered format (problem, proposal, why)
**before** the task that needs it, and records the answer in README decisions and the matching doc.

| # | Point | Recommendation | Why | Needed by |
|---|---|---|---|---|
| P1 | Format of the profile's settings file | **decided 8 Dec (README 20):** `settings.toml`, read with Python's built-in TOML reader | same format as the brief's front matter; no extra dependency, comments allowed, strict types | T1.4 |
| P2 | How the brief is read | **decided 8 Dec (README 20, 21):** front matter is TOML between `+++` lines, read with the built-in TOML reader; the scenes and facts stay Markdown, read by a small strict reader | one standard format for settings; the Markdown body stays easy to read and edit, and the strict reader catches typos (B01) | T1.3 |
| P3 | Reading the brief and profile, and finding assets on disk, has no port in the architecture | **decided 8 Dec (README 25):** a project files port: read a brief, read a profile, find an asset by name (video, then theme, then `shared/`), fingerprint a file. First adapter: the local disk | the application layer may not touch files; without a port, validation (B03) and resume fingerprints (B90) would break the layer rule | T1.5 |
| P4 | B34 names an aligner port that is not in the architecture's port table | **decided 8 Dec (README 26):** an aligner port: audio and spoken line in, word timings out. First adapter: pauses in the audio | word timing is its own job, and the old project already proved the pause method | T1.6 |
| P5 | The manager must wait up to 6 hours for a usage limit (B93), which a test cannot do | **decided 8 Dec (README 27):** a clock port (what time is it, wait until) with a fake that moves time instantly | B93 becomes a fast, exact test | T1.6 |
| P6 | Where the blank-edge trim lives (open B18) | **decided 11 Dec by the manager on the owner's instruction (README 71):** inside the image generator adapter, as its last step | the station then always receives a clean picture; no extra port | T3.1 |
| P7 | How a liked build is kept (open B98) | **decided 8 Dec (README 38):** each build writes a new numbered file in `output/`, never overwriting | simple, and nothing is lost; old files are deleted by hand | T2.6 |
| P8 | Which tool draws the frames in the renderer | **decided 8 Dec (README 39):** Pillow for frames, ffmpeg for the video | teachvid already uses both successfully | T2.4 |
| P9 | Numbers as words: a library or own rules | **decided 8 Dec (README 40):** own rules per language, driven by a table of examples | Bangla needs spoken forms like «সাড়ে তিনশো টাকা» that no library gives, and the same test table works for English | T2.1 |
| P11 | Where the text style lives, and which fonts | **decided 8 Dec (README 52, 53), extended 11 Dec (README 56):** a `[text]` table in the profile (font file as an asset, sizes, colours, where text sits, outline and background); Inter and Hind Siliguri in `shared/fonts/` | the renderer and the font warning read one place; fonts the owner already uses | T2.4b |
| P12 | How Validate learns which characters a font cannot draw | **decided 8 Dec (README 54):** the renderer port answers it | Pillow stays in the renderer adapter; no new port | T2.5 |
| P13 | Where the timing checks run | **decided 8 Dec (README 55):** in the Render station, on its timeline; names in the one list of checks | the timeline holds every time | T2.5 |
| P10 | The brief format had no way to write a timing cue, several labels in a scene, or a soft dissolve | **decided 8 Dec (README 22, 23, 24):** repeated `- Text:` lines (also `- Sound:` and `- Must show:`); a cue `@ word` or `@ 0.2s` ending a Text or Sound line; `- Transition: dissolve` | the reader and the domain scene must know every field | T1.3 |

---

## Step 1: Walking skeleton

**Goal:** `reel make` runs every station on a sample brief with fake adapters, and a forced failure notifies you.
No real tool is called in this step.

### T1.1 Project setup and checks
- **Status:** done
- **Needs:** owner said "start"
- **Do:**
  - Create the package with uv: src layout, uv build backend, Python 3.14, one command `reel` that prints its version. Commit `uv.lock`.
  - Start from teachvid's `pyproject.toml` (`~/Sites/advanced_python/teachvid/pyproject.toml`). Dependencies: Typer, Pydantic, pydantic-settings (httpx was later removed by decision 47). Dev group only: pytest, pytest-cov, ruff, pyright, import-linter.
  - Folders for the six layers under `src/reelfactory/`: `domain`, `ports`, `application`, `adapters`, `wiring`, `cli`.
  - ruff: teachvid's rules plus `RUF`, `N`, `PT`, line length 100.
  - pyright: strict for `domain` and `ports`, standard elsewhere.
  - import-linter contracts, exactly as `docs/build-order.md` says: the domain imports nothing from the project; the application imports only domain and ports; adapters never import each other; only the wiring imports adapters; the CLI does not import adapters.
    Added during review, because architecture section 4 says dependencies point inward: the ports import only the domain; adapters import only the domain and the ports; the wiring does not import the CLI. "Adapters never import each other" covers every adapter subpackage by itself, so a new adapter needs no edit to the contract.
  - pytest: strict markers, a `real` marker that is skipped unless asked (for example `make test-real`).
  - coverage with pytest-cov, a high bar for domain and application (start at 90%).
  - `Makefile`: `make check` runs ruff, format check, pyright, import-linter and pytest, and fails if any fails.
  - `.gitignore` already has the Python entries; add anything new the tools create.
- **Done when:**
  - `uv run reel --version` prints the version.
  - `make check` passes on the empty layers.
  - The builder shows, once, that a forbidden import (domain importing an adapter) makes `make check` fail, then removes it. The report includes that failing output.

### T1.2 Domain objects and errors
- **Status:** done
- **Needs:** T1.1
- **Do:**
  - Plain data objects for: brief (front matter fields, scenes, facts), scene (every field in `docs/brief-format.md`), picture, voice line (written text, spoken text, mood), word timing, timeline, job (per scene, per station: result, what it was made from, flags), and a weak-result flag (what was weak and why).
  - The kinds of error from `docs/architecture.md` section 7: temporary (may name a time to retry), tool not ready (carries a fix hint), brief wrong (carries every problem found), nothing usable came out, unknown.
  - Pure Python and Pydantic only: no files, no network, no tool names, no language assumptions.
- **Done when:**
  - Unit tests cover building each object and the rules inside them (for example: a scene has a picture or an image, never both, never neither).
  - pyright strict passes on the domain.

### T1.3 Intake: read the brief
- **Status:** done
- **Needs:** T1.2, P2
- **Do:**
  - A reader that turns the text of a `brief.md` into a brief object: TOML front matter between `+++` lines (built-in TOML reader), `## Scene N` sections with `- Field: value` lines, the "Facts and sources" table.
  - It works on text, not on a path. Reading the file happens through the project files port (T1.5).
  - The brief format as decided in README 20 to 24: repeated Text, Sound and Must show lines, cues on Text and Sound lines,
    the Transition field. Extend the domain scene from T1.2 to hold labels and sounds with their cues and the transition.
    A cue word not in the line, or a cue that is neither a word nor seconds, is an error naming the scene.
  - An unknown field is an error that names the field and the scene (B01). Field names are English; values may be in any language.
  - A field with an empty value (for example `- Picture:` with nothing after it) is an error that names the field and the scene, like a missing field. (Found in review of T1.2: the domain accepts an empty picture or image name.)
  - The Intake station copies the brief into the job when the run starts; every later station reads only that copy (B92).
- **Behaviours:** B01, B92
- **Done when:**
  - A brief with `Lien:` fails with a message naming `Lien` and its scene.
  - The example brief in `docs/brief-format.md` reads correctly, including a Bangla value.
  - The job's copy of the brief cannot be changed after intake. (The mid-run proof of B92 needs the pipeline and is part of T1.9.)

### T1.4 Profile loading and the sample profile
- **Status:** done
- **Needs:** T1.2, P1
- **Do:**
  - Load a profile folder `profiles/<page>/`: settings in `settings.toml` (language, video size, checks on/off with their limits, which adapter fills each tool port, that adapter's options), the prompt files and the studio guide at their fixed names (README 30), theme folder.
  - Settings are validated by Pydantic; an unknown setting is an error, like an unknown brief field.
  - Create `profiles/sample/`: English, 1080×1920, every tool port (README 29) filled by its fake adapter, a few checks on.
  - Prompts are `.md` files read from the profile, never strings in code.
- **Done when:**
  - The sample profile loads.
  - A misspelled setting fails with its name.
  - A missing prompt file fails with its path.

### T1.5 Project files port and asset lookup
- **Status:** done
- **Needs:** T1.3, T1.4, P3
- **Do:**
  - The port agreed in P3, with a local disk adapter and a fake.
  - Asset lookup by name: the video's folder, then `profiles/<page>/theme/`, then `shared/`. The first match wins, so a video or page can override a global asset.
  - A fingerprint of a file (its content), used later to notice a changed input.
  - The engine only reads `shared/`; nothing in it is ever written or copied.
- **Behaviours:** B03 (lookup part)
- **Note from T1.4 review:** the profile loader builds the paths in its messages from a `profiles` folder name it knows itself; the disk adapter will know the same name. Keep that knowledge in one place.
- **Done when:**
  - Contract tests run against the fake and the disk adapter.
  - A file in `shared/` is found; the same name in the theme wins over it; the same name in the video wins over both.

### T1.6 Ports
- **Status:** done
- **Needs:** T1.2, P4, P5
- **Do:**
  - One small interface per port: image generator, vision model, text normalizer, speech synthesizer, aligner, motion generator, renderer, video finisher, job store, notifier, clock (plus the project files port from T1.5).
  - Every port that talks to a tool can say whether it is ready (with a fix hint when not) and can release its model when its station is done.
  - Ports describe the job, not the tool: no Draw Things, Strata or phonon words in a port.
  - No implementation in this layer.
  - A tool that makes nothing says so as its answer, not as an error (README 32). The project files port gains writing a text file in the video's folder (README 33).
- **Behaviours:** groundwork for B95 and B97
- **Done when:**
  - pyright strict passes on the ports.
  - The reviewer agrees each port does one job (interface segregation).

### T1.7a Fakes, part 1: shared fake behaviour and the voice side
- **Status:** done
- **Needs:** T1.6
- **Do:**
  - The behaviour every fake shares: it can be told to fail in a chosen way (temporary error, not ready), it records what it was asked, and it records whether it was released.
  - Fakes and contract tests for: text normalizer, speech synthesizer, aligner, notifier, clock, job store.
  - The fake text normalizer still turns digits into words for simple whole numbers, so the "no digits reach a voice" rule is tested from the start. The fake speech synthesizer rejects any line that contains a digit, and can be told to make nothing (README 32).
  - The fake clock moves time instantly when asked to wait, and records the waits (for B93 in T1.10).
  - One contract test file per port. It runs against the fake now; each real adapter joins the same tests in its step.
  - Small test fixes left from the T1.6 review: parametrize `test_picture_and_voice_are_both_required` in `tests/domain/test_media.py` (and drop or strengthen `test_voice_path_is_kept`); `check_writable` must also refuse writing to the video folder itself, with that case in the refusal contract test; each refusal case should match its own path.
- **Done when:**
  - Every listed port's contract tests pass against its fake.
  - The fake voice refusing digits has its own test.

### T1.7b Fakes, part 2: the picture side
- **Status:** done
- **Needs:** T1.7a
- **Do:**
  - Fakes and contract tests for: image generator, vision model, motion generator, renderer, video finisher, using the shared fake behaviour from T1.7a.
  - The fake image generator can be told to make nothing (README 32). The fake vision model answers from a script the test gives it.
  - Small fix left from the T1.7a review: rename `test_the_fake_voice_records_the_text_and_mood` to say it records everything it was asked (text, mood, output path). Add the new tool fakes to `tests/contracts/test_tool.py`.
- **Done when:**
  - Every listed port's contract tests pass against its fake.

### T1.8a Validate station: errors
- **Status:** done
- **Needs:** T1.3, T1.4, T1.5
- **Do:**
  - Loading the profile a brief names: a profile that does not exist is a brief error naming it. (The profile is loaded before the stations run, because it chooses the adapters.)
  - The Validate station: errors stop the run, warnings never do. In this task it finds errors only; T1.8b adds the warnings.
  - Errors: the brief's id matches its folder name (B02); every named image exists, through the asset lookup (B03); every fact has a source link when the profile asks for facts, and a brief without facts fails then (B04); everything else in `docs/brief-format.md` "What validation rejects" that the reader (T1.3) does not already reject.
  - An image name that leaves the project folders (`../x`, an absolute path) is an error naming the scene. (Note from T1.5.)
- **Behaviours:** B02, B03, B04
- **Done when:**
  - Each error has a sample brief that triggers it.
  - A fiction profile with facts switched off accepts a brief without facts.

### T1.8b Check framework and the brief-only checks
- **Status:** done
- **Needs:** T1.8a
- **Do:**
  - The check framework (B07): each taste check is named in the engine; the profile turns it on and sets its limit; the result is a warning naming the check, the scene and the limit. A check name in the profile that the engine does not know is a profile error.
  - In this task, only checks the brief alone can judge: words in one voice line, words in the title, shots in a video, labels in one scene, must-show questions per picture, a generated picture without a backup description, words the profile flags. Checks that need timings come in step 2.
  - The "words the profile flags" check reads its words from a `words` list in its profile settings (README 34).
- **Behaviours:** B07 (brief-only checks)
- **Small fixes left from the T1.8a review (same files):** in `tests/application/test_validate.py` drop the no-effect `secret.png` setup line, build the missing-image brief once, and make `profile_with_facts` assert its replace changed the text; in `application/validate.py` drop the needless `strip()` on the fact source and take the places named in the not-found message from `project_layout` (one place knows the order); the missing-profile message should say the folder does not exist or has none of its files, and its test belongs in `test_profile_loader.py`.
- **Done when:**
  - Each check has a sample brief that triggers it.
  - Changing a limit in the profile changes the result of that check.

### T1.9a Pictures and Voice stations, and "made from"
- **Status:** done
- **Needs:** T1.7b, T1.8b
- **Do:**
  - The shape every later station follows: a station is given its ports, the profile and the video's folder, takes the job and returns a new job, and can name the tools it used (so the pipeline can release them in T1.9c). It never calls another station.
  - What a result was made from: per scene and station, the scene's fields used, the profile settings and prompts used, the adapter and its options, and the fingerprints of files read; a result that depends on another one also holds a short digest of that one's "made from". A result whose "made from" is unchanged is skipped (B90, station side).
  - Pictures, the simplest correct thing: a supplied image is used as it is, with no generation and no check (B23); a description makes one picture. Voice: the line is turned into spoken words, spoken, and timed.
  - A result is always recorded as a name the asset lookup finds (a generated picture `pictures/scene-1-1.png` (README 82) is found in the video's folder; a supplied image keeps its brief name). Word timings are kept in the voice record of the job.
  - A tool that makes nothing (README 32) is flagged; with one option per scene in this step, that scene then has nothing usable, which is the "nothing usable" error naming the scene.
- **Behaviours:** B23, B90 (station side)
- **Done when:**
  - A brief with only supplied images makes no image generator call (B23).
  - Run a station twice on the same job: the second run calls no tool. Change one scene's line: only that line is respoken.

### T1.9b Motion, Render and the stub stations
- **Status:** done
- **Needs:** T1.9a
- **Do:**
  - Motion, the simplest correct thing: a scene whose brief asks for motion gets one clip.
  - Render: builds the timeline from the brief's scenes and their picture and voice records (only scenes in the current brief, B91), renders, then finishes the video into `output/`.
  - In this step the timeline holds each scene's picture and voice; a scene's length is where its last spoken word ends. Clips join the timeline in T4.1.
  - Check, Review and Report are stubs that record they ran (Check and Review have no ports in step 1, see T4.2, T4.3; the report itself is T1.11).
  - Each follows the station shape and the "made from" rule from T1.9a.
- **Behaviours:** B91 (render side)
- **Done when:**
  - A brief with one motion scene makes exactly one clip.
  - Render uses only scenes in the current brief; an old record of a removed scene is ignored.
  - A finished video file appears in the video's output folder (fake).

### T1.9c Pipeline, release, and the job on disk
- **Status:** done
- **Needs:** T1.9b
- **Do:**
  - The pipeline starts each station after the last one finishes, saves the job after each station, and releases the tools a station used when it is done (B97).
  - Intake's copy of the brief is what every station reads (B92).
  - A rerun loads the saved job and redoes only results whose inputs changed, and what depends on them (B90). A scene no longer in the brief is ignored and blocks nothing (B91).
  - The job store adapter saves the job as JSON in the video's folder, and passes the job store contract tests the fake passes.
- **Behaviours:** B90, B91, B92, B97
- **Note from T1.9a review:** release a station's tools also when the station raises (B97 must hold on errors too).
- **Done when:**
  - Change one scene's line: only that line is respoken, and only what depends on it is redone.
  - Remove a scene: its old state blocks nothing.
  - Every fake records being released after its station.
  - B92: with fakes, `brief.md` is edited between two stations; the later stations still see the values from the start of the run.

### T1.10 Manager: deciding on errors
- **Status:** done
- **Needs:** T1.9c
- **Do:**
  - The manager runs the pipeline and is the only place that decides what happens on an error, exactly as the table in `docs/architecture.md` section 7.
  - Temporary error: wait and retry a limited number of times; a usage limit waits until the time the error names plus the profile's extra minutes, the profile's default minutes when it names none, giving up after the profile's hours (B93). Uses the clock port.
  - Tool not ready: print the error and its fix, exit.
  - Brief wrong, or nothing usable: print, notify, exit.
  - Unknown: keep the log, notify, exit.
  - One failed option or line never stops the run unless nothing usable is left (B94, skeleton part).
- **Behaviours:** B93, B94
- **Decided (README 35, 36):** the job stays saved after each station only; a retry reruns the pipeline, which skips finished work. The waiting numbers come from a new `[waiting]` table in the profile's settings (retries 3, extra minutes 2, minutes when no time is named 30, give up after 6 hours); add it to the settings model and the sample profile.
- **Done when:**
  - A fake limit reply makes the manager wait exactly the right time on the fake clock.
  - Each kind of error gives its own outcome, and the notifier fake records the message where the table says to notify.

### T1.11 Report station and exit codes
- **Status:** done
- **Needs:** T1.9c
- **Do:**
  - `report.md` in the video's folder, written through the project files port (README 33), with three parts: Done, Look at, For a human; and the run time (B80).
  - It lists every rewritten spoken line (written and spoken side by side), and every weak result flag.
  - It always ends with "watch it, then post it yourself" (B82). Nothing is ever posted.
  - Exit codes: brief wrong, built with things to look at, built clean, stopped by an error (B83). Define them in one place.
- **Behaviours:** B80, B82, B83
- **Done when:** the sample run's report has the three parts and the last line; each ending gives its own exit code.

### T1.12a Wiring, `reel check` and `reel make`
- **Status:** done
- **Needs:** T1.10, T1.11
- **Do:**
  - The wiring reads the profile and builds the adapters it names, from one list per port of the adapters the engine has (in step 1: the fakes). It is the only code that knows concrete adapters. Project files, job store and clock are fixed (decision 29); the system clock adapter is added here.
  - A brief lives at `<project>/videos/<id>/brief.md`; the project folder is found from the brief's path (resolved, absolute).
  - Loading the profile goes through one small manager step (note from T1.10 review below).
  - `reel make <brief>` builds the stations and runs them through the manager; it prints the manager's message and exits with its code (B83).
  - `reel check <brief>` runs intake and validate only, prints errors or warnings, and is fast (B06).
  - The CLI only parses, calls, and prints; no business logic.
- **Note from T1.5 review:** the project files port promises full paths; build its disk adapter with the resolved (absolute) project root.
- **Note from T1.10 review:** the profile chooses the notifier and holds the waiting numbers, so it is loaded before the manager's run starts. Loading it (and a wrong or missing profile) still goes through the manager: one small manager step loads the profile and turns a wrong profile into the "brief wrong" outcome, printed only, since there is no notifier yet. The CLI decides nothing.
- **Note from T1.11:** the four exit codes and the rule for a finished job live in `domain/exit_codes.py`; here the CLI exits with them, and a test shows each real ending (brief wrong, stopped by an error, built clean, built with things to look at) gives its own code (B83).
- **Behaviours:** B06, B83 (each real ending)
- **Done when:**
  - `reel check` on a 12-scene brief finishes in under 5 seconds.
  - `reel make` on a brief with fakes ends with its exit code; a wrong brief, a wrong profile, an error and a clean build each give their own code.
  - import-linter confirms the CLI does not import adapters.

### T1.12b `reel doctor` and `reel status`
- **Status:** done
- **Needs:** T1.12a
- **Do:**
  - `reel doctor` and the start of `reel make` ask every adapter the profile needs whether it is ready. A tool that is not ready is named with its fix, and nothing is made (B95).
  - `reel status`: where each video's job is (which stations are done) and what was flagged.
- **Behaviours:** B95
- **Small fix left from the T1.12a review:** in `domain/project_layout.py` `locate_brief`, drop the leftover `resolved = brief_path` alias and use `brief_path`.
- **Done when:**
  - A fake set to "not ready" is named with its fix by `reel doctor`, and `reel make` exits before any work.
  - `reel status` lists each video with a saved job.

### T1.13 Sample brief and the end-to-end run
- **Status:** done
- **Needs:** T1.12b
- **Do:**
  - `videos/sample/brief.md` (English, a few scenes, one supplied image from `input/`, one description, a number in a line, facts).
  - An end-to-end test: `reel make` runs every station with fakes and writes the report.
  - A forced failure (a profile or test setting that makes one fake fail) notifies you.
- **Small fixes left from the T1.12b review:** in `application/manager.py` the comment on `run_managed`'s catch-all calls it "the one catch-all" while `run_setup` has the other: make the two comments agree; in `tests/application/test_manager.py` remove the stray blank line between the asserts of the readiness test.
- **Done when:** the build-order "done when" for step 1 holds.

### Owner gate 1
- **Status:** passed 8 Dec (the owner left the open choices to the manager)
The owner runs `reel check` and `reel make` on the sample brief, sees the report, and forces a failure.
Then the owner says whether step 2 may start.

---

## Step 2: First real video

**Goal:** a brief with your own images becomes a watchable video with a real voice.

### T2.1a Spoken pieces and the number that cannot be said
- **Status:** done
- **Needs:** gate 1, P9
- **Do:**
  - The text normalizer port returns the spoken line in pieces (decision 41): each piece is a part of the written line and its spoken words; joined, the spoken parts are the spoken line. The fake does the same.
  - The Voice station keeps the pieces in the job with the voice result; the report still shows each rewritten line.
  - One plain domain function finds the spoken words a cue points at, through the pieces (decision 41), ready for the renderer in T2.4.
  - A number the normalizer cannot say raises a named brief error, so the run stops with exit 2 and names the number (decision 42).
- **Small fix left from the T1.13 review:** in `tests/test_end_to_end.py` the comment on the "one hundred forty years ago" assert calls it B80; say instead that it checks the spoken line, with the number in words, reaches the report.
- **Done when:** a cue on a number finds its spoken words in an English and a Bangla example (`৩৫০ টাকা` as one piece); a number the fake cannot say ends `reel make` with exit 2 naming it; the contract tests pass against the fake.

### T2.1b English text normalizer
- **Status:** done
- **Needs:** T2.1a
- **Do:**
  - Turn every number in a line into words the way people say it: years (decision 43), percents, money, ranges, decimals, units. Driven by a table of examples kept as test data. Own rules, no number library (decision 40).
  - The profile's pronunciation list (an option of the adapter) rewrites names and odd words in the spoken text only (B32).
  - Text on screen keeps its digits.
  - The language comes from the profile; nothing outside this adapter knows English. The sample profile uses it.
- **Behaviours:** B32
- **Done when:** the example table passes; contract tests pass against the fake and the English adapter; the report shows each rewritten line.

### T2.2 Speech synthesizer: Ollama phonon
- **Status:** done
- **Needs:** T2.1b
- **Do:**
  - Rewrite teachvid's phonon voice behind the speech synthesizer port. Read teachvid's code first (`~/Sites/advanced_python/teachvid/src`).
  - Heavy voice libraries run as a separate program, never as engine dependencies (B35).
  - One audio file per scene in `voice/` (B30). A line is spoken again only when its spoken text or the voice settings change (B31).
  - A mood the voice lacks is mapped to the nearest one it has, from the adapter options in the profile (B33).
  - Readiness: names the fix when Ollama is not running or the model is missing.
- **Behaviours:** B30, B31, B33, B35
- **Note from T1.7b review (first real adapter):** contract test inputs (pictures, audio) are placeholder bytes today; when the first real adapter joins, put its inputs behind one fixture backed by small supplied sample files, so only that fixture changes.
- **Small fixes left from the T2.1b review:** in `adapters/english/numbers.py`, the module docstring says "as a sign or a word" with the `1850 taka` example (decision 43); the spoken-name set leaves out words that are not units on their own ("degree", "Celsius", "Fahrenheit"), so "In 2020 Fahrenheit ..." stays a year; add a table row for it.
- **Note from the T2.1a review:** the domain's voice line type (written text, spoken text, mood) is used by no code and overlaps the spoken line; use it in the Voice station's work or remove it here.
- **Decided before this task (from T1.12b review):** `check_ready` stays light and loads no model (decision 48).
- **Done when:** contract tests pass on the fake; real tests (marked `real`) pass when asked; editing one line respeaks one file.

### T2.3 Aligner: word timings from pauses
- **Status:** done
- **Needs:** T2.2
- **Do:** split the spoken line at the profile's sentence punctuation (`.,!?…।`), snap the splits to pauses of 120 ms or more, share each phrase's time by word length; a laugh or gasp takes time but shows no words. Port the method from the coffee project's `engine.py`.
- **Behaviours:** B34
- **Note from T1.7a review:** the aligner contract test uses a made-up audio path; the real aligner needs a real audio file of the same words, so let the test fixture hand out a matching aligner and audio file.
- **Small fixes left from the T2.2 review:** in `adapters/ollama/speech_synthesizer.py`, `_with_real_lengths` checks for an empty `data` chunk before it patches the sizes; a blank `voice`, `url` or `model` gets the message "must be text that is not empty".
- **Note from the T2.2 review (for the owner, no change yet):** every voice adapter option counts in "made from", so changing `timeout_seconds` or `url` re-speaks every line.
- **Decided before this task (decision 49):** plain Python with the built-in `wave` module, no number library; the method's numbers are adapter options; accuracy is proven on a test WAV built from known parts (tone for speech, silence for pauses), so "hand-marked" timings are exact. The brief has no way yet to write a laugh or a gasp, so that part of B34 waits for T6.2 (noted there).
- **Done when:** a sample WAV gives timings within 0.2 s of hand-marked ones.

### T2.4a The timeline
- **Status:** done (approved in review round 4, 11 Dec)
- **Needs:** T2.3, P8
- **Do:**
  - The Render station builds the full timeline (decision 50) from the brief, the profile and the word timings: each scene's start, length, picture, voice, camera move, cut or dissolve, labels with their times (a word cue through the spoken pieces, decision 41; a seconds cue; no cue at the scene start), sound effects with their times and level; the title and the optional end card.
  - The profile gains the settings decision 50 names; the sample profile sets them (1080×1920 at 30 fps, a slow push in of 1.1 to 1.2 over about 3 s, text fade 0.28 s, sound effects at 0.3, no music).
  - A brief `Camera` the profile does not name is a wrong brief, found by `reel check`.
- **Behaviours:** B50 (the timeline has the profile's size and rate), B51, B52, B55 (proven on the timeline: no music track, effects at the profile's level)
- **Done when:** each behaviour is shown on the timeline built for a sample brief; the fake renderer receives it.

### T2.4b Pillow renderer: frames
- **Status:** done (approved in review round 2, 11 Dec)
- **Needs:** T2.4a, P11
- **Split (11 Dec):** frames here, the sound mix in T2.4c, the sheets in T2.4d, so each fits one review.
- **Do:**
  - The profile gains the `[text]` table (README 52, 56): the font file as an asset name (one font for title and labels), the sizes and colours of the title and labels, the title's and labels' height on the frame, the widest a line may be before it wraps, the title's outline colour and thickness, the labels' background colour, the space around and between labels. Copy Inter and Hind Siliguri (with their OFL licence files) from `~/Sites/coffee/assets/fonts/` into `shared/fonts/` (README 53); the sample profile uses Inter.
  - The Render station puts the text style into the timeline, with the font's full path found through the asset lookup (README 56). A font file that is nowhere is a wrong profile, found by `reel check`, like the end card.
  - The renderer adapter draws the timeline's frames with Pillow (decisions 39, 51): one full-screen picture per scene with its camera move, cuts and dissolves, title, labels and end card, text fading out in the last 0.28 s of a scene (B53).
  - Text style (fonts, colours, sizes, places) comes from the timeline; nothing is drawn but text and supplied pictures.
  - Render one line of Bangla text in a test, so font problems show up now (build order note).
  - Pillow joins the dependencies; the B35 test's allowed set and a new layer rule follow decision 51.
- **Small fix left from the T2.4a review:** in `application/validate.py` `_sound_problems`, work out `sound_file_name(name)` once.
- **Behaviours:** B50 (frames have the profile's size), B53
- **Done when:** B53 is measured on rendered frames; the Bangla line renders with the profile font; frames are made from a small sample timeline.

### T2.4c Renderer: the sound mix
- **Status:** done (approved in review round 2, 11 Dec; green after the owner's fribidi link)
- **Needs:** T2.4b
- **Do:** the renderer adapter mixes each scene's voice at its start and the sound effects at their times and the timeline's level into one WAV, in plain Python with the built-in `wave` module (README 57). A sound file in another rate or with two channels is converted to the voice's format.
  - Small fix left from the T2.4b review: in `tests/adapters/pillow/test_pillow_frames.py`, the docstring of `test_a_shorter_render_leaves_no_old_frames_in_the_folder` starts with "B90:", which this test does not prove; drop the prefix.
  - The Pillow renderer joins the wiring (`use = "pillow"`) and the renderer contract tests. Its readiness refuses when Pillow cannot shape text (raqm), naming the fix (README 58, B95); the Bangla test then also proves the letters are joined.
- **Behaviours:** B55 (on the mix: no music, effects at the profile's level), B95 (renderer readiness)
- **Done when:** the mix of a small sample timeline has the voice where the timeline puts it and an effect at the measured level.

### T2.4d Preview and look sheets
- **Status:** done (approved in review round 2, 11 Dec)
- **Needs:** T2.4c
- **Small fix left from the T2.4c review:** in `tests/adapters/pillow/test_pillow_mix.py`, `test_b55_voice_and_effect_add_up_...` builds the scene and then overwrites `1.wav` at loudness 0.9; pass `voice_loudness=0.9` to `scene()` and drop the second write.
- **Do:** the renderer port also makes the preview sheet before the full render (a still at 30% and 85% of each scene, B57) and the look sheet after it (4×3 frames, B58); the Render station asks for both and never draws (decision 51).
  - The numbers come from a new `[sheets]` table (README 59); preview at `preview.png` in the video's folder, look sheet at `output/<id>-look.png`, made from the drawn frames.
- **Behaviours:** B57, B58
- **Done when:** the preview image appears before the video; one 4×3 look sheet lies next to the video.

### T2.5a Font warning
- **Status:** done (approved in review round 2, 11 Dec)
- **Needs:** T2.4d, P12
- **Split (11 Dec):** the font warning here, the timing checks in T2.5b.
- **Do:**
  - The renderer port answers which characters of a text a font cannot draw (README 54); the fake and the Pillow renderer answer it, with contract tests.
  - Validate asks it for every on-screen text (the title and every label) with the `[text]` font, and warns per character: the character, its Unicode name, and where it is (B05). Always on (README 60).
  - `reel check` builds the renderer the profile names for this one question (README 60).
- **Small fixes left from the T2.4d review:** in `tests/application/test_render.py` (~144), use the `preview` variable in both asserts; in `adapters/pillow/sheets.py`, name the sheet's cell height `cell_height` (not a second `height`); in `tests/adapters/pillow/test_pillow_sheets.py` (~80), merge the two `model_copy` calls.
- **Small fixes left from the T1.8b review (`application/checks.py`):** the words-on-the-wrong-check message names `flagged_words` outside the table; make it neutral ("this check takes no list of words"); rename `_needs_of` to say what it returns.
- **Behaviours:** B05
- **Done when:** a Bangla label with Inter warns in `reel check`; the same label with Hind Siliguri does not (README 62: the en dash example of L75 does not hold for these font files).

### T2.5b Timing checks
- **Status:** done (approved in review round 3, 11 Dec)
- **Needs:** T2.5a, P13
- **Small fixes left from the T2.5a review:** in `application/validate.py` `_check_profile_files`, write plain steps, font first (drop the one-item list; a short comment says the `None` test is for the type checker); in `tests/cli/test_cli.py`, the B06 test also spies on `build_renderer` and asserts it ran once.
- **Do:**
  - The taste checks that need timings (B07), run in the Render station on its timeline on every run (README 55, 61), as warnings in the report: a label on screen long enough, and never cued in the last part of its line; one picture held at most this long; nothing changing at most this long; the same picture too often in a video or in a row; camera moves and moving scenes per video; sound effects per scene and the loudest effect; a short scene that dissolves in (L33: a scene under 3 s should come in with a hard cut, so the warning is for a dissolve).
  - Their names join the one list in `application/checks.py`, so an unknown check name is still a profile error. The sample profile switches on a few with the coffee limits from `docs/behaviour.md`.
- **Behaviours:** B07 (timing checks)
- **Done when:** each check has a sample that triggers it and a profile limit that changes it; the warnings appear in the report.

### T2.6a Video finisher: ffmpeg
- **Status:** done (approved in review round 2, 11 Dec)
- **Needs:** T2.4d
- **Split (11 Dec):** the ffmpeg finisher here (B56), numbered builds in T2.6b (B98).
- **Do:** a `[finish]` table in the profile (README 63); the finisher port receives the targets and the frame rate; the ffmpeg adapter encodes the frames and the mix, sets the loudness in two passes, shrinks once when over the size limit, then measures the result and raises a plain error naming what is off (README 64). Readiness checks ffmpeg and ffprobe are installed. The adapter joins the wiring (`use = "ffmpeg"`) and the video finisher contract tests (its runs marked `real`).
- **Behaviours:** B56
- **Done when:** the finished sample passes the platform check (file size, loudness, true peak, picture size and frame rate) in a `real` test.

### T2.6b Numbered builds
- **Status:** done (approved in review, 11 Dec; its one should-fix was a README line, fixed by the manager)
- **Needs:** T2.6a, P7
- **Do:** the project files port answers whether a file exists in the video's folder; the Render station writes the next numbered video and its look sheet (README 38, 65); the report names the newest video.
- **Behaviours:** B98
- **Done when:** a rebuild keeps the earlier video; a rerun that changes nothing makes no new file.

### T2.7 Real sample video
- **Status:** done (approved in review round 3, 11 Dec)
- **Note for later (T3.1 review):** the phonon adapter accepts `true`/`false` for its number options (a bool is an int in Python); refuse them as the Draw Things adapter does; tidy in step 7.
- **Note for later (T2.7 review):** `reel make` prints its "Done: ... Read report.md" sentence twice (the terminal notifier and the CLI's own outcome); tidy in step 7.
- **Note for later (T2.7 review):** a video folder copied with its old `job.json` keeps the old job and output name even after its brief's `id` changes; the README says to copy only the brief and pictures. Decide in step 7 whether the job should notice a changed `id`.
- **Needs:** T2.5b, T2.6b
- **Do:** a demo profile and brief (`profiles/demo`, `videos/demo`, README 67) that use the real voice, renderer and ffmpeg with supplied images only. Real end-to-end test marked `real`.
  - A short "Getting started" in `README.md` (owner, 11 Dec: the product must be clean and easy to follow and run): what to install once (uv, Ollama with phonon, ffmpeg, fribidi and its link; fribidi comes before the first `make check`, whose Bangla test needs it), then `reel doctor`, `reel check`, `reel make` on the demo, and where the video and report appear. Every step copy-pasteable; `reel doctor` names any missing piece with its fix.
- **Done when:** `reel make` turns it into a watchable video.

### Owner gate 2
The owner watches the video. Then says whether step 3 may start.
- **Passed 11 Dec by the manager, on the owner's instruction of 11 Dec** ("take decisions for me and complete the project"): `videos/demo/output/demo-1.mp4` is 15.9 s, 1080×1920 at 30 fps, −14.7 LUFS, −1.5 dBTP, 4.5 MB; the platform check passes 13 checks (one optional warning: no subtitles); the look sheet shows the title, the `196 °C` label, all three pictures and the scene changes; the report has nothing to look at and shows the number spoken as words. **Owner: watch it when you are back** (`open videos/demo/output/demo-1.mp4`).

---

## Step 3: Generated pictures

**Goal:** a brief with descriptions only becomes a video.

### T3.1 Image generator: Draw Things
- **Status:** done (approved in review round 3, 11 Dec)
- **Needs:** gate 2 (passed), P6 (decided: README 71); see also README 72, 73
- **Do:** pictures at the profile's size (coffee 864×1536; here 896×1600, README 74) (B10); when the tool returns nothing, ask 3 times 30 s apart, then report that option as skipped (B19); the blank-edge trim as agreed in P6 (B18); readiness names the fix (turn on the Draw Things API); release when done.
- **Behaviours:** B10, B18, B19
- **Done when:** contract tests pass on fake and real; a picture with a blank top strip comes out trimmed.

### T3.2 Vision model: Strata
- **Status:** done
- **Small fix (from the T3.1 review):** in `tests/adapters/drawthings/test_drawthings_image_generator.py`, start the non-HTTP socket server's thread with `daemon=True` (or `server.settimeout(5)`), and add a test that sides of 128 and 8192 are accepted.
- **Needs:** gate 2
- **Do:** answers yes/no questions about a picture, and ranks pictures; the thinking level comes from the profile (checks low, facts medium) (B21); readiness names the fix; releases its model when done (about 11 GB of 16) (B97).
- **Behaviours:** B21, B97
- **Decided 11 Dec (README 75, 76), was open from the T1.6 review:** the yes/no method also receives the description and the kind of questions (checks or facts, in separate calls); ranking uses the same vision model at the facts level with a new fixed prompt `prompts/picture-rank.md` (sample and demo profiles get one).
- **Done when:** contract tests pass on fake and real; the request carries the profile's level.

### T3.3a Picture questions from the profile
- **Status:** done
- **Needs:** T3.2
- **Do:** read the check and fact questions from `prompts/picture-check.md` (README 79); the judging prompt is the rest of the file. One small application step gives the questions for a scene: its checks are the brief's `Must show` questions then the profile's check questions, its facts are the profile's fact questions. The fake vision model can also be scripted by question ("say no to this question for this picture"), as the T1.7b review asked. The sample profile's prompt gets the coffee standard questions (B15: no readable words, painted to every edge, natural hands when people are shown, a lived-in room around a table), worded to be judged like a viewer on a phone (B16). The station asking them is T3.3b.
- **Behaviours:** B15, B16
- **Done when:** changing the prompt file changes the questions; a profile without the headings has none of that kind; a malformed question list is a clear profile error.

### T3.3b Picture rounds and options
- **Status:** done
- **Needs:** T3.3a
- **Do:** the rounds of README 80 for the main description: paint option k for every scene still without a pass, then check them all; the first pass is taken (B11); every option kept and every answer in the job, the chosen one marked (README 82, B22); a generator that gives nothing skips that one option and the run goes on (B19 station half, B94); a checker that gives no answer is not a pass and is flagged with its likely cause (README 78). Until T3.3c, a scene with no passing option takes its closest one (README 81's last rule) and is flagged with what it missed; T3.3c adds the one-miss rule, the backup and the hook. A `[pictures]` table with `options`. One shared call list several fakes can append to, so a test sees all paints before all checks (B24), as the T1.7b review asked.
- **Behaviours:** B11, B17 (station half: facts asked with the description, checks in a separate call), B19 (station half), B22, B24, B94
- **Done when:** with fakes, a pass on option 1 paints one picture; the call order shows all paints before all checks; a failed paint skips that option; every option and answer is in the job.

### T3.3c Near pass, backup and the hook
- **Status:** done
- **Needs:** T3.3b
- **Small fix (T3.3b review nits):** rename the facts-only unanswered test to say it has only fact questions; `a`/`q` loop names in `pictures.py` to `answer`/`question`; a profile-loader test for a missing `[pictures]` table and for `options = 0`.
- **Do:** the near pass of README 81 (exactly one `Must show` missed after the main description; the backup rounds; the closest option of all), flagged with the missed questions and listed in the report (B13, B14); the hook (scene 1) gets every option and the vision model ranks those that pass, with `prompts/picture-rank.md` (README 76, 80, B12). No picture ever waits for a human.
- **Behaviours:** B12, B13, B14
- **Done when:** fakes drive each of the three near-pass paths and the job never stops for a picture; scene 1 paints every option and asks for a ranking; the report shows the missed questions.
- **From README 78 (T3.2 review):** when the vision model gives no answer, the option is not taken as passing; it is flagged "the checker could not answer" with the likely cause, in words the engine knows (the reply may be cut short; see the reply-length options of `[adapters.vision_model]`), naming the kind of question.
- **Notes from the T3.1 review:** Draw Things cannot unload its model (its `release` does nothing), so the paint-all-then-check-all rounds (B24) are what keep Draw Things and Strata from loading together; the image port returns only yes or no, so the report can say an option was skipped but not why (a later port change if wanted); the README Getting started must name Draw Things (and Strata) in the task that first switches a profile to them.
- **Settled for T3.3a and T3.3b (open from the T1.7b review):** the fake vision model is scripted by question (T3.3a); one optional shared call list several fakes append to shows the order across fakes (T3.3b).

### T3.4 Picture checks in validation
- **Status:** done
- **Needs:** T3.3c
- **Small fix (T3.3c review nits):** in `pictures.py` `_is_near_pass`, drop the `count(True)` guard that can never matter and write the miss count as `sum(answer is False for answer in must_show) == 1`; in `test_pictures.py`, build the tests that assume 4 options (the tie test's `range(2, 5)`, the one-pass hook test, the two `rank_as((2, 0, 1))` tests) from the profile's option count, or state the assumption once.
- **Do:** the picture taste checks from B07: a question asking for a count, a camera effect, a fine shape or empty space; a description naming text, a logo or printed things; reused library pictures over the limit or used for the hook.
- **Decided (README 83):** three named checks, `question_words` and `printed_words` (words from the profile, like `flagged_words`) and `library_pictures` (a `max`; an `Image` found in the page theme or `shared/` is a library picture; the hook never uses one). The sample profile turns them on with the coffee words and limit.
- **Behaviours:** B07 (picture checks)
- **Done when:** each has a sample that triggers it.

### T3.5 Real generated demo
- **Status:** done
- **Needs:** T3.4
- **Small fix (T3.4 review nit):** parametrize `test_b07_the_word_checks_need_a_list_of_words` over the two check names.
- **Do:** a second demo brief whose scenes are descriptions only (`Picture`, `Backup`, `Must show`), on a profile that uses Draw Things and Strata with the real voice, renderer and finisher; a real end-to-end test marked `real`; the README Getting started names Draw Things and Strata (what to open, which model to load, the memory note) and how to run this demo.
- **Decided (README 84):** `profiles/painted` and `videos/painted/brief.md`; Draw Things and Strata; 3 options; coffee's prompts.
- **Decided in review (README 85):** Strata is ready when it lists the model, loaded or not (its idle unload reloads on the next question).
- **Done when:** `reel make` on it turns descriptions into a watchable video, and the report lists any near pass.

### Owner gate 3
The owner runs a descriptions-only brief and watches the video.
- **Passed 11 Dec by the manager, on the owner's instruction of 11 Dec** ("take decisions for me and complete the project"): `reel make videos/painted/brief.md` turned three descriptions into `videos/painted/output/painted-1.mp4`, 15.8 s, 1080×1920 at 30 fps, loudness within 1 LU (the real test measured it, a fresh run took about 15 minutes); the look sheet shows one consistent painted picture-book style, the subject big in each scene, no letters, no blank strips, the title and the `196 °C` label clear; every option passed, the hook painted 3 and was ranked, scenes 2 and 3 stopped at option 1; the report has nothing to look at. One thing to know: scene 3's painter added a person who was not asked for (natural hands, passed the people check). **Owner: watch it when you are back** (`open videos/painted/output/painted-1.mp4`).

---

## Step 4: Motion, check, review

**Goal:** moving scenes work, and the report lists problems.

### T4.1a Motion in the pipeline
- **Status:** done
- **Needs:** gate 3
- **Small fix (T3.5 review nits):** `tests/test_painted_real.py` docstring says Strata needs the model "loaded"; say "listed (loaded or not)" (README 85). Parametrize the "unloaded"/"loading" readiness test in `tests/adapters/strata/test_strata_vision_model.py` instead of a loop.
- **Decided (README 86, 87, 90):** the motion port says whether it made a clip; a clip that was not made leaves the still picture, flagged. A clip is a folder of frames, frame 0 the still; the renderer plays it forward then backward over the scene; a moving scene gets the still camera. Validation refuses a moving scene with a camera move, a timing cue or a people word from `[motion] people_words`.
- **Do:** the port change and the fake; the Motion station records the clip folder or flags a missing one; clips join the timeline (in step 1 the timeline holds only pictures and voice; see T1.9b) and the Pillow renderer draws the clip's frames forward then backward (B42); the moving scene's camera is still; validation (B43); clips reused on a rebuild (B44). All with the fake motion generator.
- **Behaviours:** B42, B43, B44
- **Done when:** a fake clip plays forward then backward with no jump at the turn; a breaking brief fails `reel check`; a rebuild makes no motion call.

### T4.1b Motion generator: Wan in Draw Things
- **Status:** done (code approved in round 3; its real painted run moved to T4.1c, because Strata was down)
- **Needs:** T4.1a
- **Small fix (T4.1a review nits):** in `adapters/pillow/renderer.py`, work out the clip frame as `first_video_frame_of(seconds, fps) - first_video_frame_of(entry.start, fps)` so a preview moment can never give a negative index; and make `first_video_frame_of`'s docstring true (it is the same test as `_entry_index_at` but for a tiny allowance).
- **Decided (README 88, 89):** Wan 2.2 in Draw Things, then optical flow bends the sharp original (port `move.py`); OpenCV and NumPy only in this adapter (import-linter contract); the weights are a vertical ramp from the ground line; coffee's values as option defaults.
- **Do:** the adapter, its options, readiness (Draw Things up; the Wan model shows only at the first clip, like the painter), its contract tests (real ones marked `real`); a moving scene added to the painted demo; the README Getting started names the Wan model to download.
- **Behaviours:** B40, B41
- **Done when:** a clip's frames keep the still's sharpness (one real Wan clip and the real contract test passed, 11 Dec); the real painted run is T4.1c.

### T4.1d Strata lets go before Wan
- **Status:** done (code approved in round 2; the real proof is the T4.1c run. A real test waited the full 180 s with Strata still saying "loaded": the owner is asked to check Strata's idle setting)
- **Needs:** T4.1b
- **Decided (README 97):** Strata's release waits until Strata says the model is unloaded, every few seconds, up to `release_wait_seconds` (180); only when this run asked Strata something and the model is still loaded; raises nothing; no private unload.
- **Do:** the release in `adapters/strata/vision_model.py` with its option and tests on the played server (loaded → unloaded; never unloads → returns after the limit; not used this run → no wait); the option shown, commented, in the painted profile.
- **Behaviours:** B97
- **Done when:** the tests pass; the T4.1c run makes the moving scene with Strata still answering afterwards.

### T4.1e Strata release: wait on memory, not the status word
- **Status:** done by decision 102 (12 Dec, the owner said yes): no code change; the painted page does not wait, like coffee; the extra Strata server on port 8080 was stopped
- **Needs:** T4.1d
- **Found (12 Dec, manager):** Strata frees its model by itself when idle (`strata status` showed GPU 0.2/13.0 GiB, engine process under 1 MB), but `/v1/models` keeps saying `"loaded"`, so the T4.1d wait for "unloaded" never ends (the real test waited 182 s). There is no idle setting in the app window, and port 47831 serves the app's page for every path (no settings, no `/metrics`). Do not change Strata's settings.
- **Measure first:** ask Strata one tiny question, then read `strata status` (`/Applications/Strata.app/Contents/Resources/control/bin/strata status`, the `GPU 0` line) every 10 s until the memory drops; the script is `watch_unload.sh` in the 12 Dec session's scratchpad. The 12 Dec run was cut short when the session closed.
- **Measured so far (12 Dec, second session):** the `GPU 0` memory is the 5th field (`awk '{print $5}'`; the first script read the chip name, so its 12-minute run measured nothing). Idle before a question: 0.3/13.0 GiB. While answering one short text question: 13.0/13.0, free memory 1 to 2 %. After the answer: still 9 to 12.9 GiB at 106 s idle (the run was stopped there). So Strata does hold the memory after a question; how long it keeps it is still unknown. The fixed script is `watch2.sh` in the 12 Dec second session's scratchpad; rerun it with 60 idle samples.
- **Found online (12 Dec, Strata's own docs, github.com/Niko1221/Strata, docs/DETAILS.md "Sharing the GPU with other programs"):** "By default the model stays loaded until you close Strata." The idle unload (`idle_unload_s`, label "Unload after idle seconds") is OFF by default and is not set in either running config, so Strata never lets go: the earlier "it frees memory by itself" was wrong. Where to set it: Strata app → Models → "Expert mode" (top right) → "Expert settings" card → "Unload after idle seconds"; it applies when the model is loaded again. With it set, `/v1/models` says "unloaded" once the model is out, so the T4.1d wait works unchanged. There is also a documented unload-now call, `POST /unload` (decision 77 said there was none), but only on the engine's own address, which needs the API key; the app's address 47831 does not pass it on. Also running: a second Strata server on port 8080 (`strata launch`, sq-10-fp8, started 8 Dec), besides the app's own.
- **Do:** pick the simplest release that works (amend README 97): either wait the measured idle time plus a margin, or read real memory. (The web page wording was already removed in T4.3a round 2.)
- **Done when:** the real release test passes within the profile's wait.

### T4.1c Real moving demo
- **Status:** done (12 Dec, the manager's run after decision 102: `reel make videos/painted/brief.md` made `output/painted-2.mp4` in 31 min 21 s with Wan beside Strata, no crash, swap 5 to 7 GB; scene 1 sways (frames at 0.5, 2.5 and 4.5 s compared); Check flagged nothing on the moving scene; Strata's video questions ran after Wan; Claude's review ran for real: not ready, overall 6, life 4, 7 fixes. The separate painted real test was not run again, to save the owner's time)
- **Waits for:** T4.1e.
- **Needs:** T4.1d, and Strata answering
- **Do:** `reel make videos/painted/brief.md` with the moving hook; look at frames of scene 1 in the video; the painted real test once (`uv run pytest --real -m real --no-cov tests/test_painted_real.py`), timed; update README Getting started's first-build time with the measured fresh time. Check runs on the rendered painted video with motion: no jump, odd frame or frozen flag on the moving scene (T4.2b's B42 proof was on raw clip frames only). Check's vision questions run for real after Wan (README 97: does Draw Things still hold Wan when Strata loads?); look at the contact sheet.
- **Behaviours:** B40, B41 (for real)
- **Done when:** the painted demo makes a moving scene for real, and the README time is true.

### T4.2a Check: the video inspector and the picture faults
- **Status:** done (after 3 rounds the owner allowed the reviewer's last one-value test fix without a 4th review; the manager checked it catches the mutant)
- **Needs:** T4.1b
- **Decided (README 91, 92, 95):** a new port, the video inspector (length, size, small grey frames, sound samples, a frame saved as a picture), with one ffmpeg adapter fixed in the wiring; the fault rules in the Check station in plain Python; each fault a named `[checks.*]` check with coffee's numbers as the profile values; a fault is a Check flag naming the time and the scene; Check's "made from" holds the video's fingerprint.
- **Do:** the port, its fake and the ffmpeg adapter with contract tests (real ones make tiny sample videos with ffmpeg); the Check station reads the recorded video and flags: too long, black frames, a frozen picture (from `~/Sites/coffee/check_reel.py`; too big is the finisher's, decision 92); the profiles get the new checks.
- **Behaviours:** B60 (limits, black, frozen)
- **Done when:** a sample video with each of these faults is flagged at the right time and scene; a clean one is not; a rebuilt video is checked again.

### T4.2b Check: jumps, odd frames, empty frames, held views
- **Status:** done (B42 on a rendered video with motion moved to T4.1c)
- **Needs:** T4.2a
- **Small fix (T4.1d review nits):** in `adapters/strata/vision_model.py` move `NETWORK_ERRORS` above the comment "The format lines are protocol…" so that comment sits on `ANSWERS_FORMAT` again; in `tests/adapters/strata/test_strata_vision_model.py` give the two quiet-return release tests `release_wait_seconds=0.05, release_check_seconds=0.01`, so a regression fails at once instead of hanging 3 minutes.
- **Do:** from `check_reel.py`: a one-frame jump that is not a planned cut (the timeline says where the cuts are), a single odd frame between two that match, a mostly empty frame, one view held too long; each a named check.
- **Behaviours:** B60 (jump, flicker, empty, held), B42 (a clip loops with no jump: Check finds none)
- **Done when:** a sample with each fault is flagged at the right time and scene; the painted demo's moving scene gives no jump.

### T4.2c Check: sound and the hook
- **Status:** done
- **Needs:** T4.2b
- **Small fix (T4.2b review nits):** in `application/video_checks.py` the comment above `PLANNED_CHANGE_FRAMES` also names "a label popping in"; optionally, exact-edge tests for `ODD_FRAME_BACK_SHARE` (`<`), `EMPTY_CELL_CONTRAST` (`>`) and the scene's middle frame (`int`).
- **Decided (README 92):** sound and hook faults are named checks on the finished video.
- **Do:** from `check_reel.py`: an audio click and clipping (from the inspector's sound samples); the hook: a full first frame (not mostly plain), nothing popping in (the first half second against the next, decision 92), motion within the first second, voice at once.
- **Behaviours:** B54 (all but the readable title, which is T4.2d), B60 (click, clipping)
- **Done when:** a sample with each fault is flagged at the right time; our demo videos are clean.

### T4.2d Check: contact sheet and the vision check
- **Status:** done (the real check after Wan is in T4.1c)
- **Needs:** T4.2c
- **Small fix (T4.2e review nits):** the decision 98 validator in `domain/profile.py` lists both the pill and the outline when both are too wide, in one message; the `widest_line` comment in the three profiles says that with twice `label_padding` or twice `title_outline_width` it must fit the video width (README 98); rename the decision 98 test in `tests/application/test_profile_loader.py` to "one more pixel of padding".
- **Decided (README 93, 94):** the renderer draws the contact sheet from the inspector's frames; `prompts/video-check.md` with scene, hook and whole-video questions, asked through the vision port.
- **Do:** the contact sheet of every scene change and flagged moment; the vision check of each scene's middle frame, the first frame (readable title) and the contact sheet; the prompt file in every profile.
- **Behaviours:** B61, B62, B54 (readable title)
- **Done when:** the sheet exists and shows the flagged times; a fake "no" answer appears in the report and the job goes on. (The painted demo checked for real, with Wan before it, is in T4.1c.)

### T4.2e reel check: label width and contrast
- **Status:** done
- **Needs:** T4.2c
- **Small fix (T4.2c review nits):** the `audio_clipping` comment in the three profiles names the finisher's `true_peak_dbtp` instead of repeating "-1.5 dBTP"; `tests/inspect_parts.py` uses `FINISHED_SOUND_RATE` instead of the literal `anullsrc=r=48000`; one comment on the loose `startswith("audio clipping at 0.0")` in the real ffmpeg clipping test (AAC priming moves the first full-scale sample to about 0.01 s).
- **Decided (README 96):** both come from the brief and the profile, so `reel check` warns before the build: the renderer says which texts have a word wider than `[text] widest_line` (like the font check, 54); `[checks.label_contrast] min` (4.5) against the label colour and its pill colour.
- **Do:** the renderer port's new question and its Pillow answer with contract tests; the two warnings in validation; the check in every profile.
- **Behaviours:** B60 (label too wide, low contrast)
- **Done when:** a too-wide word and a low-contrast pill are warned by `reel check`; our demo briefs are clean.

### T4.3a Art reviewer port and its Claude adapter
- **Status:** done (review 1 said CHANGES NEEDED on 12 Dec; the round 2 fixes below were checked by the manager with `make check` and one real Claude contract run, 3 passed in 4.4 s; no second full review, owner's quota plan. `--add-dir` was not needed: Claude reads the sheets from outside its neutral folder)
- **Round 2 fixes (from review 1, manager's rulings):**
  1. Blocking: `--allowedTools Read` only pre-approves Read; Bash, Edit, Write, WebFetch and MCP servers stay available. Add `--tools Read` (only Read exists) and `--strict-mcp-config` (no MCP servers), keep `--allowedTools Read`; update `test_it_passes_the_exact_arguments`; then one real run: `uv run pytest --real -m real --no-cov tests/contracts/test_art_reviewer.py tests/contracts/test_tool.py -k "Claude or claude"`.
  2. Ruled yes: run `claude` in a neutral working folder outside the project (for example a temporary folder), so it does not load the project's CLAUDE.md, AGENTS.md and memory (cost and noise); the sheet paths are already absolute. Test that `cwd` is not the project.
  3. Tests for the surviving mutants: a reset time exactly now rolls to tomorrow; a reply exactly the longest limit length; a non-zero exit with output only on stdout; more than 12 lines of output keeps the last 12; a wrong `command` option.
  4. `tests/contracts/test_art_reviewer.py:27`: say "the port promise (README 99)", not B93.
  5. `adapters/fakes/art_reviewer.py:14`: "one entry per `review` call".
  6. Remove the web page wording from `adapters/strata/vision_model.py` and the painted and sample `settings.toml` comments (see T4.1e): Strata frees its memory by itself; there is no settings page.
  (The README Getting started gap, Claude Code as a needed app, was fixed by the manager.)
- **Needs:** T4.2d, T4.2e
- **Decided (README 99):** a tool port: two sheet pictures and a prompt → the raw answer text, or nothing; chosen in the profile; the first real adapter runs `claude -p` allowed only to read the two sheets (coffee's `art_review.py` and `claude_cli.py`); a usage limit is a temporary error naming the reset time.
- **Do:** the port, its fake (scripted answers, a broken one, nothing), the Claude adapter with readiness (the `claude` command found) and contract tests (real ones marked `real`); wiring and the `[adapters.art_reviewer]` table in every profile (fake in demo and sample, claude in painted).
- **Behaviours:** B93 (a usage limit waits), B95 (readiness)
- **Done when:** the contract tests pass on the fake and, when asked, on the real Claude.

### T4.3b Review station
- **Status:** done (review 1 said CHANGES NEEDED on 12 Dec; all findings fixed in round 2 and checked by the manager: `make check` and the real demo test pass; no second full review, owner's quota plan. Reference video copied from coffee to `profiles/painted/theme/reference/`, kept out of git; demo has a tiny real one; decision 101)
- **Needs:** T4.3a
- **Decided (README 99, 100):** the station makes the frame sheet (one frame every `[review]` seconds, through the inspector and the renderer) and the reference sheet, builds the prompt from `prompts/review.md`, the parts and the scene times, reads the scores and fixes, asks once more when broken and keeps the raw answer; ready = the profile's bar.
- **Do:** B70 to B74; the `[review]` table in every profile; the reference asset for painted (see README 100).
- **Behaviours:** B70, B71, B72, B73, B74
- **Done when:** fake answers give the right verdict; a broken answer once still gives a review; a "not ready" review ends the job normally; another profile uses its own reference.

### T4.4 Report lists everything
- **Status:** done (review 1 said CHANGES NEEDED on 12 Dec; all findings fixed in round 2, checked by the manager with `make check` and a mutant of the review record line; no second full review, owner's quota plan. Left for later, a nit: two B80 test names still say "three part" though the report now has four)
- **Needs:** T4.3b
- **Do:** the report lists every near pass, every check finding and every review fix (B81).
- **Behaviours:** B81
- **Done when:** each appears in the sample report.

### T4.5 Setup guide, prompts guide and the setup skill
- **Status:** done (12 Dec; review 1 said CHANGES NEEDED, 8 fact fixes made by the manager, no code touched; decision 103 added at the owner's word: agents work only through our commands, customize only to change an existing reel)
- **Needs:** T4.4
- **Do:** `docs/setup.md`: a developer sets reelfactory up from scratch on a Mac, step by step, with what each step checks and the known traps (fribidi link, one Strata only, Strata's idle unload, Draw Things models, Claude Code logged in). `docs/prompts.md`: every prompt file of a profile, which station reads it, its headings and placeholders, what the engine adds, how to write one for a new page. `.claude/skills/reelfactory-setup/SKILL.md`: an agent sets the project up and proves it, stopping for what only the human can do. README's Getting started stays short and links to both. Coffee's Strata skill (`~/Sites/coffee/.claude/skills/strata/SKILL.md`) is corrected to decision 102.
- **Done when:** every command in the docs runs as written; every fact matches the code and README decisions.

### Owner gate 4
- **Status:** passed 12 Dec: the owner watched `videos/painted/output/painted-2.mp4` (moving hook, checks, Claude's review) and said it is ok

---

## Step 5: Studio

**Goal:** an agent writes a brief that passes `reel check` without hand edits.

### T5.1 Coffee profile
- **Status:** done (17 Dec; review 1 said CHANGES NEEDED, all 8 findings fixed and checked by the manager with `make check`; no second full review, quota plan. The voice and number adapters are fakes until T6.1 and T6.2)
- **Needs:** gate 4
- **Do:** `profiles/coffee-bd/` with the coffee limits from B07, prompts, theme and reference video. No engine code changes.

### T5.2 Studio guide and brief template
- **Status:** done (17 Dec; review 1 said CHANGES NEEDED, all 8 findings and the proof's 8 questions fixed, checked by the manager with `make check`; README 105)
- **Needs:** T5.1
- **Do:**
  - The studio guide with every rule from "Moves to the studio guide" in `docs/behaviour.md`, a brief template, and the verdict table (B101).
  - Every L number in `~/Sites/coffee/LESSONS.md` ends up as an engine check or a guide rule (B100). Keep a table L number → where it went.
- **Behaviours:** B100, B101
- **Done when:** an agent given only the guide writes a brief that passes `reel check` without hand edits.

### Owner gate 5
- **Status:** passed 17 Dec by the manager (owner's choice of 17 Dec: gate 5 the manager's, gate 6 the owner's). A fresh agent given only `profiles/coffee-bd/guide.md` wrote `videos/gate5-fresh-beans/brief.md` (11 scenes, Bangla, 8 facts with links) and it passed `reel check` on its first run, clean, with no hand edits. Its facts are not checked for posting: two links (Consumer Reports, NCA on the fridge) were taken from search snippets.

---

## Step 6: Bangla, before going live

**Goal:** a Bangla video sounds and reads well enough to post.

### T6.1 Bangla text normalizer
- **Status:** done (17 Dec; review 1 said CHANGES NEEDED: numbers said silently wrong, never a digit to the voice; all 8 findings fixed, checked by the manager with `make check` and spot checks; README 106. **Owner at gate 6:** read `tests/adapters/bangla/examples.toml`, about 170 rows; the builder was least sure of the ঊন/উন spellings, the count-suffix list, `২০২৮-এ` kept as «দুই হাজার আটাশ-এ», and money 1100-1999 said as «এক হাজার দুশো টাকা»)
- **Needs:** gate 5
- **Do:** Bangla numbers into spoken Bangla words: `২০২৮` → «দুই হাজার আটাশ», `৩৫০ টাকা` → «সাড়ে তিনশো টাকা». An example table chosen with the owner. Same contract tests as English.

### T6.2 Bangla voice adapter
- **Status:** done (17 Dec; review 1 said CHANGES NEEDED, all findings fixed, checked by the manager with `make check` and a collection run showing only 2 one-word tests spend credits, and only with `--real --paid`; README 107. Not yet heard for real: run `uv run pytest --real --paid -m paid --no-cov` once when the owner says, about 2 words of credits)
- **Needs:** T6.1
- **Do:** a new Bangla voice behind the speech synthesizer port: ElevenLabs through its API (decided 17 Dec, README 104). Not the old local Bangla voice. The key comes from the project's `.env` (`ELEVENLABS_API_KEY`); `reel doctor` names a missing key. Its `[mood]` tags (coffee's `engine.py`, `script.py`) and loudness: coffee found `[softly]` lines about 9 dB quieter (HANDOFF).
- **Owner action before this task:** put `ELEVENLABS_API_KEY=...` in `.env` (the free plan's API is enough to build; a paid plan before posting).
- **Tried and not taken (17 Dec):** OpenAI's voices; clear Bangla, but the owner liked none.
- **Found (17 Dec):** only `eleven_v3` speaks Bangla (`eleven_multilingual_v2` refuses `language_code` `bn`). The owner wants the male voice Rahat (a library voice, id `2jEx4hVYePE2ZcBrZfqj`), which the API refuses on a free plan; the built-in voices (George, Brian) work on the free plan. The voice is an adapter option, so Rahat is a one-line change after an upgrade. **Start with George** (`JBFqnCBsd6RMkjVDRZzb`, a built-in male storyteller voice; the owner said 17 Dec: use whatever the free API allows). **Configurable (owner, 17 Dec):** every voice choice is an adapter option in the profile, none in code: the voice id, a voice per mood (like phonon's `mood_voices`), the model (`eleven_v3`), the language code (`bn`), voice settings (stability and the like) and the audio format. Changing the voice is an edit to `settings.toml` only.
- **Credits (owner, 17 Dec):** never spend ElevenLabs or OpenAI credits without asking. Tests use the fake; the real contract test speaks the shortest possible line, is marked `real`, and runs only when the owner asks.

- **Carried from T2.3:** B34's "a laugh or gasp takes time but shows no words" needs a way to write such a tag in the brief and a voice that performs it; decide both here, then teach the aligner.
- **Built (17 Dec, decision 107):** `adapters/elevenlabs/`, the key read from `.env` by `wiring/secrets.py`, coffee-bd switched to it, no real call made. **B34's laugh and gasp are not part of T6.2** (manager's ruling): the brief has no way to write a sound inside a line, and adding one changes the brief contract, an owner decision. **Still open**, for T6.3 or a later step. Loudness of `[softly]` lines (about 9 dB quieter in coffee) is also not fixed; a note sits in the profile.

### T6.3 Bangla fonts and word timing
- **Status:** done (17 Dec; review 1 said CHANGES NEEDED: a real coffee phrase was timed 0.24 s off, so the aligner now weighs a word by its letters, not its vowel signs; all findings fixed, checked by the manager with `make check`; README 108)
- **Needs:** T6.2
- **Do:** fonts in the coffee theme; word timing with `।` as sentence punctuation; the font warning works on real coffee text.
- **Built:** coffee-bd names the shared Hind Siliguri font, found by the asset lookup, not copied (`tests/test_coffee_fonts.py`); Bangla word timing with `।` and `,` proven on a built WAV (`tests/adapters/pauses/test_pause_bangla.py`), no aligner change; the font check proven on real coffee text with Hind Siliguri (no warning) and Inter (warns).

### T6.4 Gate 6 fixes: a suffix joined the way it is said
- **Status:** done (18 Dec; approved in review round 1, nits only: a comment says "pair" for a three-form entry, no `-এ` row after a final ই; README 109)
- **Needs:** T6.3, the owner's table check (18 Dec: the owner took the manager's advice on all five points; README 109)
- **Do:** in the Bangla text normalizer, a hyphen suffix `-এ`, `-এর`, `-তে` after a number is joined onto the last spoken word the way it is said (README 109): after a consonant sound «-ে» / «-ের», after a vowel «-তে» / «-র». Covers years, plain numbers and percent. Update the rows in `tests/adapters/bangla/examples.toml` (`২০২৮-এ`, `১৯৭১-এর যুদ্ধ`, `১৯৮০-এর দশকে`, `১৯৭১-তে`, `৫০%-এ`) and add rows for a vowel ending and a plain number. A cue on the written word still finds its spoken words (test). Nothing else in the table changes.

### T6.5 A marketing voice for the coffee page, and no unasked faces
- **Status:** done (18 Dec; review 1 said CHANGES NEEDED, nothing blocking; its findings were fixed, and points 7 and 8 (v4, Liam) came after the review: both checked by the manager with `make check`, no second full review, quota plan. Not yet heard: nothing has been spoken with Liam or v4)
- **Needs:** T6.4, the owner's voice choice (18 Dec: Rahat, README 110; then Liam while on the free plan, README 112)
- **Found (18 Dec, manager):** coffee-bd sets no `mood_tags`, so every `Mood` in a brief is ignored. George is a storyteller voice. The style prompt begins "Children's picture book illustration", and no picture question asks about faces, so two children were painted unasked.
- **Do (profile and brief files only, no engine code; points 1 and 6 are changed by 7 and 8):**
  1. `profiles/coffee-bd/settings.toml`: the voice is Rahat (`2jEx4hVYePE2ZcBrZfqj`); George stays in a comment as the free plan's choice. `mood_tags` for each mood the page offers, `nearest_moods` for close ones, `stability = 0.0`. Comments stay true.
  2. `profiles/coffee-bd/prompts/picture-style.md`: no word that asks for children; the painted look stays; say that no people or faces are shown unless the description names them.
  3. `profiles/coffee-bd/prompts/picture-check.md`: one check question that refuses a visible human face. Hands, a back view or a far-away person still pass (L17).
  4. `profiles/coffee-bd/guide.md` (not its verdict table): a lively voice that speaks to the buyer; the moods the page offers, listed; an energetic first line; the template's moods follow it.
  5. `videos/gate5-fresh-beans/brief.md`: only the `Mood` lines, livelier, following the guide.
  6. `docs/setup.md`: the ElevenLabs part tells the truth about coffee-bd's voice and the paid plan.
  7. The model is `eleven_v4` (README 111, added 18 Dec): the profile, and every place that says only v3 speaks Bangla.
  8. The voice in the profile is Liam (`TX3LPaxmHKxFdv7VOQHJ`) for now; Rahat stays in a comment for the paid plan (README 112). Tests and `docs/setup.md` follow.
- **Done when:** a test proves that every mood the guide offers, and every mood in the guide's template, reaches the coffee page's voice with a tag (B33); `reel check` passes on the brief; no paid call was made.
- **Then (the manager, with the owner's yes):** one new `reel make` of `gate5-fresh-beans`, about 700 credits, after the one-word paid test has shown that the free plan allows v4.

### T6.6 A painted picture is kept as soon as it is painted
- **Status:** done (19 Dec; round 2 fixed the manager's finding that a finished job did not notice a deleted picture; review 1 found nothing wrong in the code, and its one docs finding was fixed by the manager. Open idea: options that do not change the picture, such as timeouts, could be left out of the note)
- **Needs:** T3.3b, T7.1a (README 114; the owner said to go on, 19 Dec)
- **Do:** README 114: in the Pictures station, a note beside each painted option, and the reuse of a picture whose note and file still match. One new method on
  the project files port (read a text file of a video's folder, or nothing), with its fake, its local disk adapter and its contract test.
- **Done when:** tests prove: a run stopped in the middle of painting, and one stopped while checking, keep every painted picture on the next run and ask the painter
  only for the missing ones; a changed description, style, or image generator option repaints; a changed checker checks again without painting; a picture file that was
  changed, cut short or deleted is painted again, and so is one whose note is missing or unreadable; main and backup options are never mixed up; an option that could not be painted is asked
  again; supplied images are untouched (B23). The docs that say a rerun pays for or paints every picture again are corrected.

### Owner gate 6
- **Status:** passed 19 Dec by the owner, asked if Liam sounds like marketing, good enough for his page, in
  `videos/gate5-fresh-beans/output/gate5-fresh-beans-2.mp4` (`eleven_v4`, moods): "Yes it looks great". Made in one run of 104 min 49 s after T6.6, no crash. The report flags: no steam in scenes 3 and 11, the label of scene 4 shown 1.8 s
  (least 2.0), and an art review of "not ready" (overall 6, life 5; it only advises). The earlier click at 32.5 s is not flagged any more. A new `reel make` that respeaks costs
  credits: ask first.
- **Before that (18 Dec), not passed:** (1) done, (2) skipped, (3) made and watched; the voice sounds like a podcast, not marketing. T6.5 changed it to Liam on v4 with moods. The two-word paid test passed on 18 Dec: the free plan allows v4 with Liam. The original list (README 104: gate 6 is the owner's): (1) read the number table `tests/adapters/bangla/examples.toml` and mark any spoken form that is wrong; (2) with your OK (it spends about 2 words of ElevenLabs credits), run `uv run pytest --real --paid -m paid --no-cov` and listen; (3) with your OK (a full reel, roughly 700 characters of credits), `reel make videos/gate5-fresh-beans/brief.md` and watch it; check its facts first (two links were taken from search snippets). Before posting: a paid ElevenLabs plan (the free plan's sound is non-commercial).

---

## Step 7: Proof

- **Still open (from T6.2, moved by T6.3):** B34's laugh or gasp (needs a brief way to write it, an owner decision about the brief) and the quieter `[softly]` lines (about 9 dB in coffee).

- **Note for later (T6.1 review):** the English and Bangla text normalizers share about 120 lines of line-reading code (tokens, lone symbols, pronounce, pieces); the adapter-independence contract forbids sharing them. Decide whether a shared helper (for example in the domain) is worth it; the leading `-`/`.` drift was one bug from the copy. The same goes for `_read_pairs` (parsing `"mood = value"` lists), copied in the phonon and ElevenLabs voice adapters.

- **Follow-up (T7.1a review):** the ElevenLabs adapter built its header and read an error's body the way the OpenAI one first did, so it had the same three weak spots: a key with a line break could show in an error, and a connection that dropped or stalled while sending or while an error answer was read was not a temporary error. Closed by T17.5 (26 Dec), which fixed the Ollama, Draw Things and Strata adapters the same way.

### T7.1a Image generator: OpenAI
- **Status:** done (19 Dec; review 1 said CHANGES NEEDED, nothing blocking: four error paths fixed in round 2, and a drop while sending, found by the manager through a shaky test, in round 3; checked by the manager with `make check`, no second full review, quota plan. No real picture asked yet: that waits for gate 7)
- **Needs:** T3.1, T6.2 (README 113; the owner said "complete the project" on 18 Dec while gate 6 waits for his verdict)
- **Do:** a new adapter `src/reelfactory/adapters/openai/` behind the image generator port, and its one registration in the wiring (with the secret `OPENAI_API_KEY`).
  - `POST {url}/v1/images/generations` with `model`, `prompt` (style prompt, then description), `size` ("1088x1920"), `quality`, `output_format` "png", `n` 1. The picture is base64 in `data[0].b64_json`; write its bytes only when they are a PNG.
  - Options: `model` (default `gpt-image-2.6-flare`), `quality` (`low`, `medium`, `high`, `xhigh`, `max`; default `medium`), `width`, `height`, `url`, `tries`, `wait_seconds`, `timeout_seconds`, `ready_timeout_seconds`. Sizes are checked when built: multiples of 16, ratio at most 3:1, no side over 3840, 655,360 to 8,294,400 pixels.
  - Errors as in README 113. The key is never printed, not in an error either. Readiness asks `GET {url}/v1/models/{model}`.
- **Done when:** the port's contract test runs on the fake and on the adapter against a played local server; each error path has a test; a real contract test exists, marked `real` and `paid`, and is skipped by default; the picture's size in the request is the profile's (B10).

### T7.1b Second profile with OpenAI pictures
- **Status:** done (19 Dec; review 1 said CHANGES NEEDED, nothing blocking: docs, profile and one test fixed in round 2, checked by the manager with `make check` and `reel check`; no second full review, quota plan. No change in `src/`. One finding waits for the owner: widen the "ask before spending" rule in `AGENTS.md` to pages with paid pictures)
- **Needs:** T7.1a
- **Do:** a profile `profiles/openai-demo/` (English, phonon voice, the demo page's tools except the pictures) and a small brief `videos/openai-demo/brief.md`: 3 scenes, no Motion, every scene with a Backup. `options = 1`, so a build asks for 3 pictures, 6 at most. `docs/setup.md`, `docs/architecture.md` and `README.md` say how to use it and what it costs.
  - `[waiting] retries = 0` in this profile: the Pictures station records its pictures only when all are done (README 35), so a retry by the manager would pay for every picture again. The docs say that a rerun by hand after a stop in that station pays again too.
- **Done when:** `reel check` passes on the brief; `reel make` runs the whole line in a test with OpenAI played by a local server; `git diff` shows no change in `src/` outside the new adapter and its registration.

### Owner gate 7
- **Status:** passed 19 Dec by the owner, after he was asked to watch `videos/openai-demo/output/openai-demo-1.mp4` ("Yes it pass"). Made on 19 Dec with the owner's yes, in one run: 3 real OpenAI pictures
  at 1088 x 1920 medium, 1 min 24 s, exit 0, nothing flagged. The manager looked at the look sheet: all three pictures show what the brief asks, one
  look, no people. The real price is on the usage page of the owner's OpenAI account. Any further run that paints costs money: ask first.

## Step 8: Molmo checks the pictures (README 115 to 117)

The owner approved the plan on 19 Dec 2026 ("Go ahead for all"). Built on the branch `molmo-checker`, inline, without the three agents.

- **T8.1 Questions and the hook setting:** done. `(good answer: no)`, `If yes to "..."`, `rank_hook`, shorter questions on `painted` and `coffee-bd`.
- **T8.2 Bare edges by code:** done. Cut-off labels needed no new check: the layout already wraps and warns (96, 98).
- **T8.3 Molmo adapter:** done. It passes the vision model contract test on the real model.
- **T8.4 One painted reel with Strata closed:** done (19 Dec, `painted-3` to `painted-5`). The first took 10 min (31 with Strata on 12 Dec); Molmo at 4.5 to 5.3 GB, swap at most 3.6 GB, no crash. Found and fixed: the painted page did not ask about faces, and a tie took the face (README 118). The dripper in `painted-5` floats above its cup: no question asks about that.
- **T8.5 coffee-bd uses Molmo:** switched; `reel doctor` and `reel check` pass. No coffee reel has been built with it. A build costs ElevenLabs credits: ask the owner first.
- **Not done:** the new questions have not been tried with Strata.

## Step 9: Disk space (README 121)

Built inline on the owner's request of 20 Dec 2026, without the three agents.

- **T9.1 `reel clean`:** done (20 Dec). Shows, and with `--delete` deletes, the `work/` folders of finished videos whose last run was before today.

## Step 10: One voice take from the website, cut into lines

**Goal:** a voice the free API refuses (Rahat) can be used without copying, downloading and renaming every line: paste one text on
the ElevenLabs website, download one file, and `reel make` cuts it into the scenes' lines.

The owner asked for this on 21 Dec 2026. Two limits, known before building:

- **A free plan's sound may not be posted,** from the website either. This is for drafts, or for a website voice on a paid plan. With a paid plan, Rahat
  also works through the API with a one-line change (README 110), and this step is not needed for him.
- **How clearly the website pauses between lines is not measured.** T10.1 finds out on one real take before T10.2 is built.

**Found (21 Dec):** swapping a file in `voice/` by hand is not noticed. The Voice station compares what a line was made from, not the sound file
(`application/voice.py`), so the old word timings stay, labels can come at the wrong moment, and a finished video is not built again. T17.1 fixed it (README 138): the record holds the file's fingerprint, and a deleted or swapped file is made again.

### T10.1 The text to paste, and one real take
- **Status:** done, the command (21 Dec, built inline on the branch `website-voice-take`, no separate review; README 122). The owner made the real take the same day: 53.97 s, 11 lines, 0.85 to 1.52 s between lines, at most 0.46 s inside one
- **Needs:** the owner's start (21 Dec)
- **Do:** a command, `reel script <brief>`, that prints one text for the whole reel: each scene's line in brief order, numbers already
  as words (the page's text normalizer), its mood's tag in front, and a clear break between lines. It calls no paid tool and writes nothing.
  - The break is a profile setting, not code. Start with a blank line and `[long pause]`: ElevenLabs documents that tag for `eleven_v3`; whether v4, the page's model, obeys it is not known.
- **Done when:** tests prove that the text has every line once and in order, no digits, the right tags, and that nothing is spoken or written.
- **Owner action, after it is built:** paste the text of `01-bitter-coffee` on the website with Rahat, generate once, and keep the download. It uses website credits.
- **Then the manager decides with the owner:** if the pauses between lines are clearly longer than those inside a line, T10.2 starts. If not, try another break once, else stop here.

### T10.2 Cut the take into lines
- **Status:** done (21 Dec, built inline, no separate review; README 123). The real take is cut into 11 lines with nothing flagged; the owner has not listened to the pieces yet
- **Needs:** T10.1 and its real take
- **Do:** a new choice of voice in the profile that reads one supplied file, `videos/<id>/input/voice.mp3` (or `.wav`), instead of calling a voice tool.
  1. Turn the file into the 16-bit mono WAV the aligner needs (ffmpeg).
  2. Find the pauses and choose the cuts, one fewer than there are lines: long pauses, in order, that give every line a length that fits its text.
  3. Write `voice/scene-N.wav` for each scene. Word timing and everything after it stay as they are.
  4. No good set of cuts (a line missing, said twice, or two run together): stop before rendering, and say which lines do not fit and to make a new take. Never guess.
  5. The take's fingerprint and the text of all lines count in "made from": a new take, or a changed line, is noticed. A changed line needs a new take, and the message says so.
- **Settled (21 Dec):** neither was needed. A separate station cuts the take, so the voice port did not change, and ffmpeg finds the pauses, so nothing is shared with the aligner. Only one file name, `input/voice.mp3`, is looked for. The question was: the speech synthesizer port speaks one line at a time, but cutting needs all lines at once. Proposal: the port gets
  all lines in one call, and the other voices loop over them; the contract tests change with it. Adapters may not import each other, so the pause finding it shares
  with the aligner needs one home that breaks no layer rule.
- **Not part of it:** driving the website, a separate file for one bad line, or falling back to another voice.
- **Done when:** tests on built sound files prove: the right number of lines at the right places; a long pause inside a line is not taken for a
  cut; a missing line and two joined lines each stop with a clear message; a replaced take is cut again. The real take from T10.1 is cut
  correctly, checked by the owner by listening once. No paid call is made.
- **Docs with it:** a README decision, `docs/architecture.md`, `docs/setup.md`, `docs/behaviour.md` (the "Recording lines by hand" row leaves "Not taken"), and the commands list in `AGENTS.md`.

### Owner gate 10
- **Status:** passed (26 Dec, the owner said yes). `01-bitter-coffee` was built from its take on 21 Dec with nothing flagged, and later reels are made the same way.
- One reel made from a single website take: every line is whole, nothing is cut off, and the labels follow the voice.

## Step 11: Real video for one or two scenes (README 124)

Built inline on the owner's request of 21 Dec 2026, without the three agents.

- **T11.1 Wan films a moving scene from words, in the brief's style:** code and tests done (21 Dec). Two photo-style test shots (boiling kettle, dripping
  coffee) moved for real; about 22 minutes each. Real builds: `painted-6` (gouache) failed the look, so that demo lost its Motion line;
  `style-clay-2` fits, with faint steam. `style-flat-lantern-3` fits fairly once the style's `motion` named calm colours; its leaves stay a little lime.
- **T11.2 Wan removed (README 125):** done (22 Dec), inline on the owner's request. Briefs with a Motion line fail `reel check` until it is taken out.

## Step 12: coffee-bd in production (README 126)

Built inline on the owner's request of 22 Dec 2026, without the three agents.

- **T12.1 The move:** done (22 Dec). `flat-lantern` is the page's default; plan, briefs and research are in `profiles/coffee-bd/marketing/`; the old finished reels are in `archive/coffee-reels/`.
- **T12.2 Pilot `11-hill-coffee`:** done (22 Dec). Built from the owner's voice take, `11-hill-coffee-1.mp4`.
- **Owner gate 12:** passed (26 Dec, the owner said yes). The verdict on the pilot, 22 Dec: "Great liked it." The next briefs were written after it.

## Step 13: Camera moves with a meaning

**Goal:** a reel's camera can also pull back, pan, tilt and rise, and each move says something about its line.

Discussed with the owner on 23 Dec 2026, who asked for the tasks to be written down. **The owner said start on 23 Dec 2026**; branch `step-13-camera-moves`, commits after each task (owner: yes).

**Why:** the engine knows one move, a slow zoom towards the middle of the picture. Every scene without a `Camera: still` gets the same one.

**Agreed with the owner:** 3 or 4 special moves in a reel, at most one of them a crane. Every other scene pushes in or is still. (Changed on 26 Dec to 1 to 4, README 137.)

**Limits, known before building:**

- **A painting is flat.** The camera slides over it; near and far things do not move apart, as they do in a real crane shot. Cutting pictures into layers is
  not part of this step: the owner called bent paintings "useless" (`marketing/taste.md`).
- **A slide needs spare picture.** Our pictures have the shape of the screen, so a slide zooms in first. At zoom 1.2 there are 216 pixels to slide
  sideways and 384 up or down (frame 1080 x 1920), so tilts look stronger than pans. Wider paintings are not part of this step.

**When to use each move** (T13.3 puts this table in the coffee-bd guide):

| `Camera` | Use it when the line | Example |
|---|---|---|
| `slow push in` (have it) | says "look closer", or holds a secret or a feeling | one bean, a worried face |
| `pull back` | surprises by how big or how lonely something is | one cup, then the whole empty table |
| `pan left`, `pan right` | tells of a journey, a row, or before and after | a ship crossing, a line of baskets |
| `tilt up` | is about height, growth, pride or hope | from the roots to the top of the coffee tree |
| `tilt down` | is about falling or pouring, or finds the cause | from the steam down to the cup |
| `crane` (rises while pulling back) | opens a place, or ends a story | the hill garden at dawn |
| `still` (have it) | is short, or is the follow call | the lantern |

### T13.1 A move can slide as well as zoom
- **Status:** done (23 Dec). Approved in the second review round. Moves ease with a soft start and stop (3p² − 2p³). Note for T13.4: the soft start moves less in the first second, so a soft painting that opens with a slide may come close to `hook_motion` (min 0.08); tune the profile there, not the engine.
- **Needs:** the owner's start (given 23 Dec)
- **Do:**
  1. `CameraMove` (`domain/timeline.py`) also says where the camera looks at the start and at the end: across and down, each from 0 (left or top edge of
     the picture) to 1 (right or bottom edge), 0.5 being the middle. Left out, both stay 0.5, so every profile's settings load unchanged. The place is a
     share of the spare picture, so no value can show an empty edge.
  2. The move itself answers "does it move?" (zoom or place changes). Today four files compare the two zooms themselves and would call a pan still:
     `CameraSettings.still_move_name`, `_moving_until` (`check.py`), `_scene_is_moving` (`checks.py`) and `_moving_camera_problems` (`validate.py`). All four ask the move instead.
  3. The renderer (`adapters/pillow/pictures.py`) cuts out the part the camera looks at, still with one resize from the original picture.
  4. Every move starts and stops softly, the push in too. Today it runs at one speed and stops suddenly.
  5. `profiles/coffee-bd/settings.toml` gets the six new moves. First values, to be tuned by eye in T13.4:

     | Move | Zoom | Looks from, to | Seconds |
     |---|---|---|---|
     | pull back | 1.2 to 1.05 | middle | 4 |
     | pan right, pan left | 1.2 | across 0.1 to 0.9, and the reverse | 4 |
     | tilt up, tilt down | 1.2 | down 0.85 to 0.15, and the reverse | 4 |
     | crane | 1.25 to 1.05 | down 0.9 to 0.3 | 5 |

- **Watch out:** the timeline and "made from" hold the whole move, so an old reel's video may be built again on its next `reel make`. That is right
  (its push in changed), but its pictures and voice must not be made again. A scene shorter than its move is cut to the next scene in mid-move, as now.
- **Done when:** tests prove:
  - pan right shows a part further right at its end than at its start, and the same for each other direction;
  - no move shows an empty edge at any moment, also with a picture wider or taller than the frame;
  - the first and last steps of a move are smaller than its middle ones, and after `seconds` the picture holds still;
  - a move without places looks at the middle, as before;
  - a pan is not reported as "nothing changes" or as a frozen picture, and a moving scene may not name one (B43);
  - the hook check (B54) does not flag a first scene that pans or tilts.

  `make check` passes.

### T13.2 `reel check` keeps the moves few and calm
- **Status:** done (23 Dec). Approved in the second review round. Checks `special_moves_per_video`, `cranes_per_video`, `opposite_moves_in_a_row`; their move names are refused at profile load when they are not moves of `[camera]`. All 50 coffee-bd briefs give the same `reel check` output as before.
- **Needs:** T13.1
- **Do:** warnings, not errors, each with its numbers and move names in the profile. They need only the brief, so they show in `reel check`, before the voice take.
  1. More than 4 special moves in a reel. Fewer than 3 is no warning: a reel may be calm.
  2. More than one crane.
  3. Two scenes in a row with opposite moves: `pan left` and `pan right`, or `tilt up` and `tilt down`.
  - Which moves are special, which one is the crane and which are opposites is written in the profile. The engine knows no move by name.
  - `camera_moves_per_video` (at most 10) stays. It now counts every scene that moves, slides too.
- **Done when:** tests prove each warning on a brief that breaks the rule and silence on one that keeps it; the check is off in a profile that does not name it; all
  existing coffee-bd briefs still pass `reel check` with no new warning. `make check` passes.

### T13.3 The rules for writers, and the documents
- **Status:** done (23 Dec). Approved in the second review round; README 128. Two writing rules the builder added ("use tilts sparingly", "open with a push in") were taken out: the owner did not agree them. Small follow-up, optional: `test_the_guide_names_every_camera_move_in_the_settings` should read the profile through `load_profile` like its neighbours, and check both ways.
- **Needs:** T13.2
- **Do:**
  1. `profiles/coffee-bd/guide.md`: the table above, the new names in the `Camera` row, the limits table, and these rules:
     - The line decides the move. If you cannot say why the camera goes that way, leave `Camera` out.
     - One move in a scene. The important thing stays in view the whole time, away from the title and the labels.
     - The Picture text must suit the move: for `tilt up`, something worth seeing at the bottom and at the top; for a pan, at the left and at the right.
     - The last scene, the follow call, stays still.
  2. `lessons.md` (L14) and `docs/behaviour.md` (B52 and the limits rows), with the new checks.
  3. A new decision in `README.md` (the next free number, 128 when this was written), `docs/architecture.md` and `docs/brief-format.md`.
  4. The `coffee-director` agent, if its file names the camera moves.
- **Done when:** the documents and the settings name the same moves and numbers. `make check` passes.

### T13.4 One finished reel with the new moves, beside the old one
- **Status:** done (23 Dec). `videos/07-camera-test/output/07-camera-test-1.mp4` beside the old `07-coffee-height-myth-1.mp4`; no paid call, 2 min 58 s. Moves: 3 tilt up, 4 pan right, 6 tilt down, 11 crane; 10 pushes in (its `still` taken out), 12 still. The opening pushes in, so the slow first second was not tried on a slide. Open for gate 13: (a) `camera_moves_per_video` warns 11 over 10, because every scene but the follow call now moves (its comment still names the filmed scenes of README 124); (b) the art review says the pan in scene 4 cuts the row of shoes and the cup at the frame's edge.
- **Needs:** T13.3
- **Do:** a separate video, `videos/07-camera-test/`, from `07-coffee-height-myth`: its `input/` folder (pictures and `voice.mp3`) and its brief, with only the `id` and the
  `Camera` lines changed, 3 or 4 of them special moves. Not one spoken word changes, so the voice take fits. The original 07 is not touched.
  - Its pictures were painted without a camera in mind. Look at each one first and give a slide only to a picture that has something to show along the way.
  - Its pictures and voice are supplied files, so it needs no paid call.
- **Done when:** `reel check` and `reel make` pass, and the owner has both files to compare.

### Owner gate 13
- **Status:** passed (23 Dec). The owner: "Camera test 1 looks better" (a yes, `marketing/taste.md`). Verdict added to `guide.md` and `taste.md`. The two open points of T13.4 are taken as the manager's recommendations (medium decisions): T13.5.
- The owner watches the old and the new 07 and says whether the moves are slow enough, mean something, and make the reel better.
- **If yes:** add the verdict to `guide.md` and `marketing/taste.md`, then choose moves for the waiting briefs (08, 09, 12 to 21, 23 to 50), scene by scene. Only `Camera` lines
  change, and `Picture` text where the move needs it; spoken lines stay, so voice takes stay good.
- **If no:** tune the values in the profile once and show it again, or keep only the moves the owner liked.

### T13.5 After gate 13: the moving-scene limit, and a pan's row
- **Status:** done (23 Dec), approved in one round; README 129.
- **Needs:** owner gate 13 (passed). The owner gave no answer on the two points of T13.4, so the manager's recommendations are taken (medium decisions).
- **Do:**
  1. coffee-bd's `camera_moves_per_video` goes from 10 to 11: a reel of 12 scenes moves in every scene but the follow call. The 10 was 12 scenes less
     the 2 filmed ones (README 124), and filmed scenes are gone (125). Its comment in `settings.toml`, the guide's row, L14, the limits row of
     `docs/behaviour.md` and the lessons-map test change with it.
  2. The guide's "What a move cannot do" gets one row: a pan only fits a row narrower than the picture; a row as wide as the picture is cut at the
     frame's edge (07-camera-test, scene 4).
  3. README 129 records both. The small follow-up of T13.3: the guide-names test reads the profile through `load_profile`, and checks both ways.
- **Done when:** the documents, the settings and the lessons-map test say 11; `make check` passes.

### T13.6 Moves for the waiting briefs
- **Status:** done (23 Dec). 40 briefs; each passes `reel check`, and its diff against `archive/briefs-before-camera-moves/` shows only Camera, Picture and Backup lines. Special moves per brief: 4 in 08, 18, 19, 33; 3 in 09, 12, 13, 15, 16, 17, 20, 21, 23, 25, 28, 35, 40, 41, 42, 46, 50; 2 in 14, 24, 26, 29, 30, 31, 34, 36, 37, 38, 39, 43, 44, 45, 47, 49; 1 in 27, 32, 48. Batch c's review confirmed batch b's fixes; its four small fixes and one more drop (27 s11, a side-by-side pan) are in.
- **Needs:** T13.5
- **Do:** give each waiting coffee-bd brief 3 or 4 special moves, by the guide's "Camera moves" section, scene by scene. Only `Camera` lines change, and
  `Picture` text where a slide needs something at both ends; spoken lines, moods, labels and titles stay, so voice takes stay good. `08-how-instant-is-made`
  is already painted and voiced: there only `Camera` lines change, and a slide only where its painted picture has something along the way.
  The briefs are not tracked by git (README 120), so a copy of each was kept before it was changed: `archive/briefs-before-camera-moves/` (ignored by git).
  - T13.6a: 08, 09, 12 to 21. T13.6b: 23 to 36. T13.6c: 37 to 50.
  - **T13.6a done (23 Dec):** 12 briefs, 3 or 4 special moves each. The review's fixes are in (its second look is folded into T13.6b's review).
    Lessons for the next batches, the manager's calls from the owner's taste (not guide rules, the owner did not agree them as rules): no special move in
    scenes 1 and 2 ("First two scene does not need the zoom at all"); at most two special moves back to back; no `Must show` subject in the top fifth,
    where the label sits; a pan's row "big, about two thirds of the width, ending well inside both edges", never "only the middle".
  - **T13.6b review (23 Dec):** most pans compared two things side by side, with the Picture rewritten into a small pair only to feed the pan;
    they were dropped. Added lessons: at most 1 pan per reel, never for a side-by-side comparison; never rewrite a Picture only to feed a move; a
    pull back is for a big number or a lonely thing; a reel may keep 2 special moves when no third has a reason in its line. Batch b now: 1 pan at most per reel; 2 special moves in 14, 24, 27, 29, 30, 31, 34, 36, and 1 in 32. **Question for the
    owner:** the guide says "3 or 4"; the reviewer recommends "2 to 4", so no move is invented. **Answered (26 Dec):** 1 to 4, only with a reason in the line (README 137).
- **Done when:** every changed brief passes `reel check` with no camera warning, and a `diff` shows only `Camera`, `Picture` and `Backup` lines changed (a `Backup` changes with its `Picture`, so the simpler picture suits the move too).

## Step 14: A travelling picture (README 131)

### T14.1 A Traveller and its Stops
- **Status:** done (24 Dec). The owner, of `videos/coffeehouse-map-test` (scene 2): "That moving cup is much better". Verdict added to `guide.md` and `taste.md`.
- **Needs:** the owner's yes: "yes, add the travelling cup and rebuild scene 2" (24 Dec). It replaces the real-geography map the owner refused (README 130).
- **Do:** the brief's `Traveller` and `Stop` fields, the profile's `[journey]` table, the path in the domain, the drawing in the Pillow renderer, the errors in Validate.
- **Done when:** `make check` passes and the owner has judged scene 2. **If yes:** take "on trial" out of the guide. **If no:** take the fields, the table and the code out again.

### T14.2 Effects and a few sounds (README 132)
- **Status:** built (24 Dec). The owner of `videos/coffeehouse-effects-test`: "I liked the improvement"; the effects stay (T14.3). In it: cup travels (2), steam and pouring (3), page (4), cups land (7),
  lamps light the hall (8), rain (9).
- **Needs:** the owner's "Yes exactly" (24 Dec) to three effects and one test video, and "just few common" sounds.
- **Done when:** `make check` passes and the owner has judged each effect. Keep the ones liked, take "on trial" out of the guide for them, and take the others out again.

### T14.3 Effects in the normal way of working (README 133)
- **Status:** built and tested (24 Dec) on `videos/16-effects-test`, a copy of `16-coffee-without-machine`: `coffee-director` planned and placed two effects (steam in 5, a cup in 11),
  the first build took 10 min, the second 3 min and painted nothing. Its notes are in the guide. The owner of build 2: "I liked it."
- **Needs:** the owner's "Sure" (24 Dec).
- **Do:** an effect may be planned without places; the skill and `coffee-director` place it after the first build.
- **Done when:** `make check` passes, and one real reel went through it: planned, painted, placed by `coffee-director`, built again, its frames looked at, and judged by the owner.

## Step 15: A scene that changes in steps (README 134)

The owner, 25 Dec, of a test outside the repo (three or four held pictures of one scene, one thing changed in each): "That much better and realistic to produce."
His rules: "Do not overuse. this is the rule", and "If its a changing rule. Then no camera movement". A pouch that floated all the time was refused: "Unnecessary movement."

### T15.1 Two unknowns, tried first
- **Status:** done (25 Dec).
- **Needs:** the owner's "Sure go ahead" to the plan (25 Dec).
- **Do:** paint changes forward from a scene's first picture with short descriptions; see if Molmo tells good changes from failed ones; find the numbers of the plain code check.
- **Done when:** this task says what works, with the numbers.
- **Result:** eight changes painted forward. A filling mug (2), falling leaves (2) and grounds in a thick layer (1) came out right; a "thin layer" (1) and opening buds (2) came out almost
  unchanged. Share of the picture that changed: failed ones 0 to 0.006 (5 pictures), good ones 0.015 to 0.234 (8 pictures), so the limit is 0.01. Nothing went over 0.24, so the upper limit of 0.6 is
  a guess. Molmo, asked `Is this true of the picture: "..."?` of 7 changes, each before and after: 13 of 14 right; its one mistake was an unchanged picture, which the code check refuses. Both checks stay.

### T15.2 The `Change` line
- **Status:** done (25 Dec).
- **Do:** the field in the brief, its errors in Validate, the checks `scenes_with_changes` (at most 2), `changing_scenes_in_a_row` (1), `changes_per_scene` (2) and `change_picture_seconds` (at least 1).
- **Done when:** `reel check` says what is wrong with a bad `Change`, and `make check` passes.

### T15.3 The picture changer
- **Status:** done (25 Dec).
- **Do:** the port, the Draw Things adapter (it keeps everything but the changed part from the first picture), the fake, every page's `prompts/picture-change.md`, contract tests. The painter and the changer
  share one request (`painting.py`).
- **Done when:** the contract tests pass on the fake, and with `--real` on Draw Things.

### T15.4 The Changes station, the timeline and the renderer
- **Status:** done (25 Dec).
- **Do:** a station of its own after Pictures, so Pictures keeps its one job: paint every change, check them all, keep the first that passes, else the closest, flagged. The scene cuts to each picture on its word and
  the camera holds still. The notes that keep a finished picture moved to `kept_pictures.py`, for both stations.
- **Done when:** `make check` passes.

### T15.5 The documents, the guide, the skill and `coffee-director`
- **Status:** done (25 Dec).

### Owner gate 15
- **Status:** passed (25 Dec). The owner, asked if it stays: "yes". Then the owner built `14-dark-roast-caffeine` with one changing scene: "Looks good for me. A simple improvement is better." Verdicts added to `guide.md` and `taste.md`.
- `videos/16-changes-test`, a copy of reel 16 with its own voice take and 2 changing scenes: 3 (the grounds sink, 3 pictures) and 5 (the pot boils, 2 pictures). Build 1 (11 min) had "the pot is full of clear water", refused three times by both checks because it could not be seen; the brief dropped it. Build 2 (4.5 min) painted only the reworded pictures and has no flag on a change. **If yes:** the feature stays; take "on trial" out of the guide. **If no:** take it out again.

## Step 16: A reminder for a calm reel (README 135)

### T16.1 The check `no_effect_change_or_sound`
- **Status:** done (25 Dec).
- **Needs:** the owner's "one gentle reminder is fine, go ahead" (25 Dec).
- **Do:** one warning for the whole reel when it has no effect, traveller, change, motion or sound; on for coffee-bd; the guide, the skill and `coffee-director` say that "no" is a fine answer.
- **Done when:** `make check` passes, and `reel check` reminds on a calm brief and is silent on one with a sound.

## Step 17: The engine runs unattended

**Goal:** `reel make` can run unattended, says what it is doing, never fills the disk, and never gets stuck on a missing file.

It comes from a full review of the project (26 Dec 2026). The owner's answers the same day:
1. Built by the manager, the builder and the reviewer, one commit per task.
2. A finished build **keeps** its `work/` folder: decision 121 stands, only `reel clean --delete` deletes. T17.2 only checks the free space.
3. `reel make <brief> --pictures-only` is the name and form.
4. T17.1 to T17.5 only. Then the owner uses it for a few reels. The rest of the review is under "Not in this step".

**Rules for every task here:**
- No money and no heavy tools: never `reel make` on a real page, never `--paid`. Fakes, or the `sample` page copied outside the repository.
- No adapter option in a live profile changes, not even a time out: it would repaint every picture.
- No old reel is built again by accident. A new key in a "made from" makes every built reel out of date, so an old record without the key stays good.
  A test proves it: a job saved before the change, run again, makes nothing.
- `videos/` is not touched, except by tests on copies.
- Each task has a test that failed before.

### T17.1 A missing voice file does not block a video
- **Status:** done (26 Dec). One review: the code approved, one line of the setup guide corrected. A `sample` job built by the old engine reran and made nothing.
- **Problem (reproduced):** delete one file in `voice/` and run `reel make` again: it stops with "'voice/scene-1.wav' is gone", exit 3, every time. `docs/setup.md` says
  `voice/` is safe to delete. A file swapped by hand is not noticed either (Step 10, "Found"). Both voice stations compare only what a line was made from, never the file.
- **Do:** in `application/voice.py` and `application/voice_take.py` a line is done only when its file exists and, if its record holds a fingerprint, the file still matches.
  - A new record holds the fingerprint of its sound file, as the Pictures station does (`file.<result>` in "made from").
  - An old record has no fingerprint: it is accepted when the file exists, and is not rewritten, so nothing after it is made again.
- **Done when:** for both stations: a deleted file is made again; a swapped file is noticed and made again; an old job with its files in place makes nothing, in the
  Voice station and in Render; an old job with one file deleted is built again. README 138, `docs/setup.md` section 6, `docs/behaviour.md` (B31, B90).

### T17.2 Enough disk space, or a clear stop
- **Status:** done (26 Dec). One review: the message now gives the disk's free space and this video's own old `work/` folder as two numbers.
- **Needs:** T17.1
- **Problem (measured):** one reel leaves 7.6 to 8.8 GB of frames in `work/`. Nothing checks the free space, and on a full disk even writing `error.log` can fail and hide the first error.
- **Do:**
  - Before Render draws anything, the preview too, compare the free space with what the frames can need: frames x width x height x 3 bytes. The old frames of this video are
    deleted before the new ones are drawn, so its `work/` folder counts as free. Nothing is asked when nothing is drawn.
  - The free space is one more question of the project files port. Too little is its own small error kind: the manager says how much is needed and how much is free, names
    `uv run reel clean --delete` and what it frees (finished videos whose last run was before today), notifies, exits 3. Pictures and voice are kept, so a rerun is quick.
  - When `error.log` cannot be written, the first error is still shown, with a line that the log could not be written.
- **Not here:** a finished build does not delete `work/` (the owner's answer 2).
- **Done when:** too little space stops before the first drawing, with the pictures and voice saved in the job; a rebuild that fits only because its own old frames go is allowed; a log that cannot be written
  does not hide the error. README 139, `docs/architecture.md` (ports, errors), `docs/setup.md`, a new row in `docs/behaviour.md`.

### T17.3 Say what is happening
- **Status:** done (26 Dec). One review: the code approved, the tests for local time and backup pictures made firmer.
- **Needs:** T17.2
- **Problem:** `reel make` prints nothing until it ends, often 20 to 45 minutes later. Waiting for a usage limit, up to 6 hours, is silent too, so it looks like a hang.
- **Do:**
  - One new port with one method, "say one short line": a terminal adapter that puts the time (this Mac's own) in front and writes to standard error, and a fake. It is not a tool of the profile: the wiring fixes it.
    Not Python's logging, and not the notifier, whose block is for endings.
  - A line when a station starts and when it ends (the pipeline says it, so a station needs only a name); when each picture or change is painted or kept ("picture 4 of 12"); when a round of
    checking starts; and when the manager waits: why, and until when.
  - The time is at the top of `error.log`. Times the human reads are this Mac's own time, not UTC.
- **Done when:** a test reads the lines of a whole run on the fakes, and of a run that waits; the normal output is unchanged. README 140, `docs/architecture.md` (ports), a new row in `docs/behaviour.md`.

### T17.4 Paint before the voice take exists
- **Status:** done (26 Dec). One review: the code approved; a test of the real workflow added (paint, write the places, add a sound, a camera move and the take, build).
- **Needs:** T17.3
- **Problem:** `reel make` stops at once when `input/voice.mp3` is missing (decision 123), so pictures cannot be painted overnight. On 26 Dec, 25 briefs waited for a take, and 20 of them need the finished
  painting before an effect can be placed (`effects_without_places`).
- **Do:**
  - `reel make <brief> --pictures-only` runs Validate, Pictures and Changes, saves the job and stops. It asks only the tools of those stations, and the notifier, if they are ready.
  - It writes no report and no video. Its last lines say where the pictures are and what comes next: the effects that need places, the voice take when the page uses one and it is not there, then `reel make`.
  - Exit codes as for a full run, but only this run's warnings and the flags of the stations that ran count: flags left by an older build's Check or Review do not.
  - The normal `reel make` afterwards paints nothing and checks no picture again.
  - One brief per run stays. `docs/setup.md` shows a shell loop for several in one night.
  - Decision 133's two builds become: paint, place the effects, build once. The coffee-bd `guide.md`, the skill `reelfactory-write-brief` and the agent `coffee-director` say so.
  - On a page with paid pictures it spends money: the "ask first" rule in `AGENTS.md` names it.
- **Done when:** on the fakes: it works without a take and without the finisher; the full run afterwards paints nothing; a missing painter still stops it before any work. README 141, `docs/architecture.md` section 11,
  a new row in `docs/behaviour.md`.

### T17.5 A lost connection does not stop a run
- **Status:** done (26 Dec). One review: an answer that is not HTTP is now "not ready" in Ollama and ElevenLabs too; the review of the whole step found no contradiction.
- **Needs:** T17.4
- **Problem:** when a connection drops while a request is being sent, Python wraps the error, and the adapter says the tool "is not running", so the run stops instead of waiting. A stall while an error answer is
  read escapes as an unknown error. Only the OpenAI adapter handles both (`_send`, `_exchange`, `_is_a_dropped_connection`).
- **Do:** fix four adapters in place, OpenAI's way, with its tests: Ollama (`server.py`), Draw Things (`painting.py`: a drop or a stall counts as "gave nothing"), ElevenLabs, Strata (an answer cut off in the middle is a drop too, not "does not speak HTTP").
  - A refused connection still means "not running".
  - ElevenLabs also gets OpenAI's check of the key: today a key with a line break is shown in the error.
  - No shared HTTP helper: adapters may not import each other, and four small fixes are simpler than a new layer.
- **Done when:** for each adapter, a test with a local server that drops the connection while the request is sent, and one that stalls in the middle of an error answer. The follow-up note of T7.1a at the top of Step 7 is closed.

### T17.6 A local voice speaks while the take is missing
- **Status:** done (26 Dec), built in the main session at the owner's word, with no separate review.
- **Needs:** T17.5
- **Problem:** without `input/voice.mp3` no draft could be built, and the page's own voice was ElevenLabs' API, which costs credits.
- **Do:** `[voice_take] when_missing = "stop" | "speak"` (README 143, B113), an adapter for the owner's local voice (`adapters/indicf5/`), and coffee-bd set to both.
- **Done when:** a take that is there always wins; without one the run warns and speaks; a page that does not ask for it stops as before; no finished video is cut again.

### Owner gate 17
- **Status:** open, ready for the owner. The owner paints one waiting brief with `--pictures-only`, adds the voice take later, and builds it.

### Not in this step
From the same review; the owner decides after using the above for a few reels.
- Keep each API voice line as soon as it is spoken: without a voice take, a stop on line 3 speaks, and pays for, lines 1 and 2 again. Do this before going back to the API.
- A deleted folder in `clips/` is not noticed and stops the next run, as `voice/` did (T17.1 review). No page makes clips today; fix it with the next motion tool.
- A name that cannot be found (Wi-Fi gone in the middle of a run) still stops the run as "cannot be reached". It matters only for a page that uses a web API (T17.5 review).
- Two runs on one video: the second deletes the first one's frames. A lock on a file in the video's folder.
- Small helps: a "next" line in `reel status`, `videos/<id>` as the argument, the review's reference video asked for before any work.
- Engine changes old jobs do not notice: a renderer version, and a test that a default model never changes in code.

---

## Step 18: ComfyUI as a second painter

- **Status:** built 26 Dec 2026 on branch `step-18-comfyui-painter`; owner gate 18 passed 27 Dec; merged into `main` 27 Dec, not pushed. The owner said yes, with builder and reviewer agents, one commit per task.

**Goal:** a page chooses its painter in `settings.toml`: Draw Things or ComfyUI. Both stay in the engine, and nothing else in it knows which one is used.

The owner, 26 Dec, of the same scenes painted by both, side by side: "The right one is winner" (ComfyUI). Then: "It should be a configuration change", and "someone may use DT and Someone may use ComfyUI".

What a page writes. With Comfy Desktop installed in its usual place, the two `use` lines are enough:

```toml
[pictures]
when_painter_changes = "keep"        # finished pictures stay; "repaint" (the default) is as today

[adapters.image_generator]
use = "comfyui"                      # or "drawthings"

[adapters.picture_changer]
use = "comfyui"                      # or "drawthings": chosen apart from the painter
```

**Measured on this Mac (M6, 16 GB), 896x1600, FLUX 3 Klein, 16 steps:** a picture 131 s (Draw Things about 76 s), a change 72 to 73 s with 4 steps. Highest locked memory 9.6 GB for a picture and
12.4 GB for a change, with Draw Things open. The working test scripts are in `~/ComfyUI-Shared/output/flux-klein-test/`: `paint.py`, `change.py`, `make_clip.py` (the HTTP helpers). Read them for the
requests that work; do not copy their style.

**Decided in this plan:**
1. **The engine starts and stops ComfyUI itself,** on a free port, only for this Mac (127.0.0.1), offline and without its paid nodes. Nobody opens an app, and an open Comfy Desktop is not disturbed.
2. **It stops before the checker starts.** ComfyUI and Molmo together may not fit in 16 GB. Today a tool is released only when its whole station is done, and the Pictures station paints and checks inside one run.
3. **No fallback:** when ComfyUI is not ready, the run stops with a clear message (README 13). It never paints with the other tool in secret.
4. **The workflow is code in the adapter, its numbers are options.** It fits FLUX 3 Klein as a `.gguf` file. Another family of models needs its own workflow, so that is a later decision.
5. **No new Python dependency in the engine:** ComfyUI runs in its own Python, as IndicF5 does (README 143).

**Rules for every task here:** those of Step 17 ("Rules for every task here"), and:
- The builder and the reviewer never start the real ComfyUI, never paint, and never run `reel make` on a real page. The played program (T18.3) stands in for it. The main session runs the one small `real` test at the end of T18.4 and T18.5, only when no `reel make` is running.
- Tests use no real waiting: `sleep` is given to the adapter, as in Draw Things.
- One review per task, and a second only for a blocking or should-fix finding.
- The next free numbers: README decision 144, behaviour B114. A task says which ones it writes.

**Order:** T18.1 → T18.2 → T18.3 → T18.4 → T18.5 → T18.6 → T18.7 → owner gate 18.

### T18.1 The two picture helpers move to a shared place
- **Status:** done (26 Dec). One review: one wrong behaviour number in a test's note, corrected.
- **Needs:** none
- **Problem:** cutting a blank edge (`trim_blank_edges`) and keeping only the changed part (`only_the_changed_part`) live in `adapters/drawthings/`. ComfyUI needs both, and adapters may not import each other. A copy would drift: the numbers in them were tuned on real paintings.
- **Do:**
  - New package `src/reelfactory/pixels/` with `__init__.py` (one docstring: small picture helpers that more than one adapter needs; it knows nothing of the project), `trim.py` and `changed_part.py`. Move them with `git mv`: no number and no behaviour changes.
  - `adapters/drawthings/image_generator.py` and `picture_changer.py` import them from there.
  - Tests: move `test_drawthings_trim.py` to `tests/pixels/test_trim.py`. Take the two tests of `only_the_changed_part` out of `test_drawthings_picture_changer.py` into `tests/pixels/test_changed_part.py`, with the drawing helpers they need. The other tests of that file stay.
  - `pyproject.toml`, only these changes: a new contract "The picture helpers import nothing else from the project" (source `reelfactory.pixels`; forbidden: domain, ports, application, adapters, wiring, cli); a new contract "Only adapters use the picture helpers" (source: domain, ports, application, wiring, cli; forbidden `reelfactory.pixels`; if the indirect path wiring → adapters → pixels makes it fail, use `allow_indirect_imports = true`); and `"reelfactory.pixels.** -> PIL"` in the list of "Only the pixel adapters import Pillow". No existing contract is weakened.
  - Docs: README decision 144 (what moved and why; it adds to 71, 72 and 134), a short "adds to" note at 72, the Pillow line in `AGENTS.md` ("Code"), and the layers in `docs/architecture.md` section 4.
- **Out of scope:** anything of ComfyUI; the HTTP code of Draw Things.
- **Done when:** the moved tests pass with only their import lines changed; `git diff -M` shows the two files as moves; a deliberate import of `reelfactory.domain` in `pixels/` makes `make layers` fail (try it, then take it out, and say so in the report); `make check` passes.

### T18.2 The painter lets go before the checker starts
- **Status:** done (26 Dec). One review: a test for the order in later rounds was missing in the Changes station, added and shown to catch a wrong order.
- **Needs:** T18.1
- **Problem:** B24 says the painter and the checker are never loaded together. That holds only for a tool that unloads itself: the Pictures and Changes stations release nothing between painting and checking. A ComfyUI that stays open would hold its model while Molmo loads.
- **Do:**
  - In `application/pictures.py` (`_paint_and_check_in_rounds`) and `application/changes.py` (the method of the same name): after the painting of a round and before its first check, call `release()` of the painter (the changer). Only when there is something to check. A later round uses the same tool again, so `release` must allow that.
  - Say so in the contract: the docstring of `Tool.release` in `ports/tool.py` ("the tool may be used again afterwards; it then loads again"), and `application/station.py` ("the pipeline releases each tool after its station; a station that paints and checks also releases its painter before each round of checks"). The pipeline's own release stays.
  - `tests/contracts/test_tool.py`: a tool is still ready after `release`.
  - Existing tests that count releases change only in their numbers and names: `test_pictures.py` ("...releases_none"), `test_pipeline.py` (`test_b97_each_tool_is_released_right_after_its_station_and_not_before`). Keep what they prove: no tool is released in the middle of its own work, and each is released after its station, also when it raised.
  - Docs: README decision 145 (adds to B24 and B97), the rows B24 and B97 in `docs/behaviour.md`, and section 5 of `docs/architecture.md` where it says who releases.
- **Out of scope:** releasing the vision model between rounds. Molmo unloads itself after 15 seconds, and Strata's release can wait for minutes (README 102).
- **Done when:** with fakes, in both stations: the order is paints, release, checks, in every round (B24); nothing to check means no release by the station; a second round paints after the release; Draw Things and OpenAI behave as before, because their `release` does nothing; `make check` passes.

### T18.3 The ComfyUI program: start it, use it, stop it
- **Status:** done (26 Dec). One review, eight fixes. The program stays in the Terminal's own group, so closing the window ends it too; a refused workflow names the node and the value; tests that could fail by chance were made steady.
- **Needs:** T18.2
- **Do:** `src/reelfactory/adapters/comfyui/program.py`, one class that owns the running program. It is not in the wiring yet.
  - **Given:** `folder` (holds `main.py`, `.venv/bin/python` and `custom_nodes/`), `models_folder`, the three file names (`model`, `text_encoder`, `vae`), `start_timeout_seconds`, and `sleep` for tests. `~` works in both folders.
  - **`check_ready()`** starts nothing. It looks, in this order, for: the program (`main.py` and its Python), the add-on `custom_nodes/ComfyUI-GGUF`, `diffusion_models/<model>`, `text_encoders/<text_encoder>`, `vae/<vae>` in the models folder. The first missing one is a `ToolNotReadyError` that names its full path; the fix hint says to follow `docs/setup.md` section 4.1b, or to check the option (`folder`, `models_folder`, or the file's own).
  - **Start** (only when a picture is asked for and it is not running): make a temporary folder with `input`, `output`, `temp` and `user`; write `models.yaml` in it with the three model folders (each path written with `json.dumps`, which is valid YAML, so spaces and quotes are safe); find a free port by binding port 0; run, in `folder`:
    `.venv/bin/python main.py --listen 127.0.0.1 --port <port> --offline --disable-auto-launch --use-pytorch-cross-attention --extra-model-paths-config <temp>/models.yaml --input-directory <temp>/input --output-directory <temp>/output --temp-directory <temp>/temp --user-directory <temp>/user --database-url sqlite:///:memory:`
    with `PYTORCH_MPS_HIGH_WATERMARK_RATIO=1.0` and `PYTORCH_MPS_LOW_WATERMARK_RATIO=0.8` added to the environment (too little memory is then an error of ComfyUI, not a crash of the Mac). Its output goes to `<temp>/comfyui.log`, never to a pipe nobody reads.
    Then ask `GET /system_stats` until it answers. When the program ends first, or does not answer in `start_timeout_seconds`, stop it and raise `ToolNotReadyError` with the last 12 lines of the log.
  - **`run(workflow, timeout_seconds)`** posts `{"prompt": workflow}` to `/prompt`, then asks `GET /history/<prompt_id>` about once a second until the id is in the answer. It returns the path of the first saved picture (`outputs` → a node → `images` → `filename`, `subfolder`, inside `<temp>/output`), or None for "gave nothing".
    - HTTP 400 from `/prompt` means a wrong option (ComfyUI names the node and the value): `ToolNotReadyError` with its words, shortened to 200 characters, and "check the options in the profile (model, sampler, scheduler)".
    - `status_str` other than `success`, no picture, or a file that is not there: None.
    - The program ended, a lost connection, or an answer that is not JSON: stop it and return None. The next call starts it again. README 142 decides what a lost connection is; look at `drawthings/painting.py` and its test `test_drawthings_lost_connection.py`.
    - One slow answer is not a dead program: ComfyUI can be silent for a while as it loads the model. While the program runs, a request that only timed out is asked again, until `timeout_seconds`.
    - Longer than `timeout_seconds`: stop it (the only sure way to end a painting) and return None.
  - **`put_picture(picture) -> name`** saves a picture into `<temp>/input`, for the `LoadImage` node.
  - **Ctrl+C or an error at any moment,** also while it is starting, must leave nothing behind once `stop()` is called: note the temporary folder and the process in the object as soon as each exists. The pipeline calls `release`, and so `stop`, in its `finally`.
  - **`stop()`** ends the program (terminate, wait 10 seconds, then kill), deletes the temporary folder, raises nothing, and is safe to call twice or before a start. A later `run` starts it again.
  - Tests: `tests/comfyui_folder.py` plays the folder, as `tests/indicf5_folder.py` does for the voice: a real small program at `.venv/bin/python` that notes its arguments, environment and requests in a file, serves the three addresses on the given port, and does what the test asked for (gives a picture; says 400; fails a painting; dies; never answers; answers slowly). It copies the written workflow into its notes, so tests can read it.
- **Out of scope:** the workflow itself, options and defaults of a page, the wiring.
- **Done when:** one test for each bullet above, among them: no process and no temporary folder is left after `stop`, after a failed start and after a time out; the program listens on 127.0.0.1 only; two programs at once get two ports; a start after `stop` works; `make check` passes.

### T18.4 The ComfyUI painter
- **Status:** done (26 Dec). One review: no fault in the painter, weak tests made to prove their names. The `real` cases pass on the real ComfyUI: 256x448 with 4 steps in about 22 s, the start included, and nothing left behind.
- **Needs:** T18.3
- **Do:** `adapters/comfyui/painting.py` (one request, tried a few times, shared with the changer), `workflow.py` (builds the workflow) and `image_generator.py` (`ComfyUiImageGenerator`), and a recipe `"comfyui"` in `IMAGE_GENERATORS` of `wiring/adapters.py`.
  - **Options and defaults:** `folder = "~/ComfyUI-Installs/ComfyUI/ComfyUI"`, `models_folder = "~/ComfyUI-Shared/models"` (where Comfy Desktop puts them), `model = "flux-3-image-klein-UD-Q4_K_XL.gguf"`, `text_encoder = "qwen3vl_4b_fp8_scaled.safetensors"`, `vae = "flux2-vae.safetensors"`,
    `width = 896`, `height = 1600`, `steps = 16`, `guidance = 1`, `sampler = "euler"`, `scheduler = "simple"`, `tries = 3`, `wait_seconds = 30`, `largest_blank_strip = 0.08`, `timeout_seconds = 1200`, `start_timeout_seconds = 180`.
    They are checked as in Draw Things, with the same kind of messages. A side is a multiple of 16, from 256 to 4096. `model` must end in `.gguf`.
  - **The workflow,** exactly this one, which was tested (node name: type, inputs; `[x, 0]` is the first output of node x):

    ```text
    model:   UnetLoaderGGUF         unet_name=<model>
    clip:    CLIPLoader             clip_name=<text_encoder>, type="flux3"
    vae:     VAELoader              vae_name=<vae>
    words:   CLIPTextEncode         clip=[clip, 0], text=<prompt>
    nothing: ConditioningZeroOut    conditioning=[words, 0]
    latent:  EmptyFlux2LatentImage  width, height, batch_size=1
    sample:  KSampler               model=[model, 0], positive=[words, 0], negative=[nothing, 0], latent_image=[latent, 0],
                                    seed, steps, cfg=<guidance>, sampler_name=<sampler>, scheduler, denoise=1.0
    decode:  VAEDecode              samples=[sample, 0], vae=[vae, 0]
    save:    SaveImage              images=[decode, 0], filename_prefix="reel"
    ```
  - The prompt is the style followed by the description, as in Draw Things. The seed is a new random number for every try, else a second option would be the same picture. ComfyUI also answers a repeated request from its memory without painting.
  - `generate`: up to `tries` tries, `wait_seconds` apart, then False (B19). Then the blank edge is cut (B18) and the picture saved as PNG.
  - `check_ready` and `release` are the program's `check_ready` and `stop`.
  - `pyproject.toml`: only `"reelfactory.adapters.comfyui.** -> PIL"` in the Pillow list.
  - Contract tests: `test_image_generator.py` and `test_tool.py` get a played ComfyUI that runs by default, and the real one marked `real` (256x448, 4 steps). The fixture must release the tool at its end.
  - Docs: README decision 146 (what, why, the measured numbers, the five points above), the port table in `docs/architecture.md`, and new rows in `docs/behaviour.md`: B114 (the engine starts ComfyUI itself and leaves nothing running) and B115 (a missing part of ComfyUI is named before any work). B112 also names ComfyUI.
- **Out of scope:** changing coffee-bd or any page; the setup guide (T18.7).
- **Done when:** the port's contract passes on the played program; a test proves each point above, among them a new seed on each try, a crash on the first try followed by a good second one, and a wrong option name or value as a profile error; `make check` passes. Then the main session runs the `real` test once.

### T18.5 The ComfyUI picture changer
- **Status:** done (26 Dec). One review: no fault in the changer, tests made to prove their names. The first `real` test passed with no change to see, because its old picture was one flat colour; it now needs a visible change, and passes on the real ComfyUI (270x480 in about 25 s, the start included). A real coffee scene at 896x1600 took 86 s, and 85% of its dots stayed exactly the old ones.
- **Needs:** T18.4
- **Do:** `adapters/comfyui/picture_changer.py` (`ComfyUiPictureChanger`) and a recipe `"comfyui"` in `PICTURE_CHANGERS`. The options are the painter's without `width`, `height` and `largest_blank_strip`, and `steps = 4`.
  - The workflow is the painter's with four differences: `old: LoadImage image=<name>`; `old_latent: VAEEncode pixels=[old, 0], vae=[vae, 0]`; `with_old: ReferenceLatent conditioning=[words, 0], latent=[old_latent, 0]`; and `positive` and `nothing` take `[with_old, 0]` instead of `[words, 0]`.
  - The old picture is put in again inside each try, right before `run`: a stop between two tries empties the input folder, and ComfyUI would then refuse the workflow as if an option were wrong. A test: the first try crashes, the second succeeds.
  - The request goes in as it comes: the station already adds "Keep everything else ...".
  - Size: each side of the old picture goes to the nearest multiple of 16 inside 256 to 4096, the picture is resized to that before it is put in, and the painting is resized back. Then `only_the_changed_part(before, painted)` and save as PNG. This is what `drawthings/picture_changer.py` does with 64.
  - The painter and the changer each own their program. They never run at the same time: the pipeline releases the painter when the Pictures station is done.
  - Contract tests: `test_picture_changer.py` and `test_tool.py`, played by default, real marked `real`.
  - Docs: README 146 gets one line for the changer; the port table in `docs/architecture.md`.
- **Done when:** the port's contract passes on the played program; a picture of 270x480 comes back as 270x480; what did not change is the old picture, dot for dot; the old file is not touched; a page may have `drawthings` for one port and `comfyui` for the other; `make check` passes. Then the main session runs the `real` test once.

### T18.6 Changing the painter keeps finished pictures
- **Status:** done (26 Dec). One review: one of the four comparisons had no test, and the text on how to paint again was not exact; both corrected. A read-only check of the 39 coffee-bd reels with saved work: with "keep" and ComfyUI the answer is the same as today for every reel; without "keep" all 349 pictures would be painted again.
- **Needs:** T18.5
- **Problem:** a picture notes which painter made it, with its options (`adapter_text`). So changing `use`, or one option, paints every finished picture again, and then draws every reel again. On coffee-bd that would be every reel made so far.
- **Do:** `[pictures] when_painter_changes: Literal["repaint", "keep"] = "repaint"` in `PicturesSettings` (`domain/profile.py`), as `when_missing` was added for the voice take.
  - With "keep", a difference only in the painter does not make a picture old. It is one key in each of four comparisons: `adapter.image_generator` in the Pictures record; `image_generator` in the note beside a picture (`kept_pictures.py`); `adapter.picture_changer` in the Changes record; `picture_changer` in the note beside a changed picture. Every other difference still paints again: words, style, questions, options per scene, a changed or deleted file.
  - A kept record and note are not rewritten. The Render station takes a digest of the record, so a rewritten one would draw the whole reel again.
  - Put the comparison in one place, used by both stations. The setting is in no "made from".
  - `made_from.py` and `kept_pictures.py` explain it in their docstrings.
  - Docs: README decision 147 (adds to 35 and 114: how to paint again with the new painter: delete one picture file, or the reel's `pictures/` folder), B116 in `docs/behaviour.md`, the `[pictures]` settings where `docs/` lists them, and a commented line in the `[pictures]` table of `profiles/sample` or `painted` only if the other settings are shown there too.
- **Done when**, each with a test: a finished job, run again with the other painter and "keep", makes nothing in any station, Render included, in both directions; the same for one changed option, and for the changer alone; a run stopped before its records were saved keeps its pictures by their notes; with "keep", changed words, a changed style and a deleted file paint again, with the new painter; with "repaint" everything is as before (`test_114_a_changed_image_generator_option_paints_again` stays unchanged); a job saved before this task, run again, makes nothing; `make check` passes.

### T18.7 coffee-bd uses ComfyUI, and the documents say how
- **Status:** done (26 Dec). One review: the switch was right, the guide got exact download lines and names a broken add-on. On this Mac `reel doctor` is green with Draw Things closed, and `reel status` is the same before and after. The `painted` page never had a picture changer, so its test checks Draw Things for the painter and no changer.
- **Needs:** T18.6
- **Do:**
  - `profiles/coffee-bd/settings.toml`: `when_painter_changes = "keep"`, both `use = "comfyui"`, the options as comments with their defaults (as for the other tools), and how to go back to Draw Things: the same two lines. No other page changes.
  - `docs/setup.md`: section 4.1 says "choose one painter"; 4.1 stays Draw Things; a new 4.1b for ComfyUI: install Comfy Desktop, install the add-on ComfyUI-GGUF and its Python packages (`gguf`, `sentencepiece`, `protobuf`) into ComfyUI's own Python, the three model files with size, folder, web address and SHA-256 (below), and that the app need not be open.
    Also: how to choose, what "keep" does, the rows for ComfyUI in the troubles table (a missing file, an app update that breaks the add-on; tested with ComfyUI 0.48.0 and the add-on at commit `6ea2651`), and the model's licence in two lines.
  - The model files: `diffusion_models/flux-3-image-klein-UD-Q4_K_XL.gguf` (3.9 GB, huggingface.co/unsloth/flux-3-image-klein-GGUF, `0a057e07550a5b2169e344d686171a7dd3c7d82c7d8d1d1605d8d881c16e9fa7`);
    `text_encoders/qwen3vl_4b_fp8_scaled.safetensors` (5.2 GB, huggingface.co/Comfy-Org/Qwen3-VL, `54bd5144df0bbc25dd6ccadfcb826b521445a1b06ae5a42570bdd2974ca87094`);
    `vae/flux2-vae.safetensors` (0.3 GB, huggingface.co/Comfy-Org/flux2-klein, `868fe7b343cc8f3a19dbcfcafbc3d5f888802be3f89bd81b65b3621a066ce8f3`).
  - `AGENTS.md`: "Never drive Draw Things, ComfyUI, ... by hand"; the setup skill `.claude/skills/reelfactory-setup/SKILL.md`; coffee-bd's `guide.md` and `lessons.md` only where they say pictures come from Draw Things today.
  - A test that coffee-bd's settings build the ComfyUI painter and changer, and that the `painted` page still builds Draw Things.
- **Done when:** `make check` passes; the main session sees `reel doctor` green on a coffee-bd brief with Draw Things closed, and `reel status` the same before and after for every finished reel.

### Owner gate 18
- **Status:** passed 27 Dec. The owner compared reel 33's ComfyUI pictures with its Draw Things pictures: ComfyUI's are "much better", "comfyui wins". He then painted all the remaining waiting reels with ComfyUI overnight.
- The owner paints one waiting reel with ComfyUI and judges all its pictures: `uv run reel make videos/33-hundred-kilo-pickers/brief.md --pictures-only` (12 pictures and one change). Only then the other waiting reels, and the merge into `main`.

### Known risks
- **Slower:** about 26 minutes of painting for 12 pictures instead of 15, before checks and second tries. Each round starts ComfyUI again, which costs its start and one loading of the model.
- **ComfyUI updates itself** when Comfy Desktop is opened, and an update may break the add-on. Going back to Draw Things is the same two `use` lines.
- **A build that is killed from outside** (`kill`, `kill -9`) can leave ComfyUI running. Ctrl+C, closing the Terminal window, an error and a normal end stop it.
- **Mistakes in pictures:** in the test of four pictures, the bee came out without wings. The checks and gate 18 will show if ComfyUI makes more of them.
- **The model's licence** (the same one as in Draw Things) allows selling the pictures below US$5 million revenue a year. It asks for a review before publishing, and for saying that AI made them where the law requires it.

---

## Step 19: mlx-audio speaks, with phonon as its default voice

- **Status:** done 27 Dec 2026; gate 19 passed the same day; merged into `main` and pushed at the owner's word. Started 27 Dec after gate 18. Its own branch, `step-19-mlx-audio-voice`, made from step 18. The owner said yes the same day: builder and reviewer, one commit per task, the install of `~/mlx-audio`, the `real` tests, and stopping Ollama for the demo (started again afterwards).

**Goal:** the English voice comes from mlx-audio, a program that runs many voice models. Its default model is phonon, so the voice stays the same. Reelfactory no longer uses Ollama for the voice.

The owner, 27 Dec: "add tasks for implementing MLX-audio adapter and phonon will be default on there. So we no longer use ollama for phonon." On 26 Dec, after hearing Qwen3-TTS beside phonon: it "sound[s] better". So another model must be one changed line.

What a page writes. Every option has a default, so the first line is enough:

```toml
[adapters.speech_synthesizer]
use = "mlx-audio"
[adapters.speech_synthesizer.options]
model = "phonon-31m-en"              # the name of a folder in ~/mlx-audio/models
voice = "Hugh"
```

**Measured on this Mac (M6, 16 GB), mlx-audio 0.6.13, 26 and 27 Dec,** each model through its server:

| Model | One line | Highest memory | Sound | Moods |
|---|---|---|---|---|
| phonon 31M | 0.2 to 0.3 s; the first after a start 0.3 to 6 s | 1.4 GB | 24 kHz | a voice per mood |
| Ming 0.5B, 8-bit | 1 to 3 s | 2.4 GB | 44.1 kHz | a voice per mood |
| Qwen3-TTS 1.7B, 8-bit | 2 to 7 s | 10 to 11 GB | 24 kHz | an instruction per line, same speaker |

**Found by trying it.** The builder needs these; the documentation of mlx-audio does not say them all:
1. **Phonon knows a voice by name only from a file.** The model is a local folder, and `voices/Hugh.safetensors` in it makes the name `Hugh` work (small letters too). The catalogue `gradium/phonon-voices` names its files by a code (Hugh is `YyKcxPG7iIgS3jsK`). Every name `ollama show phonon` lists is in it, so no page loses a voice.
2. **A wrong voice fails in three ways.** Phonon: HTTP 400 with the list of voices. Qwen: HTTP 200, then the answer breaks off, and the reason is only in the server's log. Ming: no error, it speaks in some other voice.
3. **HTTP 200 with a broken answer** also comes from a voice together with `instruct` in Ming. By B112 the engine would take it for a lost connection and wait.
4. **A model that is not there** is HTTP 500 "Failed to load model", not a passing trouble.
5. The answer is MP3 unless `response_format` is `"wav"`. The WAV has true lengths, so phonon's length repair is not needed here.
6. With the same `seed` the sound is the same file; without one each take differs a little.
7. The server allows requests from every website unless `--allowed-origins` is given, and writes a `logs` folder where it is started unless `--log-dir` is given. It stops in 0.3 s and leaves no process.

**Decided in this plan:**
1. **The engine starts and stops the server itself,** as with ComfyUI (README 146): a free port, for this Mac only, offline, stopped when the Voice station is done. This also frees the memory before painting, which Qwen needs, and a server that lives for one build cannot grow over days.
2. **One folder holds everything:** `~/mlx-audio`, with its own Python in `.venv` and each model in `models/<name>/`. The engine never downloads a model.
3. **The phonon adapter of Ollama is taken out,** not kept as a second way (one adapter per port, no fallbacks). Ollama stays for Molmo, the picture checker. The demo page then needs no Ollama.
4. **No seed by default.** To speak a line again one deletes its sound file; with a fixed seed the same bad take would come back.
5. **Never `phonon-40m-en`:** its licence forbids commercial use. `phonon-31m-en` is Apache 2.0.
6. **coffee-bd does not change.** Its voice is the take, or IndicF5 for a draft (README 143).

**Rules for every task here:** those of Step 17 and Step 18, and:
- The builder and the reviewer never start the real mlx-audio: a played program stands in. The main session runs the `real` tests.
- One review per task, and a second only for a blocking or should-fix finding.
- The next free numbers: README decision 148, behaviour B117.

**Order:** owner gate 18 → T19.1 → T19.2a → T19.2b → T19.3 → T19.4 → owner gate 19. T19.5 only if the owner says so.

### T19.1 Starting and stopping a program moves to a shared place
- **Status:** done (27 Dec). One review, approved with nits only. The shared class is `programs/local_server.py`; the ComfyUI tests changed by one import line (a moved constant). Two nits go into T19.2: `make_folder()` should stop first, and `start()` should not make a folder itself. The `real` ComfyUI tests wait for the owner's yes.
- **Needs:** owner gate 18
- **Problem:** `adapters/comfyui/program.py` knows how to start a server, wait for it, read the end of its log and stop it without leaving anything. mlx-audio needs the same, and adapters may not import each other. A copy would drift, and this is the code that keeps 12 GB from staying in memory.
- **Do:**
  - New package `src/reelfactory/programs/` with `local_server.py`: one class that makes the temporary folder, finds a free port, starts a command with its environment and its log in a file, asks an address until it answers, gives the last lines of the log, says whether it runs, and stops it. It uses only Python's own library and raises its own small error, which each adapter turns into its own words.
  - `ComfyUiProgram` uses it and keeps what is ComfyUI's: the parts it needs, `models.yaml`, the command, the workflow and the history. No behaviour, message or number changes.
  - `pyproject.toml`: the two contracts that `pixels` has, for `programs` (it imports nothing from the project; only adapters use it). No existing contract is weakened.
  - Docs: README decision 148 (adds to 144 and 146) and the layers in `docs/architecture.md`.
- **Out of scope:** the web requests of ComfyUI (`web.py`); anything of mlx-audio.
- **Done when:** every ComfyUI test passes unchanged, except import lines; the shared class has its own tests (no process and no folder left after a stop, a failed start and a time out; two stops; a start after a stop); a deliberate import of `reelfactory.domain` in `programs/` makes `make layers` fail; `make check` passes. Then the main session runs `-k comfyui` of the `real` tests once.

### T19.2 The mlx-audio voice
Split on 27 Dec by the manager into T19.2a and T19.2b, because the whole was too big for one review. Together they are the original task.

### T19.2a The mlx-audio voice: its options, and ready or not
- **Status:** done (27 Dec). Two reviews: the first found a test that read the real `~/mlx-audio` and no test of the defaults; both fixed. `speak()` says "not built yet" until T19.2b.
- **Needs:** T19.1
- **Do:** `src/reelfactory/adapters/mlx_audio/` with `MlxAudioSpeechSynthesizer`, and a recipe `"mlx-audio"` in `SPEECH_SYNTHESIZERS`. In this part it reads and checks its options, maps moods to voices, builds the text to send, and checks that it is ready. It starts nothing: until T19.2b, `speak()` raises `ToolNotReadyError` ("not built yet").
  - **Options and defaults:** `folder = "~/mlx-audio"`, `model = "phonon-31m-en"`, `voice = "Hugh"`, `mood_voices = []`, `nearest_moods = []` (both as they work today, B33), `language = ""`, `seed` (none; a whole number from 0), `timeout_seconds = 180`, `start_timeout_seconds = 60`. A wrong value is a profile error that names the option. `model` is a folder name: no `/` and no `..`.
  - **`check_ready()`** starts nothing. It looks for `.venv/bin/python`, then `models/<model>/config.json` and `model.safetensors`; the first missing one is a `ToolNotReadyError` with its full path and "follow docs/setup.md section 2". Then it checks every voice the page uses (the default and the mood voices, no matter the case):
    - the model has a `voices/` folder: against its file names;
    - its `config.json` has `talker_config.spk_id`: against those names;
    - neither (Ming): it cannot be known, so nothing is said here, and `docs/setup.md` warns of it.
    A wrong name is a `ToolNotReadyError` that lists the voices there are.
  - Tests: `tests/mlx_audio_folder.py` plays the folder (a `.venv/bin/python`, a model folder with `config.json`, `model.safetensors` and `voices/`), as `tests/comfyui_folder.py` does; here it need not serve anything yet.
  - Docs: B118 (a wrong voice is named before any work, where the model lets us know) in `docs/behaviour.md`.
- **Out of scope:** starting the server and speaking (T19.2b); taking the Ollama voice out, changing a page, `instruct`, cloning a voice, `speed`.
- **Done when:** a test for each option and each wrong value; each missing part named in order; the three ways of checking voices (file names, `spk_id`, neither); no process is started by `check_ready()`; the moods work as in the phonon adapter today (B33); `make check` passes.

### T19.2b The mlx-audio voice: it speaks
- **Status:** done (27 Dec). Two reviews: the first found that a time-out while the sound is read was taken as a refusal (the real server sends its headers before it speaks); now a time-out always starts the program again, as planned. The `real` tests (`-k mlx`) passed once afterwards, 5 of 5, against `~/mlx-audio` (installed 27 Dec by the T19.4 lines: 686 MB, both SHA-256 right).
- **Needs:** T19.2a. For its `real` tests at the end also `~/mlx-audio` on this Mac: the main session installs it by the lines in T19.4 (the owner said yes, 27 Dec; about 0.7 GB)
- **Do:**
  - **Start,** at the first line and not before, through the shared class, with the temporary folder as its working folder:
    `<folder>/.venv/bin/python -m mlx_audio.server --host 127.0.0.1 --port <port> --log-dir <temp>/logs --allowed-origins http://127.0.0.1:<port>`, and `HF_HUB_OFFLINE=1` in its environment. It is up when `GET /v1/models` answers.
  - **`speak()`** posts to `/v1/audio/speech`: `model` (the full path of its folder), `input`, `voice`, `response_format = "wav"`, and `lang_code` and `seed` only when set. No `temperature`. It writes the WAV as it comes.
    - HTTP 400, or HTTP 500 with "Failed to load model": `ToolNotReadyError` with the server's words, at most 200 characters.
    - The answer breaks off and the program still runs: `ToolNotReadyError` with the last `...Error:` line of its log. It is not a lost connection: this request can never work.
    - The program ended, or the time is up: stop it, start it again and ask once more. If that fails too, `TemporaryError`, and the manager decides (B93).
    - No sound in the WAV: False (B94).
  - **`release()`** stops the program. A later `speak` starts it again.
  - From the T19.1 review, in `programs/local_server.py`: `make_folder()` stops first, so a folder is never lost; `start()` no longer makes a folder itself (call `make_folder()` first). If the played program can do it cheaply, a test of a program that takes the connection but never answers its address.
  - Tests: `tests/mlx_audio_folder.py` now also serves, as `tests/comfyui_folder.py` does. Contract tests of the port and of `Tool`: played by default, the real one marked `real`.
  - Docs: README decision 149 (what, why, the numbers above, the six points decided), the port table in `docs/architecture.md`, B117 (the engine starts mlx-audio itself and leaves nothing running) in `docs/behaviour.md`; B112 says what a broken answer from mlx-audio means.
- **Out of scope:** taking the Ollama voice out, changing a page, `instruct`, cloning a voice, `speed`.
- **Done when:** one test for each point above, among them: the 7 things found by trying are each proven or avoided; digits never reach the server; `make check` passes. Then the main session runs the `real` tests once, with no `reel make` running.

### T19.3 The pages use it, and the Ollama voice goes
- **Status:** done (27 Dec). Two reviews: the first found three answers that are not sound without a test (moved from phonon's tests) and an option of `listed` only phonon used; both fixed. coffee-bd untouched, `reel status` the same before and after for every reel.
- **Needs:** T19.2b
- **Do:**
  - `demo`, `painted`, `openai-demo` and `style-lab`: `use = "mlx-audio"`, the options written out as today. `sample` keeps the fake voice; its comments show the new options.
  - Take out `adapters/ollama/speech_synthesizer.py`, its recipe `"phonon"` and its tests. First move each test of behaviour that still counts (moods, B33) to the new adapter. In `adapters/ollama/server.py`, only what Molmo does not use goes.
  - A profile that still says `use = "phonon"` gets the usual error for an unknown name. Add no second name for the old one.
  - The `real` tests that borrow phonon's voice (`test_pause_real.py`, `test_ffmpeg_real.py`, `test_demo_real.py`, `test_painted_real.py`) take the new adapter. The loudness numbers in `adapters/ffmpeg/sound.py` stay: it is the same model.
- **Known effect:** the finished demo videos of these pages are spoken and drawn again on their next `reel make`, because a voice notes which adapter made it. Their pictures stay, so openai-demo spends nothing. No coffee-bd reel is touched.
- **Done when:** `rg -i phonon src` finds no Ollama voice; a test proves that a finished job of a page with pictures makes no picture again after the change; `reel status` for every coffee-bd reel is the same before and after; `make check` passes. The main session then makes the demo with Ollama stopped. `test_painted_real.py` is a whole painted build and needs Draw Things and Molmo: run it only when the owner has them open.

### T19.4 The documents and the setup
- **Status:** done (27 Dec). Two reviews: the first found decision 103 without its note, the troubles rows not quoting the real messages (two rows missing), and "Ollama phonon" left in the setup skill. The lines were run once in an empty folder (681 MB, both SHA-256 right). The doctor check with Ollama stopped was proven by the owner's demo build at gate 19 (`reel make` checks every tool first).
- **Needs:** T19.3
- **Do:**
  - `docs/setup.md` section 2: `ollama pull phonon` goes and these lines come (each part was tried on 27 Dec in a test folder, not yet all of them in one run). Ollama moves to section 4, where Molmo needs it.

    ```sh
    uv venv --python 3.12 ~/mlx-audio/.venv
    uv pip install --python ~/mlx-audio/.venv/bin/python "mlx-audio[server,tts]==0.6.13"
    ~/mlx-audio/.venv/bin/hf download gradium/phonon-31m-en --exclude "*.gguf" --local-dir ~/mlx-audio/models/phonon-31m-en
    mkdir -p ~/mlx-audio/models/phonon-31m-en/voices
    curl -L --fail -o ~/mlx-audio/models/phonon-31m-en/voices/Hugh.safetensors https://huggingface.co/gradium/phonon-voices/resolve/main/voices/YyKcxPG7iIgS3jsK.safetensors
    ```
    `--exclude` leaves out two files (120 MB) that mlx-audio does not read. SHA-256: `model.safetensors` `8a04cf833cfe69b67c2ec968b2d31244655b9accc84ade9c0ebcc176f2074607`, `Hugh.safetensors` `3169d74b47a54d1eb15e4c243f56393abe9fe90c7e1c308ecf96ee67618b152a`.
  - The same guide: how to add another phonon voice (its code is in the table of huggingface.co/gradium/phonon-voices); how to use another model (its folder, `model`, `voice`), with the table above and the warning about Ming's voice names; the licences (phonon 31M and Qwen Apache 2.0, Ming MIT, never phonon 40M); new rows in the troubles table and the old phonon rows out.
  - The version stays pinned: mlx-audio had three releases in eight days.
  - `README.md` (getting started, and a "changed by 149" note at decision 9), `AGENTS.md` (the lines on phonon and on tools not to drive by hand), `docs/architecture.md`, and `.claude/skills/reelfactory-setup/SKILL.md`.
  - Say that `ollama rm phonon` is not part of this: the owner's `teachvid` still speaks with it.
- **Done when:** the lines of section 2 were run once as written, in an empty folder, by the main session; `rg -i "ollama.*phonon|phonon.*ollama"` finds only history; `reel doctor` is green on the demo with Ollama stopped; `make check` passes.

### Owner gate 19
- **Status:** passed 27 Dec. The owner built the demo with Ollama closed: "I build and hear. Its the same voice". No mlx-audio program was left running. He said to merge and push, and to delete the test leftovers (`~/Sites/tts-test`, the Ming and Qwen downloads).
- The owner runs `uv run reel make videos/demo/brief.md` with Ollama closed and hears the same voice as before. Then the merge into `main`.

### T19.5 A mood by instruction (Qwen3-TTS), only if the owner says so
- **Status:** not taken for now (27 Dec): the owner had its download deleted with the leftovers. It can come back as a new task.
- **Needs:** owner gate 19
- **Why:** Qwen changes its mood while the same person speaks; phonon can only change the person. The owner liked its sound. It costs 3.1 GB of disk, 10 to 11 GB of memory while it speaks, and a "softly" line came out much longer (16 s against 9 s).
- **Do:** an option `mood_instructions = ["softly = Speak softly and calmly, almost hushed."]`, sent as `instruct`; a mood without one is spoken plainly. The words live in the profile, never in code. Before it is used on a 16 GB Mac, `reel make` must hold no other model during the Voice station: prove it with a test on the order of releases. Then one page is switched and the owner listens.

### Not in this step
- Bangla: mlx-audio does not list IndicF5, and none of the three models above speaks Bangla.
- Ming's or Qwen's voice copied from a recording, `speed`, and streaming.

### Known risks
- **mlx-audio changes fast.** The pinned version protects us; an update is its own small task with the `real` tests.
- **It is one more thing to install** (about 0.7 GB) on a Mac that has Ollama for Molmo anyway. The gain is the choice of voices, not a better phonon.
- **A voice name of Ming cannot be checked** before it speaks.

---

## Step 20: `reel export` puts a finished reel on Facebook or YouTube

- **Status:** built; of owner gate 20 the Facebook half is open. Started 28 Dec 2026 at the owner's word ("start"), on its own branch, `step-20-export`, made from `main`; every task (T20.1 to T20.5, with the splits) done and approved on 28 Dec. Gate 17 is still open and does not block it. Committed as one commit and merged into `main` on 28 Dec at the owner's word; not pushed.

**Goal:** `uv run reel export <id> --youtube`, `--facebook` or both uploads the reel and fills in every field. It arrives as a draft, or scheduled with `--at "2027-01-05 19:00"` (this Mac's time). There is no way to publish at once.

The owner, 28 Dec: "Currently we need to manually upload Reels to Facebook and Youtube by hand. I would like you to find a way it can be a simple command [...] It can be draft on the Facebook or Youtube or with schedule date it does not matter."

This is the small first part of [posting-plan.md](posting-plan.md). It changes README decision 1 ("Posting the video stays manual").

**Checked on 28 Dec, in the official docs and in `videos/`:**
1. **YouTube uploads.** Since 2 Nov 2026 a new, unaudited project may upload without its videos being locked to private ([change log](https://developers.google.com/youtube/v3/revision_history)). 100 uploads a day, in a bucket of their own.
   - A resumable upload: `POST https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status` with the fields as JSON; the answer's `Location` header is the address for a `PUT` of the file ([guide](https://developers.google.com/youtube/v3/guides/using_resumable_upload_protocol)).
   - After a lost connection or 500, 502, 503, 504: an empty `PUT` with `Content-Range: bytes */<size>` says how much arrived (308 and `Range`), or gives the finished video if all of it did. 404 means the address has expired.
   - Fields ([list](https://developers.google.com/youtube/v3/docs/videos)): `snippet.title` (100 characters), `snippet.description` (5,000), `snippet.tags` (500 in all: a tag with a space counts 2 more, each comma counts 1), no `<` or `>` in title or description, `snippet.categoryId`, `status.privacyStatus`, `status.publishAt` (only with `private`; a past time publishes at once), `status.selfDeclaredMadeForKids`, `status.containsSyntheticMedia`. A missing `privacyStatus` means public, so it is always sent as `private`.
2. **YouTube login.** The installed-app flow: the browser, an answer on `http://127.0.0.1:<port>`, PKCE and `state` ([guide](https://developers.google.com/identity/protocols/oauth2/native-app)). Scopes `youtube.upload` and `youtube.readonly` (the second reads the channel's name and id). A "Personal mode" project needs no verification ([Google](https://support.google.com/cloud/answer/13464323)); an External project left in "Testing" gets a login that ends after 7 days.
3. **Facebook upload** ([Reels guide](https://developers.facebook.com/documentation/video-api/guides/reels-publishing), v27.0). Start: `POST graph.facebook.com/v27.0/<page>/video_reels` with `upload_phase=start` gives `video_id` and `upload_url`. Send: the bytes to `upload_url` with the headers `Authorization: OAuth <token>`, `offset` and `file_size`. Finish: the first address again with `upload_phase=finish`, `video_id`, `video_state` (`DRAFT` or `SCHEDULED`), `description`, `is_ai_generated`, and `scheduled_publish_time` (Unix time, more than 10 minutes and at most 29 days ahead). `GET /<video_id>?fields=status` tells about uploading, processing and publishing, and `bytes_transfered` is where a broken upload goes on. Limits: 9:16, 3 to 90 seconds, 30 a day.
4. **Facebook login.** A short user token is swapped for a long one (`oauth/access_token`, `grant_type=fb_exchange_token`), and `/me/accounts` then gives a Page token with no expiry date ([guide](https://developers.facebook.com/documentation/facebook-login/guides/access-tokens/get-long-lived)). Permissions: `pages_show_list`, `pages_read_engagement`, `pages_manage_posts`.
5. **The texts.** All 21 `videos/*/post.md` have the same shape: a `Before posting:` list, `## Facebook Reel`, `## YouTube Short` with `**Title**`, `**Description**` and `**Tags**` (commas between them), and `## First comment (pin it, both places)`. All fit the limits.
6. **The videos.** The recorded builds of those 21 are 1080x1920, 30 fps, 49 to 61 seconds, 17 to 31 MB, H.264 and AAC 48 kHz **mono**.

**Not proven, so gate 20 tests it:** Facebook's table asks for stereo; where a Facebook draft is shown in Meta Business Suite; what a Meta app in Development mode may show to the public ([app modes](https://developers.facebook.com/documentation/development/build-and-test/app-modes)): probably only people with a role on the app see it, so probably Live mode and a public privacy policy page; that a Personal mode login still works after 8 days.

**Decided in this plan:**
1. **One new port, "channel",** with a YouTube adapter, a Facebook adapter and a fake. The flag picks it; neither is a fallback for the other. Exporting is a command of its own, not a station, and `reel make` never uploads.
2. **The page says where it goes:** an optional export part in `settings.toml` with the YouTube channel id and category, the Facebook Page id, the AI label and made for kids. coffee-bd: AI label on, made for kids no, category 27 (Education). A page without it cannot export. An export stops when the login belongs to another channel or Page.
3. **Secrets** live only in the project's `.env`: `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`, `YOUTUBE_REFRESH_TOKEN`, `FACEBOOK_APP_ID`, `FACEBOOK_APP_SECRET`, `FACEBOOK_PAGE_TOKEN`. Only the wiring reads or writes the file. No message, log or error ever holds one, also not inside a quoted web address.
4. **No new library:** Python's built-in web client and server (decision 47).
5. **Always a draft or a time.** No flag publishes at once.

**Rules for every task here:**
- The builder and the reviewer never call YouTube, Facebook or Google, and never read or print the real `.env`: local pretend servers stand in, as `tests/openai_server.py` does. Tests that really upload are marked `real`, are skipped by default, and run only when the owner asks.
- Tests use a made-up video and `post.md`: git ignores `videos/`.
- One review per task, and a second only for a blocking or should-fix finding.
- The next free numbers: README decision 150, behaviour B119.

**Order:** T20.1 → T20.2 (as T20.2a → T20.2b) → T20.3 (as T20.3a → T20.3b) → T20.4 (as T20.4a → T20.4b) → T20.5 → T20.6 → owner gate 20.

**Behaviour numbers** (set by the manager on 28 Dec, so each task names its tests after them; T20.5 writes the rows in `docs/behaviour.md`):
- B119 (T20.1): a `post.md` is read into its fields, each platform needs only its own part, every problem is named in one go with what to change, YouTube's limits are checked.
- B120 (T20.2a): `reel export` refuses before any upload: no finished video, a `post.md` problem, a wrong time, no export settings or an empty id, the same build already sent (unless `--again`); an `exports.json` that cannot be read, also with `--again` (the send must write to it; the manager, 28 Dec).
- B121 (T20.2a): `reel export` refuses a build spoken by the draft voice on a page with a `[voice_take]`, and a video not made from the recorded voice.
- B122 (T20.2b): with both flags each place runs alone; `exports.json` records each success; the exit codes; the end message with the link, the reminders and the first comment.
- B123 (T20.3a, T20.3b): `reel connect --youtube` and the YouTube upload: always private, every field, a scheduled time in UTC, going on after a drop, never a second video.
- B124 (T20.4a, T20.4b): `reel connect --facebook` and the Facebook upload: draft or scheduled with every field, going on after a drop, a lost finish never repeated.
- B125 (T20.3, T20.4): no secret in any message, log or error, also not inside a quoted web address; a login that is missing, ended or for another channel or Page stops with "run `reel connect` ..." .

### T20.1 The post text
- **Status:** done (28 Dec, approved in the second review round)
- **Needs:** nothing
- **Do:** read the text of a `post.md` into its fields: the Facebook text, the YouTube title, description and tags, the first comment and the "Before posting" reminders. Each platform needs only its own part. All problems are named in one go, each with what to change. Check YouTube's limits of point 1. The reader works on text only; the project files port already reads the file.
- **Out of scope:** the command, any upload, writing or changing a `post.md`.
- **Done when:** a test for every part, each missing or empty part, each limit at its edge, Bangla text and hashtags kept exactly (a `#hashtag` line is not a heading); `make check` passes.

### T20.2 The command, with the fake channel
- **Status:** split into T20.2a and T20.2b (below)
- **Needs:** T20.1
- **Do:**
  - The port, its fake and its contract tests; the export part of the page's settings, and coffee-bd's (the two ids stay empty with a comment until the owner has connected, and an empty id stops with "run `reel connect` first").
  - `reel export <id>` with `--youtube`, `--facebook`, `--at` and `--again`, run in the project folder as `reel status` is. No platform flag is a mistake with a clear message.
  - It sends the build the job recorded last (`output/<id>-<n>.mp4`).
  - **It refuses before any upload:** no finished video or its file is gone; a `post.md` problem; a time in the past, sooner than 15 minutes or, for Facebook, more than 29 days ahead; a page without export settings; a login that is missing or belongs to another channel or Page; the same build already sent to that place, unless `--again`.
  - **It refuses a build spoken by the draft voice** (README 143) on a page with a `[voice_take]`. The voice record of a cut take holds the take's key (`file.voice_take`); one made by the page's own voice does not. Trap: a take may be cut after the last render, when that render stopped, so the voice records can be newer than the video. Prove that the recorded video was made from the recorded voice; if not, refuse and say "run `reel make` again".
  - **The record:** `videos/<id>/exports.json`, written after each success: place, build, time of sending, draft or the scheduled time, the link.
  - **With both flags** each place runs alone, one failing does not stop the other, and the message says which arrived. The exit codes are the four there are: 0 all arrived, 2 something of the brief, page or `post.md` is wrong, 3 an upload failed.
  - The end message: the link, the "Before posting" reminders, the first comment to paste by hand.
- **Out of scope:** the real adapters, `reel connect`.
- **Done when:** each point has a test without a network, among them the trap above; the application reads the time from the clock port; `make check` passes.

Split on 28 Dec by the manager into T20.2a and T20.2b, because the whole was too big for one review. Together they do all of T20.2 above.

### T20.2a What `reel export` checks before it sends
- **Status:** done (28 Dec, approved in the second review round)
- **Needs:** T20.1
- **Do:** the "channel" port (who is logged in; send one video as a draft or at a time, and give back its link), its fake and its contract tests; the export part of the page's settings, and coffee-bd's; and the check before any upload, in the application: every refusal of T20.2's list, the voice-take trap and the time rules, all named in one go. The time comes from the clock port.
- **Out of scope:** sending, `exports.json` writing, the command, the wiring, the real adapters.
- **Done when:** each refusal has a test without a network (B120, B121), the trap among them; `make check` passes.

### T20.2b Sending, the record and the command
- **Status:** done (28 Dec, approved in the second review round)
- **Needs:** T20.2a
- **Do:** each place sent alone after the check, `exports.json` written after each success, the exit codes, the end message, and `reel export <id>` with `--youtube`, `--facebook`, `--at` and `--again` through the wiring (B122).
- **Out of scope:** the real adapters, `reel connect`.
- **Done when:** each point has a test without a network; `make check` passes.

### T20.3 YouTube
- **Status:** split into T20.3a and T20.3b (below)
- **Needs:** T20.2
- **Do:** `reel connect --youtube` (browser, answer on this Mac, PKCE and `state`, the login saved into `.env` with every other line kept and the file readable by the owner only; it prints the channel's name and id), and the adapter: a fresh access token, the channel check, the resumable upload in pieces from the disk (never the whole file in memory), going on after a lost connection. If the task is too big for one review, the manager splits it into connect and upload.
- **Done when:** tested against a pretend server: a whole upload and every field sent; always `private`; a scheduled time in UTC; a drop halfway goes on where it stopped; a drop after the last byte makes no second video; an ended login says "run `reel connect --youtube` again"; the daily limit; another channel; a wrong `state`; the owner refusing in the browser; no secret in any message; `make check` passes.

Split on 28 Dec by the manager into T20.3a and T20.3b: the login in the browser and the upload are each a layer of new design. Together they do all of T20.3 above.

### T20.3a `reel connect --youtube`
- **Status:** done (28 Dec, approved in the second review round)
- **Needs:** T20.2b
- **Do:** the login of T20.3 (browser, answer on this Mac, PKCE and `state`), the login saved into `.env` by the wiring with every other line kept and the file readable by the owner only, and the channel's name and id printed (B123, B125).
- **Done when:** tested against a pretend server: a whole login; a wrong `state`; the owner refusing in the browser; a missing client id or secret; the `.env` kept and made private; no secret in any message; `make check` passes.

### T20.3b The YouTube channel
- **Status:** done (28 Dec, approved in the second review round)
- **Needs:** T20.3a
- **Do:** the adapter of T20.3: a fresh access token, who is logged in, the resumable upload in pieces from the disk, going on after a lost connection; the wiring builds it for `--youtube` (B123, B125).
- **Done when:** the rest of T20.3's list: a whole upload and every field sent; always `private`; a scheduled time in UTC; a drop halfway goes on where it stopped; a drop after the last byte makes no second video; an ended login says "run `reel connect --youtube` again"; the daily limit; another channel; no secret in any message; `make check` passes.

### T20.4 Facebook
- **Status:** split into T20.4a and T20.4b (below)
- **Needs:** T20.3
- **Do:** `reel connect --facebook` (asks for the token copied from Meta's Graph API Explorer without showing it, swaps it, lists the Pages when there are several, saves the Page token the same way, prints the Page's name and id), and the adapter: start, send, finish, then ask for the status until Facebook has processed the video, with a time limit. If the answer to finish is lost, it asks for the status; if that does not settle it, it says "look in Meta Business Suite before trying again" and does not repeat finish.
- **Done when:** tested against a pretend server: draft and scheduled with every field; a drop halfway goes on; a video Facebook refuses, with Facebook's own words; processing that never ends; a lost finish; a missing permission; a cancelled token says "run `reel connect --facebook` again"; another Page; no secret in any message; `make check` passes.

Split on 28 Dec by the manager into T20.4a and T20.4b, as T20.3 was. Together they do all of T20.4 above.

### T20.4a `reel connect --facebook`
- **Status:** done (28 Dec, approved in the first review round)
- **Needs:** T20.3b
- **Do:** the login of T20.4 (the copied token asked for without showing it, swapped, the Pages listed when there are several, the Page token saved into `.env` as in T20.3a, the Page's name and id printed) (B124, B125).
- **Done when:** tested against a pretend server: a whole login with one Page and with several; a missing app id or secret; a refused or expired copied token; a missing permission; no Page; no secret in any message; `make check` passes.

### T20.4b The Facebook channel
- **Status:** done (28 Dec, approved in the first review round). Afterwards the main session fixed two answers read differently from Meta's guide: `completed` also ends the wait, and an `error` beside `not_started` stops at once with Facebook's reason
- **Needs:** T20.4a
- **Do:** the adapter of T20.4: who is logged in, start, send, finish, the status asked until Facebook has processed the video with a time limit, a lost finish never repeated; the wiring builds it for `--facebook` (B124, B125).
- **Done when:** the rest of T20.4's list: draft and scheduled with every field; a drop halfway goes on; a video Facebook refuses, with Facebook's own words; processing that never ends; a lost finish; a cancelled token says "run `reel connect --facebook` again"; another Page; no secret in any message; `make check` passes.

### T20.5 The documents
- **Status:** done (28 Dec, approved in the third review round)
- **Needs:** T20.4
- **Do:** `docs/setup.md` (both accounts, click by click, and rows in the troubles table); README decision 150 and a "changed by 150" note at decision 1; behaviours from B119; `docs/architecture.md` (the port, the two commands); `docs/posting-plan.md` (what is built, what stays a plan); `AGENTS.md`: the two commands, and that an agent asks the owner before every `reel export` and never runs `reel connect`.
- **Done when:** every message quoted in the guide is the real one; what is not proven is called not proven; `make check` passes.

### T20.6 The YouTube thumbnail, the language and the browser tab
- **Status:** done (28 Dec, by the main session at the owner's word, with no review round; the owner: "Youtube upload works so no need testing")
- **Needs:** T20.5
- **Do:** what the owner asked for after the first real upload (README 151): the thumbnail goes with the video, the video language is set, and the link opens in the default browser after the export (B126, B127).
- **Done when:** tested against the pretend server: the thumbnail only after the processing; a refused, late or lost thumbnail keeps the arrival; the record written before the wait; the language fields; the link opened, and no test opens a real browser; `make check` passes.

### Owner gate 20
- **Status:** open. YouTube: the owner logged in and exported `13-cherry-to-bean` as a draft on 28 Dec ("it works"). After T20.6 the owner said the YouTube upload works and needs no more testing. Still to try: a scheduled one, the login after 7 days (the project is External in Testing: Personal mode was not offered), and the rest of Facebook (a first Facebook draft, `06-third-cup-blessing`, arrived on 30 Dec)
- The owner makes the Google project and the Meta app with the guide, and runs `reel connect` for each.
- Then the owner exports one reel with a real voice take to both as drafts, then one scheduled, and checks the fields, the sound and the AI label. Once one is live (only after the paid ElevenLabs plan): a look at it logged out. After 8 days: YouTube once more.
- Nothing goes public before the paid ElevenLabs plan.
- Careful (the manager, 28 Dec): a scheduled reel goes public by itself at its time. Before the paid ElevenLabs plan, schedule the test far ahead (up to 28 days for Facebook) and delete it in YouTube Studio and Meta Business Suite before that time.
- To decide if Meta asks for it: where the public privacy policy page lives.

### Not in this step
- An approval list, weekly slots and automatic runs (they stay in [posting-plan.md](posting-plan.md)); posting the first comment, a Facebook thumbnail, view numbers, Instagram, TikTok.
- Making the sound stereo: only if Facebook refuses the mono test draft.

---

## Step 21: `reel insights` shows how the exported reels do

- **Status:** built (30 Dec, every task done and approved); owner gate 21 is open; committed 1 Jan 2027. Planned and started 30 Dec 2026 at the owner's word ("sure and use manager agent with builder and reviwer agent"), on its own branch, `step-21-insights`, made from `main`. Gates 17 and 20 are still open and do not block it.

**Goal:** `uv run reel insights` lists every reel that `reel export` sent, with its numbers from YouTube and Facebook. Before that, the post text becomes a strict `post.toml`, and `exports.json` keeps the video's id.

The owner, 30 Dec: "Now we have facebook page and Youtube channel connected. We need command to reels insights only reel that generated by ours application. Once we post to Youtube or facebook , we save the reel id. plus we need to change post.md to something more strict format like toml or yaml."

**Checked on 30 Dec, in the official docs and in the project (nothing was called with a login):**
1. **YouTube numbers.** `GET https://youtubeanalytics.googleapis.com/v2/reports` ([reference](https://developers.google.com/youtube/analytics/reference/reports/query)) needs the scope `yt-analytics.readonly`, and the page says `youtube.readonly` is now needed too (we have that one). `filters=video==<id>,<id>` takes up to 500 ids, `ids=channel==MINE`. The answer ends at the last day for which every asked metric is ready, so the newest days can be missing. [Metrics](https://developers.google.com/youtube/analytics/metrics): `averageViewDuration` (seconds), `averageViewPercentage` (leaves out looping), `shares`, `subscribersGained`, `views`, `likes`, `comments`. The Data API's `videos` list gives the view, like and comment counts and the privacy status with the login we have; a deleted video is missing from its answer.
2. **Facebook numbers.** `GET graph.facebook.com/v27.0/<video id>/video_insights` ([reference](https://developers.facebook.com/docs/graph-api/reference/video/video_insights/)) lists the permissions `read_insights` and `pages_manage_engagement`, and a Page token. Reel metrics, all totals to date (`lifetime`): `fb_reels_total_plays` (with replays), `blue_reels_play_count` (without), `post_video_avg_time_watched` (milliseconds, with replays), `post_video_likes_by_reaction_type`, `post_video_social_actions` (comments and shares), `post_video_followers`. Reach is left out: Meta removed several reach numbers in 2026.
3. **Keeping numbers.** YouTube's [policies](https://developers.google.com/youtube/terms/developer-policies) (III.E.4) allow keeping them as long as needed for a logged-in owner, if the login and that the video still exists are checked every 30 days.
4. **What is there.** `exports.json` holds the id only inside the link. Three exist: `13-cherry-to-bean` and `14-dark-roast-caffeine` (YouTube), `06-third-cup-blessing` (Facebook, sent 30 Dec, so a first Facebook export arrived). There are 21 `videos/*/post.md`, one in `profiles/coffee-bd/marketing/campaigns/2026-12-p11-hill-coffee/`, and 9 in `archive/`.

**Not proven, so gate 21 tests it:** that a Facebook draft keeps its id after it is published; what each place answers for a draft; that every Facebook metric above still answers.

**Decided in this plan:**
1. **`post.toml` replaces `post.md`.** TOML, as every other settings file; Python reads it without a new library. It holds the reminders, the Facebook text, the first comment, and YouTube's title, description and tags (a real list). An unknown name is an error. YouTube's limits and "each place needs only its own part" stay as they are. The engine reads only `post.toml`; when only a `post.md` is there, the message says so. `reel check` also checks a `post.toml` that is there; a missing one is no fault of a brief.
2. **The id is a field of its own** in each record of `exports.json`, and required.
3. **Only our reels:** the command asks only about ids in the `exports.json` files, never for a list of the channel or the Page.
4. **One new port, "insights",** separate from "channel" because it only reads, with a YouTube adapter, a Facebook adapter and a fake. No new library.
5. **What a row shows:** reel, place, state (draft, scheduled, public, deleted), views, average watch time in seconds and as a share of the reel, likes, comments, shares, new followers. One row per place, never a total over both, because they count views differently. A number a place does not give is shown as missing, never as 0. The share may be over 100%.
6. **The numbers are kept:** `videos/<id>/insights.json`, one entry per place, video and day; a second run on one day replaces that day's entry. When YouTube says a video is gone, its kept YouTube numbers are removed (point 3 above); a failed login or lost connection never removes anything.
7. **Each place alone:** one failing does not stop the other. Exit codes: 0 all read (also when nothing was exported yet), 2 something asked for is wrong, 3 a place failed.
8. **The logins:** `reel connect` asks for the new permissions and checks them. An old login still works for `reel export`; `reel insights` then says to run `reel connect` again.
9. **It only reads and costs nothing,** so an agent may run it without asking.

**Rules for every task here:** those of Step 20: the builder and the reviewer never call YouTube, Facebook or Google, and never read or print the real `.env`; local pretend servers stand in; tests use made-up videos; no secret in any message. One review per task, a second only for a blocking or should-fix finding.

**Numbers:** README decision 153; behaviours from B128, given out by the manager.

**Order:** T21.1 → T21.2 → T21.3 (as T21.3a → T21.3b) → T21.4 → T21.5 → T21.6 → owner gate 21.

**Behaviour numbers** (set by the manager on 30 Dec, so each task names its tests after them; T21.6 writes the rows in `docs/behaviour.md`, and B119 is updated there to name `post.toml`):
- B128 (T21.1): `post.toml` is read strictly: an unknown name, a wrong type or broken TOML (with its line) is named; a `post.md` alone is named as the old form; `reel check` checks a `post.toml` that is there.
- B129 (T21.2): each record of `exports.json` holds the video's id, and it is required.
- B130 (T21.3): `reel insights` asks only about the ids in `exports.json`; one row per place, never a total; a number a place does not give is missing, never 0.
- B131 (T21.3): the numbers are kept in `insights.json`, one entry per place, video and day; a second run on a day replaces it; a deleted YouTube video loses its kept YouTube numbers; a failure removes nothing.
- B132 (T21.3): each place runs alone; exit codes 0, 2, 3.
- B133 (T21.4): the YouTube numbers and the new YouTube permission in `reel connect`.
- B134 (T21.5): the Facebook numbers and the new Facebook permissions in `reel connect`.

**Details decided by the manager** (30 Dec, smallest option, from the plan):
- `post.toml` has `reminders` (a list of texts) and `first_comment` (a text) at the top, a `[facebook]` table with `text`, and a `[youtube]` table with `title`, `description` and `tags` (a list of texts). Every name is optional in the file; each place needs only its own table. Blank lines at the start and end of a text are dropped, as the old reader did; the inside stays exactly.
- `reel check` names a `post.toml` problem as an error in its list (a table that is there is checked whole); a missing `post.toml`, or a missing table, is no fault.
- The campaign file `profiles/coffee-bd/marketing/campaigns/2026-12-p11-hill-coffee/post.md` is not converted (T21.1 review): it is a marketing note (the post in a copy box, ready replies, a watch list), not the engine's format; the old reader fails on it, no engine code reads it, and `videos/11-hill-coffee/post.toml` holds that reel's post text. So T21.1 converts and proves 21 files, not 22. T21.6 makes sure no doc presents that note as the engine's format.
- A tag with a comma inside is refused (T21.1 review): before, a comma always parted two tags, and YouTube would refuse it only at sending.
- T21.6 says in the format's documentation that in `"""` texts a backslash starts an escape (T21.1 review).
- T21.2: `send` gives back the video's id and its link together; the record's new field is `video_id`, written before `link`; the thumbnail call is given the id, not the link. The three real files get one line each, `video_id`, taken from their links (`1173147952111543`, `-YhYB1EQTmQ`, `YVn3VtYMUgM`); the manager keeps copies of them first.
- T21.3: the run has two parts. First the files: a reel id that is not there, an `exports.json` or `insights.json` that cannot be read, or an exported reel whose page has no `[export]` id for that place stops everything with exit 2, and no place is asked (an `insights.json` that cannot be read is never written over). Then each place alone: anything that goes wrong when the place is asked (no login, an ended login, a login for another channel or Page, an old login without the new permission, a lost connection, an answer the place refuses) stops only that place, and the exit code is 3; the other place is still read and shown.
- T21.3: the port has two calls: who is logged in, and the numbers of a list of ids (one call per place, as YouTube takes up to 500 ids at once); it gives an answer for every id asked. A row's numbers: views, average watch time in seconds, likes, comments, shares, new followers, each missing when the place does not give it. The share of the reel is worked out by the engine: the average watch time over the reel's length, which the video inspector measures from the recorded build; missing when the build file is gone.
- T21.3: `insights.json` is a list of entries, each: place, video id, day (this Mac's date), the time it was read, the state and the numbers (a missing number is `null`). A second run on one day replaces that day's entry of that place and video. When YouTube says a video is deleted, every kept YouTube entry of that video id is removed and none is added; a deleted Facebook video keeps its entries (point 3 of what was checked is about YouTube only).
- T21.3: a reel sent twice (`--again`) gives a row for each video id. With nothing exported, `reel insights` says so and exits 0 without asking any place; `reel insights <id>` of a reel that was not exported does the same.
- T21.3a review: each recorded build is measured once, in the first part, before any place is asked; a build file that is gone gives a missing share; an error of the video inspector itself is not caught there and goes up (the command names it, T21.3b), so it stops the run before a place is asked and nothing is written. With two pages naming different ids for one place, that place fails (only coffee-bd exports; the owner decides if a second page starts).
- T21.3b: until T21.4 and T21.5 build the real adapters, the wiring's builder of each place's insights says "not built yet" as a tool that is not ready; the tests give the command fakes. An error that reaches the command (the video inspector's, or one no place caught) is named in one line with exit 3, as `reel export` does.
- T21.4, from the official pages read again on 30 Dec ([query](https://developers.google.com/youtube/analytics/reference/reports/query), [videos.list](https://developers.google.com/youtube/v3/docs/videos/list)): the state and the view, like and comment counts come from the Data API's `videos` list (`part=status,statistics`, at most 50 ids a request; an id missing from `items` is deleted), because they are current; shares, new followers (`subscribersGained`) and the average watch time (`averageViewDuration`, seconds) come from one Analytics report with `dimensions=video` and `filters=video==<ids>` (up to 500 ids; the page says a filter with several values may be added to the dimensions to give one row per video), with `sort=-views` and `maxResults` 200, so at most 200 ids a request. A video with no Analytics row has those three missing. The report runs from a fixed first day, 2026-12-01 (`reel export` was built in December 2026, so no exported reel is older), to today's date in UTC (that an end day ahead of Google's own day is taken is not proven; gate 21 shows it). States: `public` is public; `private` with a `publishAt` still ahead is scheduled; `private` otherwise is a draft; `unlisted` (we never send it) counts as public, as anyone with the link can watch it. The new permission is `yt-analytics.readonly`; `reel connect --youtube` asks for it and checks that Google's answer grants all three. Not on the pages, so the pretend server copies Google's usual error form and gate 21 tests it: the answer to a login without the permission (403, `insufficientPermissions` or `ACCESS_TOKEN_SCOPE_INSUFFICIENT`), and to the Analytics API not switched on (403, `accessNotConfigured` or `SERVICE_DISABLED`).
- T21.5, from the official pages read on 30 Dec ([video_insights](https://developers.facebook.com/docs/graph-api/reference/video/video_insights/), [Reels guide](https://developers.facebook.com/docs/video-api/guides/reels-publishing), [errors](https://developers.facebook.com/docs/graph-api/guides/error-handling)): the state comes from `GET /<video id>?fields=status` (the Reels guide: `publishing_phase.publish_status` is draft, scheduled or published; published is public); only an answer with code 100 and subcode 33 (the object does not exist) makes a video deleted, any other refusal is an error. The numbers come from one `GET /<video id>/video_insights?metric=...&period=lifetime` per video: views `fb_reels_total_plays` (with replays, as YouTube counts a Short's views), average watch time `post_video_avg_time_watched` (milliseconds, made seconds), likes the sum of `post_video_likes_by_reaction_type`, comments and shares from `post_video_social_actions`, new followers `post_video_followers`. When Facebook refuses the request as a whole with code 100 (a metric that is no longer valid; Meta removed Page metrics on 15 Jun 2026), each metric is asked alone, and one refused alone is missing. A value whose form is not understood is missing, never 0. Errors: 190 is an ended login ("run `reel connect --facebook` again"); 10 and 200 to 299 a missing permission (the login is from before `reel insights`: connect again); 4, 17, 32, 613 and 80001 are temporary; any other refusal is told in Facebook's words without secrets. The new permissions are `read_insights` and `pages_manage_engagement`; `reel connect --facebook` checks them with the three of step 20. Not on the pages, so gate 21 tests them: the form of the two map values (reaction and action names), what a draft answers, and that the code 100 and subcode 33 answer is what a deleted video gives.
- T21.5 review: both maps follow one rule, the safe one: a reaction or action that is not in its map is missing, and an empty map gives missing, never 0 (a real `{"like": 0}` stays 0); only the map form is read for reactions. When every metric is refused alone, the place has failed, in Facebook's words (code 100 is also Facebook's general "invalid parameter"). Gate 21 shows the real forms.
- The proof of the conversion is a throwaway script in the manager's scratchpad that reads each old file with the old reader (from git) and each new file with the new reader; it can be run again by the reviewer.

### T21.1 The post text becomes `post.toml`
- **Status:** done (30 Dec, approved in the second review round; 21 files converted and proven equal, the 21 old files kept in `archive/post-md/<id>/post.md`; the campaign note stays, see the manager's details)
- **Needs:** nothing
- **Do:** plan point 1. The new reader replaces the old one, `reel export` uses it, and `reel check` checks the file when it is there. Convert the 21 files in `videos/` and the one in `marketing/campaigns/` (that one turned out to be a marketing note and stays; see the manager's details). This one conversion may use a throwaway script outside the project. Prove for every file that the old reader and the new one give the same texts, character for character, before the old reader is removed. `videos/` is not in git, so first copy the 21 old files to `archive/post-md/<id>/post.md`, check the copies, and only then take the old ones away. A file that does not convert exactly stays and is reported.
- **Out of scope:** changing any text; the 9 files in `archive/`; `exports.json`.
- **Done when:** a test for every part, each missing, empty, misspelled or wrongly typed part, each YouTube limit at its edge, Bangla text and hashtags kept exactly, broken TOML named with its line; the 21 converted files are proven equal; `make check` passes.

### T21.2 The id in `exports.json`
- **Status:** done (30 Dec, approved in the first review round; the three real files each got their `video_id` line)
- **Needs:** T21.1
- **Do:** plan point 2: what `send` gives back holds the id and the link, and both are recorded. Fill in the id in the three real files from their links, and change nothing else in them.
- **Out of scope:** any reading of numbers.
- **Done when:** tests for both adapters, the fake and the record; the three real files are read by the engine; `make check` passes.

### T21.3 The command, with the fake
- **Status:** split into T21.3a and T21.3b (below)
- **Needs:** T21.2
- **Do:** plan points 3 to 7 and 9: the port, its fake and contract tests, `reel insights` and `reel insights <id>`, the rows, the kept numbers and the exit codes. The time comes from the clock port. The place's ids come from the page's `[export]`; a login for another channel or Page is refused, as in `reel export`.
- **Out of scope:** the real adapters, `reel connect`.
- **Done when:** each point has a test without a network, among them: a missing number is not 0, a failed place removes nothing, a second run on one day; `make check` passes.

Split on 30 Dec by the manager into T21.3a and T21.3b, because the whole was too big for one review (as T20.2 was). Together they do all of T21.3 above.

### T21.3a The numbers, with the fake
- **Status:** done (30 Dec, approved in the second review round)
- **Needs:** T21.2
- **Do:** the "insights" port, its fake and its contract tests; in the application: which ids to ask (only `exports.json`), the check of the files and the page's ids, each place alone with the login check, the rows, the kept numbers in `insights.json`, and the outcome with its exit code (B130, B131, B132). The time comes from the clock port.
- **Out of scope:** the command, the wiring, the real adapters, `reel connect`.
- **Done when:** each point of T21.3 has a test without a network, among them: a missing number is not 0, a failed place removes nothing, a second run on one day, a deleted YouTube video; `make check` passes.

### T21.3b The command
- **Status:** done (30 Dec, approved in the second review round)
- **Needs:** T21.3a
- **Do:** `reel insights` and `reel insights <id>` through the wiring and the CLI, run in the project folder as `reel status` is; the rows printed and the exit codes.
- **Out of scope:** the real adapters (T21.4, T21.5), `reel connect`.
- **Done when:** CLI tests without a network for both forms and the three exit codes; `make check` passes.

### T21.4 YouTube
- **Status:** done (30 Dec, approved in the second review round)
- **Needs:** T21.3
- **Do:** the YouTube adapter (point 1 of what was checked) and the new permission in `reel connect --youtube` (plan point 8). Read the official pages again for the exact request of several videos.
- **Done when:** tests against the pretend server: draft, scheduled, public, deleted, newest days missing, an old login without the permission, an ended login, the API not switched on in the Google project; no secret shown; `make check` passes.

### T21.5 Facebook
- **Status:** done (30 Dec, approved in the second review round)
- **Needs:** T21.4
- **Do:** the Facebook adapter (point 2 of what was checked) and the new permissions in `reel connect --facebook` (plan point 8).
- **Done when:** tests against the pretend server: draft, scheduled, public, deleted, one metric refused while the others answer, a missing permission, a cancelled token; no secret shown; `make check` passes.

### T21.6 The documents
- **Status:** done (30 Dec, approved in the second review round; two optional nits left in `docs/setup.md`: a doubled "Personal mode was not offered" in the 7-day part, and backticks inside a code span in one row of the message table)
- **Needs:** T21.5
- **Do:** README decision 153, `docs/behaviour.md`, `docs/architecture.md`, `docs/build-order.md`, `docs/posting-plan.md` (view statistics are no longer outside), `AGENTS.md` (the command, `post.toml`), every other place that names `post.md`, and `docs/setup.md`: the new permissions click by click. Also there: whether Google's documents offer a safe way out of the login that ends every 7 days (for example publishing the app without verification), with the link, and what is not proven.
- **Done when:** nothing current names `post.md` as the file to write; `make check` passes.

### Owner gate 21
- **Status:** open
- The owner switches on the YouTube Analytics API, runs `reel connect --youtube` and `reel connect --facebook` with the new permissions, then `uv run reel insights`.
- The three exported reels are there and nothing else. Once one reel per place is public (after the paid ElevenLabs plan): its numbers are compared with YouTube Studio and Meta Business Suite, and the Facebook reel is still found after it was published from a draft (seen on 2 Jan 2027 with #6: same id, now public, with numbers).

### Not in this step
- The curve of where viewers leave, automatic daily runs, using the numbers to choose topics, comments' text, Instagram, TikTok.

---

## Step 22: the reel's number on the thumbnail, and a thumbnail for Facebook

- **Status:** built (31 Dec); owner gate 22 is open; committed 1 Jan 2027. Planned and started 31 Dec 2026 at the owner's word ("create a task and trigger builder agent"). Built in the working tree of `step-21-insights`, because step 21 was not committed yet. Gates 17, 20 and 21 are still open and do not block it.

**Goal:** the thumbnail that `reel export` sends shows the reel's number, like `#6`, and goes to Facebook as well as YouTube.

The owner, 31 Dec: "I would love to add Reel ID like #1 to the somewhere on the Thumbnail like on bottom right or somewhere", then "Can we sent facebook the thumbnail ?".

**Checked on 31 Dec, in the official docs (nothing was called with a login):**
1. **Facebook.** The [Reels guide](https://developers.facebook.com/documentation/video-api/guides/reels-publishing) says "Add a custom cover photo for your reel" and links to [`POST /<video id>/thumbnails`](https://developers.facebook.com/docs/graph-api/reference/video/thumbnails/): `source` (an image file, required) and `is_preferred` (`true` makes it the one shown), at most 10 MB, best in the video's own shape. The permissions listed for it: `pages_read_user_content`, `pages_manage_engagement`, `pages_show_list`. Our login checks the last two, not the first.
2. **YouTube.** [`thumbnails.set`](https://developers.google.com/youtube/v3/docs/thumbnails/set) takes a JPEG or PNG of up to 50 MB (2 MB before September 2026).

**Not proven, so gate 22 tests it:** that Facebook takes a cover on a draft or scheduled reel, that it shows it, and whether `pages_read_user_content` is really needed.

**Decided in this plan:**
1. **The number** is the one at the start of the video folder's name: digits, then a hyphen. Zeros in front are dropped (`06-third-cup-blessing` is `#6`) and the digits stay as they are (`#6`, not `#৬`). A name without one (`coffeehouse`), or with the number 0, gets no number, and that is no fault.
2. **The look:** a pill at the top right, not the bottom right, where YouTube may put the video's length. Its font, text colour, background and padding are the page's `[text]` label settings. The new optional table `[thumbnail_number]` in `settings.toml` holds only `size` (of the text), `from_right` and `from_top` (the space between the pill and the frame's edges), whole pixels of the finished frame. A page without the table gets no number: its thumbnail is sent as before. coffee-bd gets the table: `size = 140`, `from_right = 60`, `from_top = 60`.
3. **Only on the thumbnail.** The painted picture and the video are never changed. The numbered picture is a new file, `output/<id>-thumbnail.png`, the first scene's picture filling the page's frame (1080 x 1920 for coffee-bd) with the pill on it. Each export writes it again.
4. **The owner's `input/thumbnail.png` wins** and is sent exactly as it is, with no number.
5. **When it is made:** after every check has passed and before anything is sent. A refused export writes no picture. A font that is missing is one of the check's problems. A picture that cannot be made stops the export before any upload (exit 3).
6. **One new port, "thumbnail maker",** with one call: put this text on this picture and write the result. The adapter is in `adapters/pillow/` and uses the pill and the frame-filling that are already there; with a fake and a contract test. Not a part of the renderer port, because the export needs nothing else of it. No new library.
7. **Facebook gets the thumbnail too,** the same file as YouTube, for every page. It goes after `exports.json` is written. `send` has already waited until Facebook processed the video, so there is no second wait. One request, `multipart/form-data` built with Python's built-in parts, the token in the header.
8. **No picture at all** is now refused before any upload for Facebook too, as for YouTube.
9. **A thumbnail that fails** on either place keeps the arrival, exits 1, says why, and names the picture and the place to set it by hand: YouTube Studio or Meta Business Suite. Each place alone, as before.
10. **The permission:** `reel connect --facebook` keeps checking its five permissions, because the sixth was not proven to be needed (2 Jan 2027: Meta's permissions page lists it as needed by `pages_manage_engagement`, so the guide now asks for all six). `docs/setup.md` tells the owner to tick `pages_read_user_content` as well, and says why. When Facebook refuses the thumbnail for a missing permission, the message names it. An old login still works for the export itself.

**Rules:** those of Step 20: the builder never calls YouTube, Facebook or Google, never runs `reel export` or `reel connect`, and never reads or prints the real `.env`; local pretend servers stand in; tests use made-up videos; no secret in any message.

**Numbers:** README decision 154; behaviours B135 to B137:
- B135: the thumbnail shows the reel's number when the page has `[thumbnail_number]` and the folder's name starts with one; the painted picture is unchanged; the owner's own thumbnail is sent as it is; a refused export writes nothing.
- B136: Facebook gets the thumbnail after the record is written, as the preferred one; no picture at all is refused before any upload.
- B137: a thumbnail Facebook refuses, or a lost connection there, keeps the arrival, exits 1 and says what to do, with no secret in the message.

### T22.1 The number, the Facebook thumbnail and the documents
- **Status:** done (31 Dec, by the builder at the owner's word; read by the main session, with no reviewer round; one fix after it: the picture is sent to Facebook as the kind its name says, not always as PNG)
- **Needs:** T21.6 (built, not committed)
- **Do:** plan points 1 to 10. In the documents: README decision 154, with a "changed by 154" note at 151; the rows B135 to B137 in `docs/behaviour.md`, and B126 made true again; `docs/architecture.md` (the port, the channel's row, the export command, the new output file); `docs/setup.md` (the thumbnail part, the Facebook permissions, the files table, the troubles table); `docs/build-order.md` if it lists the steps; `docs/posting-plan.md` and `AGENTS.md` where they speak of the thumbnail; the settings documentation wherever the other tables of `settings.toml` are described.
- **Out of scope:** the number inside the video; a number on `input/thumbnail.png`; changing thumbnails already sent; `reel connect`; Instagram and TikTok; committing.
- **Done when:** tests for the number of a name (`06-...`, `14-...`, `100-...`, no number, `0-...`, Bangla digits, digits with no hyphen); the pill is inside the frame at the top right and the rest of the picture is unchanged; a picture smaller than the frame; a page without the table; the owner's own picture; a missing font; nothing written on a refusal; the Facebook request seen by the pretend server (the picture's bytes, `is_preferred`, the token only in the header), a refusal, a missing permission, a lost connection, one place failing alone; the contract test on the fake and the real adapter; the documents quote the real messages and call what is not proven not proven; `make check` passes.

### Owner gate 22
- **Status:** open
- The owner exports one reel to Facebook as a draft and looks: does the cover show the number? If Facebook refuses, the message says why. The first try may need a new token with `pages_read_user_content` and `reel connect --facebook`.
- The owner looks at `output/<id>-thumbnail.png` and says whether the size and the place of the number are right (three numbers in the page's `settings.toml`).
- On YouTube the same with one reel, when one is exported anyway.

---

## Step 23: `reel detail` shows one reel as a page

- **Status:** built 1 Jan 2027, committed 2 Jan; owner gate 23 is open. Planned and started 1 Jan 2027 at the owner's word ("Yes to all"), on its own branch, `step-23-detail-page`, made from `step-21-insights`. Gates 17, 20, 21 and 22 are still open and do not block it. The last run of `reel detail` on the five reels of gate 23 (13:13) exited 0 each time, every address in the pages points at a file that is there, every link inside a page finds its place, and no other file changed.

**Goal:** `uv run reel detail <id>` writes `videos/<id>/detail.html` and opens it in the browser: a fixed top area and six tabs, one of them the storyboard, a card per scene (seven tabs at first; changed by the owner on 1 Jan, below). The research behind it stays on this Mac: `reports/Dashboard for a console app.md` and `research_notes/Dashboard for a console app/current_app.md` (which file feeds which tab).

**Decided with the owner (README 155):** local only, every action is a command, a command may open a local page; Jinja2; seven tabs, then six (below); start after steps 21 and 22 were committed.

**Changed by the owner after seeing the pages (1 Jan 2027):** "I think Storyboard should be on its on tab. Where Each scene as a card like scene. If picture is drawn then picture otherwise its prompts will be there. Then Script, then voice (if any) so voice and picture tab is no longer needed. in that way it will be organize by scene." The new plan (task T23.5):
- S1. **Six tabs,** in this order: Overview, Storyboard, Script, Video, Review, Post. The line of steps in the top area stays as it is (Pictures and Voice are still steps of the work).
- S2. **Storyboard:** one card per scene, in scene order, read from top to bottom: (a) the picture when it is made or supplied; otherwise its prompt, the scene's picture description from the brief, marked in words as "not painted yet", with the backup description under it when there is one; a supplied picture that is missing says which file is expected; a picture that was made and is gone says so and shows the prompt too; a scene that changes in steps shows its changed pictures in order, and the description of each change that is not painted yet. (b) The script: the line, large enough to read easily, and the spoken text only when it differs from the line; labels, sounds and the other fields of the scene small, below it. (c) The voice, if there is one: the player, its length, and real take or draft; without a voice, one quiet line, no empty player. (d) The scene's flags and review fixes, where they are seen at once. (e) Folded away (an HTML `details`): the prompt of a picture that is made, the other options and the check's answers. Nothing the Pictures and Voice tabs showed is lost; it moves into the card.
- S3. **A reel never built** (`sample`) has a full storyboard from its `brief.md`: every card with its prompt and line. When the brief is out of date, the cards show what the last run used, with one sentence that says so; a scene that is only in the new brief is not mixed in.
- S4. **The top of the Storyboard tab:** one short part with the voice take file and what was said once for the whole Pictures or Voice tab (such as the command that paints the pictures).
- S5. **Play from here** stays on a card when the reel has times: it opens Overview, where the player is, and starts at that scene. The browser's Back button returns to the storyboard.
- S6. **Overview:** the player, and a short list of everything to look at (warnings, flags, review fixes), each with a link to its scene's card or to its tab. With nothing to look at, it says so.
- S7. **Script:** the title, page and style, all lines one after the other so the whole text can be read in one go, the facts, and the warnings. The fields of each scene are in the cards, so they are not repeated here.
- S8. **Cards are comfortable to read:** as many columns as fit, at least about 300 px each, portrait pictures whole and not cropped. The value's and the template's parts that nothing uses any more are taken out.
- What stays: only reading, states as a mark and a word, escaped text, relative addresses, no internet, light and dark, keyboard tabs, the page's language on the reel's own text.

**Decided in this plan:**
1. **Three parts.** The application collects a reel's details into one plain value (in the domain). A new port, "reel page", with one call, turns that value into the page's text; its adapter is in `adapters/jinja/`, with a fake and a contract test. The wiring writes the text with the project files port (README 33) and opens it, as `reel export` opens its links. The template decides nothing about a reel: every state, count, next step and time arrives in the value.
2. **Only reading.** The command asks no tool and no place, needs no login, and writes only `detail.html`. It measures nothing with ffmpeg.
3. **The top area:** the id and title; the voice (real take, or "DRAFT VOICE (never post)" when the page has a `[voice_take]` and a scene's voice was not cut from it; neither on a page without `[voice_take]`); a line of steps with their state; one sentence on where the reel is; the next command with a Copy button; when the page was written.
4. **The next step,** the first that fits: never built or not finished: `uv run reel make videos/<id>/brief.md`; out of date: the same; finished with a draft voice: save the take as the page's take file, then the same; finished, real voice, no `post.toml`: write `post.toml`; not sent: `uv run reel export <id> --youtube --facebook`, only the places the page has an id for; sent: `uv run reel insights <id>`. A page without `[export]` ends at "finished".
5. **States,** always a mark and a word, never colour alone: done; done, with the count of flags; not run yet; not needed; out of date. Tabs stay in place when empty, and say in one sentence why and which command fills them. "Not ready" from the art review is calm, not red.
6. **Out of date** means the brief now differs from the job's copy. A `brief.md` that cannot be read is told in the Script tab, and the rest is still shown from the job.
7. **The storyboard** (its own tab since S1; in Overview at first): one card per scene, as S2 says, with its seconds. "Play from here" starts the player in Overview at the scene (S5). The times are worked out as the timeline does (last spoken word plus the profile's tail; one shared function, not a copy). Without a voice for every scene, or without a readable profile, there are no times and no jump. They belong to the recorded build only.
8. **A stopped run:** the page says the reel is not finished and that no reason is saved. It does not show `error.log`, because an old one can mislead. Step 24 changes this.
9. **One broken file never hides the rest:** a `post.toml`, `exports.json` or `insights.json` that cannot be read is told in the Post tab. A `job.json` that cannot be read stops the command.
10. **Files of the page:** relative addresses, escaped for the browser. A file the job names and that is gone is said in words, never a broken picture. The page loads nothing from the internet. Styles and the few lines of script are in the template's folder and end up inside the page. Without script, all tabs show one under the other.
11. **Text is always escaped** (Jinja2's autoescape), and a name missing in the template is an error (`StrictUndefined`). Any language: Bangla lines and English words on one page.
12. **Exit codes:** 0 written and opened (also when the browser did not open: the path is printed), 2 no such reel, 3 an error, such as a broken `job.json`.
13. **One new import rule:** only `adapters/jinja` imports Jinja2, as for Pillow.

**Not in this step:** a server, buttons that start something, live progress, a page over all reels, why a run stopped (step 24), a nicer `reel status` (planned as step 25; `reel list` took its place on 2 Jan), small copies of the pictures.

**Numbers:** README decision 155; behaviours B138 to B143:
- B138 (T23.1, T23.5): the details of a reel are collected only from its files and its page; every state of point 5, the voice of point 3, and the next step of point 4.
- B139 (T23.1, T23.5): the scene times add up as in the video; no times when a voice or the profile is missing.
- B140 (T23.1): one file that cannot be read is told in its tab and hides nothing else; a broken `job.json` stops the command.
- B141 (T23.2, T23.5): the page has the top area and the six tabs (Overview, Storyboard, Script, Video, Review, Post) for a reel in any state, with a storyboard card per scene and each state as a mark and a word.
- B142 (T23.2): every text is escaped, every address is relative and escaped, a file that is gone is said in words, and nothing is loaded from the internet.
- B143 (T23.3): `reel detail <id>` writes only `detail.html` in the reel's folder, opens it, and exits 0, 2 or 3.

**Rules for every task here:** tests use made-up videos; nobody runs `reel make`, `reel export` or `reel connect`, or changes a real reel's files. Running `reel detail` on a real reel is fine from T23.3 on.

**Details decided by the manager (1 Jan 2027, the owner's rule: small and medium details are the manager's):**
- D1. T23.1 is split in two for one review each: T23.1a (the top of the page) and T23.1b (the storyboard and what each tab holds).
- D2. **The line of steps** is Script, Pictures, Voice, Video, Review, Post, Sent. Pictures covers the Pictures, Changes and Motion stations; Video covers Render and Check. A step is done when `reel status` would list its stations as done (the same function, not a copy); a step half made is "not run yet", and its tab still shows what is there. Script's count is the brief's warnings; every other count is the flags of its stations.
- D3. **Not needed:** Post and Sent on a page without `[export]`. (Review is never "not needed": every page must name an art reviewer, so it only happens with D8.)
- D4. **Out of date** is told on the Script step; the other steps keep what the job recorded. The Script tab shows the `brief.md` of now when it can be read, and says the last build used an older copy.
- D5. **Finished** means the job has a Render and a Report record. **Sent** means `exports.json` has a record of the current build (the Render record's file). The export command names only the places the page has an id for and that have no record of this build; when none is left, the next step is `reel insights`.
- D6. **The voice label** looks only at scenes with a voice record: "real take" when every scene of the brief has one cut from the take; "DRAFT VOICE (never post)" when any is not cut from it (page with `[voice_take]` only); no label when no scene has a voice yet. The next step for a draft says whether the take file is already there.
- D7. A next step has a sentence and, when there is one, a command. "Write `post.toml`" and "nothing left: the reel is finished" have no command. A `post.toml` that cannot be read makes the next step "fix `post.toml`", with `uv run reel check videos/<id>/brief.md`.
- D8. **A profile that cannot be read** is said in the top area with its problems; the page then has no times and no voice label, Review, Post and Sent are treated as the page had none of them, the sentence on where the reel is never says "finished", and the next step is "fix the page's profile", with `uv run reel check videos/<id>/brief.md` (review of T23.1a).
- D9. **Addresses** are kept relative to the video's folder. A supplied picture found in the page's theme or `shared/` gets an address that starts with `../../`, which works because `detail.html` sits in `videos/<id>/`.
- D11. An `exports.json` that cannot be read makes the next step "fix `exports.json`", with no command, because the record of what was sent must be mended by hand before any send; Sent then shows "not run yet".
- D12. A page with `[export]` that names no channel id ends at "it cannot be sent", with no command. Sent is done once any place has a record of the current build; the next step names the places still to go.
- D13. **Times and the jump:** a card has its start and seconds when every scene of the job has a voice and the profile can be read; a click jumps the player only when the build's video file is there too.
- D14. **Times of day** (sent, scheduled, read, and when the page was written, `YYYY-MM-DD HH:MM`) arrive as text in this Mac's time; a number a place did not give stays empty in the value and is shown as `-`, never 0 (as `reel insights`).
- D15. **The command that paints the pictures** is `uv run reel make --pictures-only videos/<id>/brief.md` (in the Pictures tab at first, at the top of the Storyboard tab since S4); every other empty tab that a build fills names `uv run reel make videos/<id>/brief.md`.
- D16. **A video older than its voice** (review of T23.1b): when the job has a Render record and a scene's voice record is not the one that video was made from (the rule `reel export` uses, shared), the Video step is "out of date", the sentence on where the reel is says the video was made from an older voice, the next step is `uv run reel make videos/<id>/brief.md`, and the storyboard has no times and no jump. The voice label still tells the voice records (D6).
- D17. T23.2 is split in two for one review each: T23.2a (the port, the adapter, the frame, the top area and the storyboard) and T23.2b (the six tabs' contents).
- D18. **The port** "reel page" has one call: the value in, the page's text out. Its fake returns a short plain text that names the reel, so tests of the command do not depend on the template. The contract test runs against both.
- D19. **Files of the template** sit in `src/reelfactory/adapters/jinja/templates/`: the page, its styles and its script, put inside the page by the template, so `detail.html` is one file that needs nothing else. The chosen tab is kept as `#tab-<name>` in the address.
- D20. **The page's language** (review of T23.2a): the value carries the `language` of the page's `settings.toml` (none when the profile cannot be read), and the template marks the reel's own text (title, lines, spoken text, post text) with it, so a browser and a screen reader treat Bangla as Bangla. The engine's own words stay English.
- D21. T23.5 is split in two for one review each: T23.5a (the value: the cards, the Storyboard's top part, Overview's list, the Script tab's lines, and the Pictures and Voice parts taken out) and T23.5b (the page). T23.4's documents wait for it, so they describe the final page once (the coordinator's order, 1 Jan).
- D22. **The spoken text** shows on a card only when it is not the same text as the line (compared as written, spaces at the ends left out).
- D23. **Overview's list** (S6) links a warning, a flag or a fix of a scene to that scene's card; one of the whole video to its tab: a warning to Script, a flag of Render or Check to Video, of Review to Review, of Pictures, Changes, Motion or Voice to the Storyboard.
- D24. **Play from here** (S5) goes to `#tab-overview` with the scene's start in the address, as one step of the browser's history, so Back returns to the card.
- D25. **Which brief the cards show** (S3): the job's copy when there is a job, else `brief.md`; a `brief.md` that cannot be read and no job leaves no cards, and the tab's sentence says why. The Script tab keeps D4 (the `brief.md` of now, with its note).
- D26. **Overview's links for the rest** (T23.5a): a whole-video flag of Intake or Validate links to Script, of Report to Video; a fix that names a scene the brief lacks links to Review. A scene shows one changed picture per change the brief describes.
- D27. **The tab bar is part of the fixed top area** (seen in the real pages, 1 Jan): choosing a tab shows it from its start with the tabs in view; a card link scrolls to the card below the fixed area. Cards in a row keep their own height, and the changed pictures of a scene sit small, side by side, under its first picture.
- D10. The Post tab shows the newest entry of `insights.json` for each place and video, as `reel insights` keeps them.

**Flagged for the owner (review of T23.1a, not part of this step):** an `exports.json` that is there but is not UTF-8 text is taken by `reel export` as no record at all, so a send would write over it and the earlier records would be lost. A small later task could make `reel export` refuse it, with the reader T23.1a shared. Rare: the engine writes that file itself.

**Order:** T23.1a → T23.1b → T23.2a → T23.2b → T23.3 → T23.5a → T23.5b → T23.4 → owner gate 23. (T23.4 was built and reviewed on 1 Jan before the owner's change; it is finished again after T23.5.)

### T23.1a The top of the page
- **Status:** done (1 Jan 2027; approved in the third review round)
- **Needs:** nothing
- **Do:** plan points 2 to 6, 8 and 9 (for `job.json` and `brief.md`), with D2 to D8: the value in the domain (which reel, the voice label, the line of steps, the sentence on where the reel is, the next step, when the page was written, the profile's problems) and the function that fills it in the application, from the job store, the project files port and the clock. Use the readers that exist (`read_brief`, the profile loader, the export records, `reel status`'s rule for a done station) and share the rule for a draft voice with `reel export` instead of copying it.
- **Out of scope:** the storyboard and the tabs' contents (T23.1b), HTML, the port, the command, Jinja2.
- **Done when:** tests (B138, B140) for a reel never built, stopped after the voice, finished with flags and a draft voice (take file there and not there), finished with a real take, sent to one of two places, sent to both, out of date, a page without `[voice_take]`, without `[export]`, without an art reviewer, a profile that cannot be read, a `brief.md` that cannot be read, a broken `job.json` (stops), a broken `post.toml` and a broken `exports.json` (told, the rest shown); `make check` passes.

### T23.1b The storyboard and the tabs' contents
- **Status:** done (1 Jan 2027; approved in the second review round)
- **Needs:** T23.1a
- **Do:** plan points 7, 9 and 10 (the files), with D9 and D10: the storyboard's cards and what the Script, Pictures, Voice, Video, Review and Post tabs hold, added to the same value; each file the page shows as an address relative to the video's folder with whether it is there. Share the rule for a scene's length with the timeline instead of copying it. An empty tab carries its one sentence: why, and which command fills it.
- **Out of scope:** HTML, the port, the command, Jinja2.
- **Done when:** tests (B139, B140) for the times adding up as the timeline's, no times without a voice for every scene or without a readable profile, supplied pictures (in the video, the theme and `shared/`), a changing scene, with numbers, a build file that is gone, each of `post.toml`, `exports.json` and `insights.json` missing and broken, and every empty tab's sentence; `make check` passes.

### T23.2a The page: its frame, top area and storyboard
- **Status:** done (1 Jan 2027; approved in the second review round)
- **Needs:** T23.1a, T23.1b
- **Do:** plan points 1, 5, 7, 10, 11 and 13, with D17 to D19: `uv add jinja2`, the port, its fake and contract test, the adapter in `adapters/jinja/` with its template, styles and script, and the new import rule. The page's frame: the fixed top area, the Overview tab with the storyboard and the player, and the seven tabs, each tab showing its empty sentence when the value has one. The tabs work with the keyboard (the W3C tabs pattern) and the chosen tab is kept in the address; without script, all tabs show one under the other. Readable in light and dark.
- **Out of scope:** the contents of the Script, Pictures, Voice, Video, Review and Post tabs (T23.2b); the command; any other library; a build step for styles or script.
- **Done when:** tests (B141, B142) draw the page for a reel never built, a stopped one and a finished one, and read it back with Python's own HTML reader: the top area, seven tabs, cards, every state as a mark and a word, escaped text (a line with `<script>`), Bangla, addresses with spaces and `#`, a missing picture in words, no address that starts with `http`; the built package holds the template; `make check` passes.

### T23.2b The page: what the six tabs show
- **Status:** done (1 Jan 2027; approved in the second review round)
- **Needs:** T23.2a
- **Do:** the Script, Pictures, Voice, Video, Review and Post tabs of the template, each showing everything its part of the value holds (T23.1b), with a file that is gone said in words and a "not ready" review told calmly.
- **Out of scope:** the command; any other library; any change to the value.
- **Done when:** tests (B141, B142) draw a page for each state of T23.1 and read it back: every tab's contents, marks with words, escaped text, Bangla, addresses with spaces and `#`, a missing file in words, no address that starts with `http` except the links of sent videos; `make check` passes.

### T23.3 The command
- **Status:** done (1 Jan 2027; approved in the first review round; run on the five reels at 12:16-12:17, every address found, no other file changed)
- **Needs:** T23.2b
- **Do:** `reel detail <id>` through the wiring and the CLI, run in the project folder as `reel export` is; plan point 12.
- **Done when:** CLI tests with a pretend browser for the three exit codes, a browser that does not open, a second run that replaces the page, and that no other file changed; `make check` passes; the command was run on `sample`, `41-cafe-coffee-at-home`, `33-hundred-kilo-pickers`, `06-third-cup-blessing` and `14-dark-roast-caffeine`, and every address in the five pages points at a file that is there.

### T23.4 The documents
- **Status:** done (1 Jan 2027; built and reviewed twice before the owner's change, then brought up to the six tabs and approved in the second review round)
- **Needs:** T23.3, T23.5b
- **Do:** `docs/behaviour.md` (B138 to B143), `docs/architecture.md` (the port, the command, `detail.html`, the import rule), `AGENTS.md` (the command: it only reads, so an agent may run it; the library list; the decision numbers), `README.md` where the commands are listed, and `docs/setup.md` if it lists them.
- **Also (two nits of the review of T23.3, taken here so they are reviewed once):** the places are named YouTube and Facebook in the page's sentences, not by their lowercase values; and the write's error message blames the write only for a write fault. And two nits of the last review of T23.5b: a card's room for the fixed top only when script runs (as the top area itself), and the test of the load handler's `once` checks that handler's own text.
- **Done when:** every document that lists the commands names it; `make check` passes.

### T23.5a The storyboard as its own tab: the value
- **Status:** done (1 Jan 2027; approved in the second review round)
- **Needs:** T23.3
- **Do:** S1 to S4, S6 to S8 and D22 to D25 in the value and the application: each card holds what S2 names (picture or prompt with its backup, a supplied file expected, a made file gone, the changed pictures and the descriptions of changes not painted; the line, the spoken text when it differs, the scene's other fields; the voice with its length and take or draft; flags and fixes; the prompt, the other options and the answers to fold away); a reel never built gets its cards from `brief.md`; the Storyboard's top part (the take file, the command that paints); Overview's list of things to look at with where each links; the Script tab's lines one after the other. The Pictures and Voice parts of the value go, with what only they used.
- **Out of scope:** the template (T23.5b), the command, docs.
- **Done when:** tests (B138, B139, B140) for a card of each kind in S2, a reel never built, an out-of-date brief with a scene only in the new one, a `brief.md` that cannot be read with and without a job, Overview's list and its links, the Script tab's lines, and the times as before; `make check` passes.

### T23.5b The storyboard as its own tab: the page
- **Status:** done (1 Jan 2027; approved in the second review round, reopened by the manager after the real run at 12:57 for two faults seen in the pictures of the real pages, fixed and approved again in two short rounds; its last real run and pictures are the final run after T23.4)
- **Needs:** T23.5a
- **Do:** S1, S2, S5, S6, S8 and D24 in the template: six tabs in their order, the cards (folded parts as HTML `details`), Play from here to Overview with Back returning, Overview's player and list, the Script tab's lines, cards in as many columns as fit (at least about 300 px) with portrait pictures whole; the Pictures and Voice templates go.
- **Out of scope:** the value, the command, docs.
- **Done when:** tests (B141, B142) draw the page for each state and read it back: six tabs in order, a card per scene with each part of S2, no empty player, the list with its links, escaped text, Bangla, addresses, nothing from the internet; `make check` passes; the manager runs `reel detail` on the five reels again, checks every address, and looks at the Storyboard tab of `sample`, `41-cafe-coffee-at-home` and `14-dark-roast-caffeine` in pictures from headless Chrome (outside the project).

### Owner gate 23
- **Status:** open
- The owner runs `uv run reel detail 14-dark-roast-caffeine` and clicks through the six tabs, then the same with `sample` (never built), `41-cafe-coffee-at-home` (stopped), `33-hundred-kilo-pickers` (a draft with flags) and `06-third-cup-blessing` (supplied pictures, sent to Facebook). In Chrome; Safari is not proven.
- Then the next two reels are made with the page open. What the owner still looks up in Finder, `report.md` or `job.json` is missing from the page.

---

## Step 25: `reel sync` and `reel list` show every reel, and `reel export next` sends the next one

- **Status:** planned and started 2 Jan 2027, at the owner's word ("sure go ahead and call builder agent with review agent together to complete the feature"); built the same day, every task done and approved, not committed; owner gate 25 open. It takes the place of the "nicer `reel status`" that was step 25, and comes before step 24 (saving how each run ended).
- **Branch:** `step-25-reel-list`, made from `step-23-detail-page` after step 23 was committed. Gates 17, 20, 21, 22 and 23 do not block it.

**Goal:** one list of our reels by number: what is published, when, with which numbers, how far the others are, and which one goes out next.

**The owner, 2 Jan:** "What it does is just export one video at a time, and that is no sequence. What I want is that internal tracking." Then: "two command one for sync. It fetch fresh data from Youtube and facebook and a flag --sync that also do the same work. It saves into the cache." Then: "skip three enemies, fix both titles [...] export next only export one reel. there should be a flag if provided then next video only be shown".

**The commands:**

| Command | What it does | Internet |
|---|---|---|
| `reel sync` | reads YouTube and Facebook, matches their videos to our reels, saves the result | yes |
| `reel list` | shows the list from what was saved, and the next reel | no |
| `reel list --sync` | does the same sync first, then shows the list | yes |
| `reel export next --youtube --facebook [--at "..."]` | sends one reel, the next one | yes |
| `reel export next ... --show` | shows which reel that is and what would be sent, and sends nothing | yes |

**Checked on 2 Jan 2027:**
1. **The channel.** The public playlist "Coffee" (`PLYGJFpw72Qnw`) holds 14 videos: reels 1 to 9 and 11 to 14, and `coffeehouse`. We recorded three sends: #14 (live), #13 (that video is deleted; the live one was uploaded by hand) and #6 (a Facebook draft only). So most of what is public is unknown to us.
2. **The titles.** All 14 are equal, character for character, to the YouTube title of exactly one `post.toml`, after two fixes made that day at the owner's word: `07-camera-test/post.toml` moved to `archive/post-toml/07-camera-test/` (it had the title of `07-coffee-height-myth`), and `coffeehouse` got a `post.toml` with the text it has on YouTube. Three folders hold a coffeehouse reel; which build is the public one is not known.
3. **YouTube.** [`playlistItems.list`](https://developers.google.com/youtube/v3/docs/playlistItems/list): at most 50 a page, and the permission we have (`youtube.readonly`) is enough. [`contentDetails.videoPublishedAt`](https://developers.google.com/youtube/v3/docs/playlistItems) is the day the video was published; `snippet.publishedAt` is only the day it was added to the playlist. Not written there: what a private or scheduled video looks like in the list.
4. **Facebook.** The [Reels guide](https://developers.facebook.com/documentation/video-api/guides/reels-publishing) gives `GET /<page id>/video_reels` for the published reels, with the id and the description in its example; the [reference page](https://developers.facebook.com/docs/graph-api/reference/page/video_reels/) says the edge cannot be read. Paging and the field for the day are not written in either. So Facebook comes after YouTube, and its task starts by reading the documents again.
5. **The Facebook login** is too old for numbers (`read_insights` is missing, seen that day). The owner runs `reel connect --facebook` before gate 25.
6. **The next reels.** #15, #16, #17 and #18 have a video made from the real take and a `post.toml`. #19 and #20 have a draft voice. #10 (three enemies) has no folder in `videos/`.

**Decided in this plan:**
1. **Which videos are read.** YouTube: the page's playlist, named once in `[export]` as `youtube_playlist_id`, plus the ids in `exports.json` (a draft is not in the playlist). Facebook: the Page's reels, plus those ids. This changes "never for a list of the channel" (README 153): reading the list is now allowed, and a video that is not ours is only named, never kept in a reel.
2. **Matching.** A video whose id is already in an `exports.json` belongs to that reel. Any other is matched by its exact text: on YouTube the title with `youtube.title`, on Facebook the description with `facebook.text`, after the same Unicode form (NFC) and without blank edges. Nothing is guessed: a video that fits no reel, or more than one, is named with what to fix, and changes nothing.
3. **A match is kept** in the reel's `exports.json`, as a record that says it was found on the channel, not sent by us, so no build is known. It is a lasting record, not a cache. From then on `reel insights`, `reel detail` and the check against sending twice know this reel. A record is never removed by a sync.
4. **The cache** is one file, `videos/channels.json` (git ignores it): for each place the time of its last good sync, and for each video its id, text, link, published date, state and numbers. It can be deleted; `reel sync` makes it again. The day's numbers also go into `insights.json`, through the code `reel insights` has, so the history goes on.
5. **Each place alone.** One that fails keeps its old part of the cache, and the list says how old it is and what to do. Exit codes as in `reel insights`: 0, 2 a file or setting is wrong, 3 a place failed. `reel list --sync` still shows the list when a place failed, and ends with 3.
6. **The list** holds the reels of a page with `[export]`, sorted by number (the digits the folder's name starts with, README 154). Each row: number, reel, status, published date, views, likes, comments. A reel on both places has one line for each, never a total (B130). A missing number is shown as missing, never as 0. The list reads our own files fresh each time; only what the places said comes from the cache.
7. **The status** is the first that fits: published, scheduled (with its time), draft waiting on the place; else what the reel needs next: script, pictures, voice take, video, post text; else ready to publish. It uses the rules of `reel detail` and `reel export` (draft voice, out of date), shared and not copied. A deleted video does not count as published.
8. **Several folders with one number.** When one of them is on a channel, the number is done. Otherwise the one with a `post.toml` stands for the number; with none or several, all are shown, and the number cannot be next until one is chosen. Folders left out are named in one line under the list (today `01-bitter-coffee`, `07-camera-test`, `16-changes-test`, `16-effects-test`). A reel without a number is shown only when it is on a channel, at the end, and is never next.
9. **The next reel** is the lowest number with nothing published, scheduled or waiting as a draft: on any place for `reel list`, on the places asked for `reel export next`. A number without a folder is no reel, so #10 is skipped without a setting, as the owner wants. When the next reel is not ready, the list says what it needs and also names the first one that is ready.
10. **`reel export next`** sends one reel, never more, with every check `reel export <id>` has. It syncs the asked places first, because a reel uploaded by hand since the last sync must not go out twice; when that sync fails, nothing is sent. When the next reel is not ready it stops, says why and names the first ready one, which the owner can send by its id; it never jumps over a reel by itself. `--again` is refused with `next`.
11. **`--show`** goes the same way and stops before sending: the reel, its title, the places, draft or time, and any problem a real send would name. It makes no thumbnail and writes nothing but what the sync saves. It only works with `next`.
12. **Who may run what.** `reel sync`, `reel list` and `reel export next --show` only read from the channels and cost nothing, so an agent may run them without asking. Before `reel export next` it asks the owner, as for every export.
13. **No new library and no database.** The list of a place's videos is a new call of the "insights" port, which only reads.
14. **`reel status` stays** as it is: it shows the stations of every folder, test videos too.

**Not proven, so gate 25 tests it:** what Facebook's list gives (fields, paging, drafts, scheduled reels); that a description comes back exactly as it was posted; whether the owner's Facebook posts use the text of `post.toml`; what the playlist gives for a private or scheduled video.

**Rules for every task here:** those of Step 20: the builder and the reviewer never call YouTube, Facebook or Google, and never read or print the real `.env`; local pretend servers stand in; tests use made-up videos; nobody changes a real reel's files; no secret in any message.

**Numbers:** README decision 156 (changes 153); behaviours from B144:
- B144 (T25.1): a sync matches by id, then by exact text; a video that fits none or several is named and changes nothing.
- B145 (T25.1): a match is kept in `exports.json` as found, and `reel insights`, `reel detail` and the check against a second send count it.
- B146 (T25.1): the cache holds what each place said and when; a place that fails keeps its old part.
- B147 (T25.3a, T25.3b): the list shows each reel's status, date and numbers, a line for each place, and works without the internet.
- B148 (T25.3a): the next reel is the lowest number that is on no place; a number without a folder, a deleted video and a second folder of a number never confuse it.
- B149 (T25.5): `reel export next` syncs first, sends exactly one reel, and never jumps over one that is not ready.
- B150 (T25.5): `--show` sends nothing.

**Order:** T25.1a → T25.1b → T25.2 → T25.3a → T25.3b → T25.4 → T25.5 → T25.6 → owner gate 25. The manager splits a task that is too big for one review.

**Details decided by the manager (2 Jan 2027, small and medium, inside the plan):**
1. **A found record** in `exports.json` has `found_at` (when the sync found it) and no `build` and no `sent_at`; a record sent by us has `build` and `sent_at` and no `found_at`. A record is one or the other, never both. Old files read as sent records, unchanged.
2. **A found record stops `reel export <id>`** to that place, as a send of the current build does: the reel is already there; `--again` sends anyway.
3. **The published date** comes with the numbers, for every video asked, and only for a public video: on YouTube the video's `snippet.publishedAt`, which YouTube's documents define as the moment it was made public. So a reel we exported, which is never in the playlist, gets its date too. The new call gives only the id, the text and the link. (This replaces "from `videoPublishedAt`" in T25.2.)
4. **The new call** of the insights port takes one id that says where the list is: for YouTube the page's `youtube_playlist_id`, for Facebook the page's `facebook_page_id`.
5. **`youtube_playlist_id`** joins `[export]` in T25.1b, because the sync needs it with the fake; T25.2 fills it in for coffee-bd. Empty means the sync names what to add, for YouTube only.
6. **The cache** `videos/channels.json` is read and written through the project files port, with two calls that know only that one file (before, the port wrote only inside a video's folder).
7. **Until T25.2 and T25.4,** the real YouTube and Facebook adapters answer the new call with a clear "not built yet" error. Nothing is committed in between.
8. **Which pages a sync reads:** the pages the video folders name (the job's copy of the brief, else `brief.md`) that have `[export]` with an id for the place.
9. **File and setting problems** are named first, all at once, and then nothing is asked (exit 2), as in `reel insights`. A video the place says is deleted is never matched.
10. **T25.1 is split** in two for review: the found record and the new call (T25.1a), then the sync (T25.1b).
11. **A missing cache** is made without a word (the first sync would always warn otherwise); a cache that is there but cannot be used is made again with one line.
12. **Two videos with the text of one reel** (two uploads by hand) both become found records of that reel; a reel with a record may get another, found one (as #13).
13. **A `post.toml` that is missing or cannot be read** keeps that reel out of the matching by text, with a line; it never stops a sync. A broken `job.json` or a page that cannot load stops the sync (exit 2) only in a folder with records.
14. **Where a reel stands on a place** comes from its records there (sent or found) and the cache. A record whose video is in the place's part of the cache takes the cache's state. A record the cache does not know yet (no sync since, or no cache) takes what we know: a send is the draft or the scheduled post we sent; a found record is published, without a date. Of several records on one place (as #13), the best counts: published, then scheduled, then draft; deleted never counts.
15. **The making status** of a reel that is on no place is the first that fits, by the detail page's rules (shared, not copied): script (`brief.md` missing or unreadable), pictures, voice take (the page wants a take and the voice is missing or the draft voice), video (not made, not finished, or out of date), post text (`post.toml` missing or unreadable), else ready. A broken `job.json` or a page that cannot be read shows as such and cannot go out (detail 19).
16. **Dates:** published from the cache's published date; scheduled from our send's time (a reel scheduled by hand shows "scheduled" without a time). Shown in this Mac's time. Views, likes and comments from the cache; missing is shown as missing.
17. **A number's folders** (plan point 8): the folders with a record on a place that counts stand for the number and the others are left out; else the one folder with a `post.toml`; with none or several, all are shown and the number is not next until one is chosen.
18. **The next reel** for a set of places: the lowest number that stands, on none of those places. When it is not ready, it is still next: the list says what it needs (the detail page's next step, with its command) and names the first ready number after it. T25.3 is split in two: the rules (T25.3a) and the command (T25.3b).
19. **A number that cannot go out yet** (several folders and none chosen, a broken `job.json`, an `exports.json` that cannot be read) is still next, never jumped over: what it needs says what to fix (for several folders: keep `post.toml` in one only), and the first ready number after it is named.
20. **A numbered folder whose page cannot be told** (no job, and `brief.md` missing or unreadable; or a brief whose page cannot be loaded) is in every page's list under its number, with the status script (or page cannot be read) and what to fix; it stands for its number like any folder, so it is never jumped over. Without a number it is only named in one line. `reel list` never says it made the cache again: it only reads.
21. **"On any place" for `reel list`** means the places the page names in `[export]` (every place when it names none), so the list's next reel is the one `reel export next` with those flags picks. A page that names no channel gets no export command: the list says to add the ids `reel connect` prints.
22. **`reel export next`:** the word `next` stands where a video id goes (a folder named `next` cannot be sent by its id). `--show` with an id, and `--again` with `next`, are refused (exit 2). The sync reads only the asked places; when it does not end with 0, nothing is sent. Exactly one page must name every asked place. Nothing left: exit 0. A next reel that is not ready: exit 2, with what it needs and the `reel export <id>` command of the first ready one. A ready one goes through exactly the path of `reel export <id>`, shared.
23. **`--show`** prints the reel, its title, the places, draft or time and the thumbnail it would use, then the command that sends it; it makes no thumbnail and writes no record. Exit 0 when it would go, 2 when the check refuses.

### T25.1a The found record, and the new call of the insights port
- **Status:** done (approved in one review, 2 Jan 2027)
- **Needs:** nothing (the owner said start on 2 Jan)
- **Do:** details 1 to 4, 6 and 7. The record of a found reel; every reader of `exports.json` accepts it: the export check refuses a second send to that place, `reel insights` reads its numbers and leaves its share missing, and the detail page counts it as sent, says it was found on the channel and leaves its share missing. The new call of the insights port, with its fake and its contract test (the fake); the published date on a reading. The two project files calls for the cache, with both adapters and their contract test.
- **Out of scope:** the matching, the cache's contents, `reel sync`, the real adapters' list (T25.2, T25.4), the list, `reel export next`, the documents (T25.6).
- **Done when:** tests for a found record read, written and refused when mixed; old `exports.json` files still read; the export check refusing a send to a place where the reel was found, and `--again`; `reel insights` with a found record; the detail page with a found record; the fake's new call; the cache file read and written, and nothing else writable by those calls; `make check` passes.

### T25.1b The sync, with the fake
- **Status:** done (approved 2 Jan 2027 in the second review; the first asked for tests of the stop paths)
- **Needs:** T25.1a
- **Do:** plan points 1 to 5, details 5, 8 and 9: the matching, the cache, the numbers kept in `insights.json` by the code of `reel insights` (shared, not copied), `youtube_playlist_id` in `[export]`, and `reel sync` through the wiring and the CLI.
- **Out of scope:** the real adapters' list, the list, `reel export next`, the documents.
- **Done when:** tests for a match by id, by title, by none and by two; a title in the other Unicode form; a deleted send with a live video found by hand (as #13); a second sync that changes nothing; one place failing; a cache that is missing or broken (made again, never a stop); a page without `youtube_playlist_id`; `make check` passes.

### T25.2 YouTube's list
- **Status:** done (approved 2 Jan 2027 in the second review; the first asked for the report's first day over every video, odd dates and the real query in the tests), with its last line proven the same day: the first real `reel sync` matched all 14 videos, so the playlist id `PLYGJFpw72Qnw` is right, short as it is.
- **Needs:** T25.1b
- **Do:** the YouTube adapter reads the playlist page by page (id, title, link), and its numbers call gives the published date (detail 3); `youtube_playlist_id` in `[export]` filled in for coffee-bd.
- **Done when:** tests against the pretend server: two pages, an empty playlist, one that does not exist, a private and a deleted entry, an ended login; no secret shown; `make check` passes; the manager runs `reel sync` once with the owner's yes (it writes found records for the public reels) and the 14 videos are matched.

### T25.3a What the list knows
- **Status:** done (approved 2 Jan 2027 in the second review; the first asked that a folder whose page cannot be told is never dropped, detail 20, and that the list never says it made the cache again)
- **Needs:** T25.2
- **Do:** plan points 6 to 9 as rules in the application, with no command yet: each reel's status per place, its date and numbers from the cache, a number with several folders, reels without a number, and the next reel for a set of places (so `reel export next` uses the same rule in T25.5). Details 14 to 18.
- **Done when:** tests for every status, both places, no cache yet, an old cache, a number with several folders (one published; one with a `post.toml`; none), a gap in the numbers, a reel without a number, a next reel that is not ready, and nothing left to publish; `make check` passes.

### T25.3b `reel list` and `--sync`
- **Status:** done (approved 2 Jan 2027 in the second review; the first asked that a page naming no channel gets no broken command, and that no error is swallowed). `uv run reel list` on the real project runs; before the first sync #1 is next (two folders, choose one) and #2 is the first ready.
- **Needs:** T25.3a
- **Do:** the command `reel list [--sync]` through the wiring and the CLI: it prints the list of T25.3a with the age of each place's part of the cache, the folders left out, and the next reel; `--sync` runs the sync first and shows the list even when a place failed (exit 3).
- **Done when:** tests of the printed list (missing numbers shown as missing, never 0; times in this Mac's time), `--sync` with a place failing, exit codes; `make check` passes; on the real project `uv run reel list` runs (before the first sync the public reels look unpublished; #15 is next only after the owner's first sync, at gate 25).

### T25.4 Facebook's list
- **Status:** done (approved in one review, 2 Jan 2027). The documents leave open whether the list holds drafts and scheduled reels, and whether `created_time` is the moment a reel made from a draft went public. The first real sync (2 Jan) answered the second: it is not, it is the moment of the upload (see gate 25).
- **Needs:** T25.3b
- **Do:** read the official pages again, then the Facebook adapter for the new call. When the documents and the pretend answers are not enough to be sure, the manager says so and asks the owner for one real read.
- **Done when:** tests against the pretend server: several pages, no reels, a reel without a description, a missing permission, a cancelled token; no secret shown; `make check` passes.

### T25.5 `reel export next`
- **Status:** done (approved 2 Jan 2027 in the second review; the first asked that the wiring decides nothing and that a one-place sync is proven to keep the other place's part). A `--at` in the past is refused after the sync, on the same path as `reel export <id>`.
- **Needs:** T25.4
- **Do:** plan points 10 and 11.
- **Done when:** tests with the fakes: exactly one reel is sent; a failed sync sends nothing; a next reel that is not ready sends nothing; a reel uploaded by hand since the last sync is not sent; `--show` sends nothing and writes no thumbnail or send record; `--show` without `next`, and `next` with `--again`, are refused; `--at` works; `make check` passes.

### T25.6 The documents
- **Status:** done (approved 2 Jan 2027 in the second review; the first asked for four facts: plain `reel list` needs no login, what `reel sync` writes, the setup agent's three ids, and the B144 and B146 test names)
- **Needs:** T25.5
- **Do:** README decision 156, `docs/behaviour.md` (B144 to B150, and B130 where it says only exported ids are asked), `docs/architecture.md`, `docs/build-order.md`, `docs/posting-plan.md` (what is built of its queue), `docs/setup.md` (the playlist id; connecting Facebook again), and `AGENTS.md` (the commands, who may run them, and the line that `reel insights` shows only what we exported).
- **Done when:** every document that lists the commands names the new ones; `make check` passes.

### Owner gate 25
- **Status:** open (step 25 built and approved 2 Jan 2027, not committed)
- **Done on 2 Jan:** the Facebook login was renewed and `reel sync` ran on the real channels. YouTube: 14 of 14 matched. Facebook: 6 of 7 matched; the seventh (`1004774802382169`) is the coffeehouse reel, whose `post.toml` has no Facebook text. #1 stands as `01-instant-step` and #15 is next, as expected.
- **Found on 2 Jan, to decide:** the date of a Facebook reel is `created_time`, which is the moment of the upload. For #6, sent as a draft, it is a minute before our record of the sent draft, so a reel published later from a draft (or by its schedule) shows too early a date.
- The owner compares a few dates and numbers of `uv run reel list` with YouTube Studio and Meta Business Suite.
- Then `uv run reel export next --youtube --facebook --show`, and the same without `--show` when the reel is right. After that `uv run reel list` names the following reel as next.
- **Not proven, so this gate tests it:** whether Facebook's list holds drafts and scheduled reels, and its paging on a Page with many reels; what the playlist gives for a private or scheduled video; that the Analytics report over a found reel's whole life is accepted.

### Not in this step
- More than one reel in a command, posting days and automatic runs (`docs/posting-plan.md`).
- Putting an exported reel into the playlist: that needs a wider YouTube permission. The sync knows it by its id.
- A page in the browser over all reels, comments' text, Instagram, TikTok.

## Step 26: the agent finds facts and reels by meaning

- **Status:** planned 2 Jan 2027; T26.1 is done, the build (T26.2 on) waits for the owner's "start". Agreed with the owner that day: search sits behind ports, and the embedding model has an adapter of its own ("go with the plan B"). The default database is DuckDB: the owner first chose PostgreSQL with pgvector, then asked for a lightweight local one and agreed to DuckDB ("Sure then go for it").
- **Branch:** `step-26-fact-search`. Step 24 (saving how each run ended) was agreed to come first; the owner may change the order.

**Goal:** an agent that writes a reel asks for a topic in plain words, in Bangla or English, and gets the closest usable facts and the reels already made about it. A local model that writes briefs offline may use it later (T26.7, on hold).

**Why:** the fact bank of coffee-bd has 1,835 rows (about 600 KB). A small local model cannot read it whole, and a word search does not find an English fact from a Bangla topic.

**The commands** (names may change in review):

| Command | What it does | Needs Ollama |
|---|---|---|
| `reel index` | reads the fact bank and the briefs into the search database; only new or changed texts get a new vector | yes |
| `reel find facts "<topic>"` | the closest facts: number, text, status, source, and the reels that use the same source | yes |
| `reel find reels "<topic>"` | the closest existing reels | yes |

**Checked on 2 Jan 2027:**
1. **DuckDB** has a [fixed-size array column](https://duckdb.org/docs/lts/sql/data_types/array) and [compares such arrays in SQL](https://duckdb.org/docs/1.4/sql/functions/array). It is one file, without a server. Version 2.0.1 has a package for Python 3.14 on this Mac (about 18 MB) and needs no other package. Not installed or run yet.
2. **Looked at and not taken:** SQLite has no vector column, and this project's Python cannot load its add-ons. PostgreSQL 18 with [pgvector](https://github.com/pgvector/pgvector) 1.0.0 (both in Homebrew) works too, but is a server to install and keep running; it is the next choice, behind the same port, when several programs must write at the same time.
3. **The models** are in Ollama: `embeddinggemma-2` (vectors of 512 numbers) and `minicpm5-15b` (9.1 GB, set to read 8,192 tokens, listed as able to use tools).
4. **The briefs** do not name fact numbers, only source links. Of their 163 different links, 108 are also in the fact bank.
5. **Link titles and descriptions** are not stored anywhere. The fact bank has 722 different links.

**Decided in this plan:**
1. **Files stay the master copy.** The database is one file, `videos/search.duckdb`, which git ignores. It can be deleted and made again with `reel index`, so it needs no backup.
2. **The search port** takes a topic in plain words and gives back facts or reels, closest first. It never shows a vector, a closeness score or SQL, so another database, or a plain word search, can take its place.
3. **The embedding port** turns texts into vectors. The caller says whether a text is to be stored or is a question, because some models treat them differently. The wiring gives this adapter to the search adapter. A database that makes its own vectors would not use it.
4. **First adapters:** DuckDB for the search, the default; Ollama with `embeddinggemma-2` for the vectors. One real adapter per port, plus the fake.
5. **The database remembers the embedding model** that made its vectors. When the settings name another, the search stops and says to run `reel index`.
6. **No fallback:** Ollama down, or nothing indexed yet, stops the command with a clear message. Only the search commands use the database: `reel make` and all the others work without it.
7. **Only usable facts** are shown unless asked otherwise. The page's settings name its fact bank and which statuses count as usable (✅ for coffee-bd), so the engine learns nothing about coffee.
8. **A reel that uses a fact** is found by the same source link. That is a hint, not a proof, and the output says so.
9. **No vector index:** every fact is compared, which is exact and small enough here.
10. **The find commands only read.** The agent still makes `videos/<id>/` and writes `brief.md`.
11. **One writer:** only `reel index` writes to the file, and the find commands open it to read. When `reel index` is running, a find command says so and stops.
12. **Tests:** the DuckDB adapter is tested in `make check`, on a file in a temporary folder with made-up vectors, so no Ollama is needed.
13. **Plain commands, no MCP server:** the owner, Claude and a program of ours can all run them.

**What it does not do:** it finds similar facts, not true ones. The rule to open every source before a brief is written stays, so writing is not fully offline. The topic, the final voice take and the verdict stay with the owner.

**Order:** T26.1 → T26.2 → T26.3 → T26.4 → T26.5 → owner gate 26. T26.6 and T26.7 each wait for their own yes.

### T26.1 Can MiniCPM5 write?
- **Status:** done 2 Jan 2027: it cannot, and the owner accepted that ("failed so no problem"). T26.7 is on hold; the search goes on without it.
- **Result** (`minicpm5-15b`, Q4_K_M, the facts of `06-third-cup-blessing`): Bangla without thinking, 3 tries: made-up words and broken sentences in each, also with the lines of reel 05 as an example. Bangla with thinking, 2 tries: 20,000 tokens and more than 6 minutes each, and no script. English, 2 tries: under 10 seconds each, mostly true to the facts, but flat, the fact list in order. Tools, 1 try: it called both searches correctly from a Bangla request. With thinking on, 8,192 tokens are too few: it loses the task.
- **Needs:** the owner's "start", which also allows this one test to call MiniCPM5 through Ollama by hand, outside the "no one-off scripts" rule of `AGENTS.md`.
- **Do:** give MiniCPM5 the guide's rules and the facts of one finished reel the owner likes, and let it write the brief. Try also whether it asks for a tool correctly. Nothing in the project changes, and no painter runs at the same time (memory).
- **Done when:** the owner has read the Bangla lines and said whether they are good enough to go on with. The answer decides only T26.7; the search is built either way.

### T26.2 The two ports, with the fakes
- **Status:** planned
- **Needs:** T26.1
- **Do:** plan points 2, 3 and 5 to 8: the ports with their fakes and contract tests, reading the fact bank and the briefs, and the rules of `reel index` and both find commands.
- **Done when:** tests for a changed, a new and a removed fact; a row that cannot be read (named, never dropped silently); the status filter; another embedding model; no database yet; `make check` passes without Ollama.

### T26.3 The Ollama embedding adapter
- **Status:** planned
- **Needs:** T26.2
- **Do:** read the documents of Ollama and of `embeddinggemma-2` first, above all how a question and a stored text are marked. Then the adapter.
- **Done when:** tests against a pretend server: many texts, a missing model, Ollama down, a vector of the wrong size; one small `real` test; `make check` passes.

### T26.4 The DuckDB adapter and the commands
- **Status:** planned
- **Needs:** T26.3
- **Do:** `duckdb` joins the project's packages; the adapter, the only place that imports it, which makes its tables; the three commands through the wiring and the CLI; the check in `reel doctor` (the embedding model is there).
- **Done when:** the contract tests pass for the fake and the real adapter; a missing, a broken and a busy database file give a clear message; a second `reel index` makes no new vectors; `make check` passes; `reel index` runs on the real fact bank, and its time is written here.

### T26.5 Is the search good? And the documents
- **Status:** planned
- **Needs:** T26.4
- **Do:** 20 topics from existing briefs whose sources are in the fact bank, kept as a `real` test, so they run again after every change of model or database. A topic passes when a fact from one of its brief's sources is in the first 10. Then README decision 158, the behaviours from B151, `docs/architecture.md`, `docs/build-order.md`, `docs/setup.md`, `AGENTS.md`, the write-brief skill and the coffee-director.
- **Done when:** the result is written here beside that of a plain word search on the same topics; the documents name the commands; `make check` passes.

### Owner gate 26
- **Status:** not reached
- The owner searches for a few topics in Bangla and says whether the facts and reels fit.

### T26.6 Link titles and descriptions (optional)
- **Status:** planned, waits for the owner's own yes, because it opens 722 web pages once
- **Needs:** owner gate 26
- **Do:** fetch each link's title and description, and keep them in a file beside the fact bank, because the database can be deleted. Title and description together get one vector.
- **Done when:** the search test of T26.5 is run with and without them, and they stay in the search only if they help.

### T26.7 The local writer (optional)
- **Status:** on hold since 2 Jan 2027: MiniCPM5 failed T26.1. It waits for a local model that writes good Bangla (the test of T26.1 again) and the owner's own yes; planned in detail then
- **Needs:** owner gate 26
- **Do:** a small program between MiniCPM5 and our commands. The model may find facts, find reels, list reels, check a brief, and save a brief in `videos/<id>/`, nothing else. The model sits behind a port of its own.

### Not in this step
- Choosing topics, checking facts against their sources, or saving the sources' pages for offline use.
- A search page in the browser, a database server, a vector index, an MCP server.
