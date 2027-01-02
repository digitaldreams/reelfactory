# reelfactory

A local, command line video factory. A `brief.md` goes in, a vertical video and a report come out.
The same engine serves any business or story page: coffee, products or tales, in any language.

**Status:** built and in use. What is done, which gates are open and what comes next is written in one place:
the top of [docs/tasks.md](docs/tasks.md).

| Document | What it answers |
|---|---|
| [docs/architecture.md](docs/architecture.md) | How the system is shaped, and why |
| [docs/brief-format.md](docs/brief-format.md) | What goes into a `brief.md` |
| [docs/build-order.md](docs/build-order.md) | What we build first, and how we know it works |
| [docs/behaviour.md](docs/behaviour.md) | What the old coffee project does that must survive the rewrite |
| [docs/tasks.md](docs/tasks.md) | The work list, task by task, with status and open points |
| [docs/setup.md](docs/setup.md) | How to set the project up from scratch on a Mac, with the known traps |
| [docs/prompts.md](docs/prompts.md) | The prompt files of a profile: who reads each, its headings and placeholders, how to write them |
| [docs/posting-plan.md](docs/posting-plan.md) | What `reel export` (step 20), `reel insights` (step 21) and `reel sync`, `reel list` and `reel export next` (step 25) built, and the plan that stays: approval, weekly slots, automatic runs |

## Getting started

**The guided way:** run `claude --agent setup` in the project folder. It asks what you want to make, keeps a checklist and goes through the
setup with you (decision 152). By hand, or with another coding agent, use the steps below.

On an Apple silicon Mac with Homebrew. Run each block in a terminal, in the project folder.

1. Install once. Do all of this before `make check`: its Bangla test needs fribidi and the link (decision 58).

   ```sh
   brew install uv ffmpeg fribidi
   sudo mkdir -p /usr/local/lib && sudo ln -s /opt/homebrew/lib/libfribidi.0.dylib /usr/local/lib/libfribidi.dylib
   uv venv --python 3.12 ~/mlx-audio/.venv
   uv pip install --python ~/mlx-audio/.venv/bin/python "mlx-audio[server,tts]==0.6.13"
   ~/mlx-audio/.venv/bin/hf download gradium/phonon-31m-en --exclude "*.gguf" --local-dir ~/mlx-audio/models/phonon-31m-en
   mkdir -p ~/mlx-audio/models/phonon-31m-en/voices
   curl -L --fail -o ~/mlx-audio/models/phonon-31m-en/voices/Hugh.safetensors https://huggingface.co/gradium/phonon-voices/resolve/main/voices/YyKcxPG7iIgS3jsK.safetensors
   ```

   The last five lines are the English voice (phonon through mlx-audio, about 0.7 GB, decision 149). Only the picture
   checker of the painted page needs Ollama (`docs/setup.md` step 4.2).

   uv can also be installed with its own installer: `curl -LsSf https://astral.sh/uv/install.sh | sh`.

2. Install the project and run every check:

   ```sh
   uv sync
   make check
   ```

3. Ask whether every tool is ready. A missing piece is named with its fix:

   ```sh
   uv run reel doctor videos/demo/brief.md
   ```

4. Check the brief, with no tool started:

   ```sh
   uv run reel check videos/demo/brief.md
   ```

5. Make the video (about half a minute):

   ```sh
   uv run reel make videos/demo/brief.md
   ```

6. The results land in the video's folder, `videos/demo/`:
   - `output/demo-1.mp4`, the finished video;
   - `output/demo-1-look.png`, a sheet of frames to glance at;
   - `report.md`, what was done and what to look at.

   Run step 5 again: with nothing changed it makes nothing new; after a change it builds `demo-2.mp4` and
   keeps `demo-1.mp4`.

7. To make your own video, copy only the brief and its pictures, then edit `brief.md` (set its `id`).
   The rest of `videos/demo` is a finished build, and copying it would make `reel make` resume that build.

   ```sh
   mkdir -p videos/mine && cp -R videos/demo/brief.md videos/demo/input videos/mine/
   ```

   See [docs/brief-format.md](docs/brief-format.md) for what a brief holds.

8. To make a video from descriptions, with no pictures supplied, use the `painted` page. It needs two more apps
   (Draw Things for the painted page, ComfyUI for coffee-bd, and Claude Code), the Molmo model in Ollama and a reference video that is not in git. Set them up as
   [docs/setup.md](docs/setup.md) says (section 4), then:

   ```sh
   uv run reel doctor videos/painted/brief.md
   uv run reel make videos/painted/brief.md
   ```

   A first build takes about 15 minutes, with the checks and Claude's review
   (on an M-series Mac with 16 GB). `report.md` lists any picture that only nearly passed (or that was the
   closest of its options), with the question it missed, so you know which pictures to look at in the look sheet.

   The `openai-demo` page (`profiles/openai-demo`) draws its 3 pictures with OpenAI's Image API instead (decision 113). It
   needs a key in `.env` and every new picture costs money (docs/setup.md 4c); its vision model is a fake, so look at the pictures yourself.

   The `coffee-bd` page (`profiles/coffee-bd`) is the Bangla coffee page: the painted page's tools, its prompts adapted for Bangladesh, Bangla
   text in Hind Siliguri, and coffee's taste limits (B07). Its text normalizer is Bangla (106); its voice is one file per
   video, made on the ElevenLabs website from the text of `reel script` and cut into lines (122, 123); posting needs a paid plan. While that file is missing, `reel make` warns and speaks a draft with the local IndicF5 voice (143). It needs its own copy of the reference video
   (docs/setup.md 4.4).
   The pictures can be painted before the voice take exists: `uv run reel make videos/<id>/brief.md --pictures-only` paints, saves the job and stops (141); the normal `reel make` then paints nothing again.

9. To run `reel make` for several briefs, one after another, use a shell loop. Name the videos by their folder:

   ```sh
   caffeinate -i sh -c 'for id in 20-green-bean 21-caffeine-weapon 23-bari-coffee; do
     echo "== $id"; uv run reel make "videos/$id/brief.md" --pictures-only; echo "exit code $?"
   done' 2>&1 | tee videos/overnight.log
   ```

   `caffeinate -i` keeps the Mac awake while the loop runs. A brief that fails does not stop the next one. The output is also kept in `videos/overnight.log`,
   which git ignores. You can start the loop again safely: finished pictures are kept. For whole videos, take `--pictures-only` out; a coffee-bd brief without its voice take is then spoken by the local voice, as a draft (143).

   - **Never loop over `videos/*/brief.md`.** That includes `openai-demo`, which can cost money, and old videos that could be painted again.
   - **Whole videos fill the disk:** each keeps about 8 GB of frames in `work/`. `reel make` stops before drawing when there is too little space (139), and `reel clean`
     frees only videos whose last run was before today (121). `--pictures-only` makes no frames.

The full setup, with what each step checks and the known traps, is in [docs/setup.md](docs/setup.md). The prompt
files of a profile are explained in [docs/prompts.md](docs/prompts.md). The setup agent (`.claude/agents/setup.md`) goes through it with you, with
the skill in `.claude/skills/reelfactory-setup/SKILL.md`. To write a new reel, an agent follows
`.claude/skills/reelfactory-write-brief/SKILL.md` and the page's studio guide (`profiles/coffee-bd/guide.md`).

## Decisions so far

1. Local and command line only (changed by 155: a command may open a local page that shows results). Posting the video stays manual (changed by 150: `reel export` uploads a finished reel as a draft or scheduled; it is never public at once: a draft stays private until the owner posts it, and a scheduled reel goes public by itself at its time).
2. Two modules: **Studio** (chat with any coding agent) and **Engine** (the factory). `brief.md` is the only contract.
3. The brief is the **full script**. The engine produces it and makes no creative decisions.
4. Ports and adapters (hexagonal), following SOLID.
5. Pictures are generated or supplied as files. The engine draws no illustrations in code. (Narrowed by 131 and 132: it draws a
    traveller's dotted trail, and light, steam and rain. 130: an agent may supply an exact picture too.)
6. A fresh repo. The old coffee scripts keep producing until this engine matches them.
7. Python with uv, Typer for the CLI, Pydantic for the data.
8. One video, one folder for its own files. Global assets are in `shared/` in the project.
9. Development uses English, spoken by Ollama phonon (changed by 149: phonon now speaks through mlx-audio; Ollama only checks
   pictures). Before going live, a Bangla voice adapter is added
   (done: 104, 107). OpenAI TTS is planned as a later adapter.
10. Checks are tools, not promises: import-linter enforces the layers, pyright checks types, and `make check`
    runs every check before each commit. The `pyproject.toml` of `teachvid` is the starting point.
11. Pictures are made in rounds over all scenes (paint all, then check all, then repaint the failures),
    so only one big model is loaded at a time.
12. A weak result and an error are different. A station handles a weak result itself (a picture that misses:
    a near pass, else the backup, then the closest, flagged; 81). Only the manager handles errors.
13. One adapter per port, no fallbacks. A tool that is down stops the run with a clear message.
14. One brief per run.
15. Each page has a picture library in its theme. A picture joins it only when the owner chooses.
16. Checks are named in the engine; the profile turns them on and sets their limits. Rules a script cannot
    judge go into the studio guide.
17. A voice line can have a mood; the voice adapter maps it to the moods it has.
18. A run works from a copy of the brief taken when it starts. Editing `brief.md` during a run changes only the next run.
19. The job records, per scene, what each result was made from. A rerun redoes only what changed, and a scene
    no longer in the brief is ignored.
20. (8 Dec 2026) One standard format for settings: TOML. A profile's settings are `settings.toml`, and the brief's
    front matter is TOML between two `+++` lines. Both are read with Python's built-in TOML reader, no extra library.
21. (8 Dec 2026) The brief stays Markdown below its front matter: `## Scene N` sections with `- Field: value` lines
    and the facts table, read by a small strict reader that names every unknown field and its scene.
22. (8 Dec 2026) A scene may repeat a `- Text:` line, one per label, shown in order. `- Sound:` and `- Must show:`
    repeat the same way, one item per line.
23. (8 Dec 2026) A timing cue ends a Text or Sound line: `@ abroad` starts it when the voice says that word,
    `@ 0.2s` starts it 0.2 seconds into the scene, no cue starts it with the scene. A cue word that is not in the
    line is an error. A cue on a number is written as in the line and still matches after numbers become words.
24. (8 Dec 2026) A scene joins the one before with a hard cut, unless it says `- Transition: dissolve`.
25. (8 Dec 2026) A project files port reads the brief and the profile, finds an asset by name (video, then theme,
    then `shared/`) and fingerprints a file. First adapter: the local disk.
26. (8 Dec 2026) An aligner port turns audio and the spoken line into word timings. First adapter: pauses in the audio.
27. (8 Dec 2026) A clock port tells the time and waits until a time, so waiting out a usage limit is testable with a fake clock.
28. (8 Dec 2026) A cue that looks like seconds but is also a word of the line (`@ 1990s` in "the 1990s") is rejected as
    ambiguous; the message says to cue a neighbouring word or write a time such as `@ 2s`.
29. (8 Dec 2026) The profile chooses the adapter for the nine tool ports (99 adds a tenth, the art reviewer; 134 the picture changer, which a page may leave out): image generator, vision model, text
    normalizer, speech synthesizer, aligner, motion generator, renderer, video finisher, notifier. Project files,
    job store and clock have one adapter each, fixed in the wiring; tests replace them with fakes. (The video
    inspector, 91, is fixed in the wiring too.)
30. (8 Dec 2026) A profile's prompts and guide have fixed names: `prompts/picture-style.md`,
    `prompts/picture-check.md`, `prompts/review.md` and `guide.md`. A missing one is an error naming its path.
    (76 adds `prompts/picture-rank.md`, 94 adds `prompts/video-check.md`, 134 adds `prompts/picture-change.md`.)
31. (8 Dec 2026) Readable code first: simple, plain code that a Python learner can follow, never at the cost of
    the layers and ports.
32. (8 Dec 2026) A tool that makes nothing, even after its own retries, says so as its answer, not as an error.
    The station skips that option or line and flags it. Only when a scene has nothing usable left does the station
    raise the "nothing usable" error, and the manager stops the run and notifies you.
33. (8 Dec 2026) The project files port may write one kind of file: a text file in the video's own folder (such as
    `report.md`). It refuses any other place, so `shared/` and the profiles stay read-only. Since 156 it also reads and writes the one cache file `videos/channels.json`, through two calls that know only that file.
34. (8 Dec 2026) A check in the profile has `on`, an optional `min` and `max`, and, for the checks of words
    (B07: flagged, question and printed words, 83), a list of `words`. The words are language content, so they live in the profile.
35. (8 Dec 2026) The job is saved after each station finishes. When a station stops with an error, what it made
    inside that run is not recorded and is made again on the next run. Simplest; revisit if it costs too much.
    (Changed by 114 for pictures only: a painted picture is kept as soon as it is painted.)
36. (8 Dec 2026) The manager's waiting numbers live in the profile, in a `[waiting]` table: how many times a
    temporary error is retried (3), the minutes added to the time a usage limit names (2), the minutes to wait
    when it names none (30), and the hours after which waiting gives up (6).
37. (8 Dec 2026) The CLI reaches the tools only through the wiring. The layer rules allow exactly that one path
    (the CLI importing the wiring); the CLI never imports an adapter itself, and the wiring never imports the CLI.
38. (8 Dec 2026) A build never overwrites an earlier video: each build that renders writes the next numbered
    file in `output/` (`<id>-1.mp4`, `<id>-2.mp4`, ...). A rerun that changes nothing makes no new file. The report
    names the newest. Old files are deleted by hand (P7, B98).
39. (8 Dec 2026) The renderer adapter draws frames with Pillow; the video finisher adapter uses ffmpeg, an installed
    tool. Pillow is a dependency of that adapter only, never of the engine (P8; made exact by 51).
40. (8 Dec 2026) Numbers become words by our own rules, one normalizer per language, each driven by a table of
    examples kept as test data. No number library: none gives Bangla spoken forms like «সাড়ে তিনশো টাকা» (P9).
41. (8 Dec 2026) The text normalizer gives the spoken line in pieces: each piece is a part of the written line and
    the words it becomes when spoken (a word that does not change is its own piece). The job keeps the pieces with
    the voice result. A cue that points at a number takes the time of the first spoken word of the piece that holds
    it. Converting the cue word alone cannot work: in Bangla «৩৫০ টাকা» is spoken as a whole, «সাড়ে তিনশো টাকা».
42. (8 Dec 2026) A number the normalizer cannot say is a wrong brief: the run stops with exit 2 and names the
    number. `reel check` does not find it, because it builds no text normalizer (it builds only the renderer, 60).
43. (8 Dec 2026) English years: a four-digit number from 1100 to 2099 written without a comma is read as a year
    (`1885` → "eighteen eighty-five", `2005` → "two thousand five"); a count that size is written with a comma
    (`1,500`). A number with a unit, a percent or a currency, as a sign or a word, is an amount, never a year
    (`1500 km`, `2001-2005 km`, `1850 taka`).
    Other languages have their own rules.
44. (8 Dec 2026) The pronunciation list is an option of the text normalizer in the profile, written as a list of
    `"word = how to say it"` entries (`pronounce = ["Chittagong = Chit-ta-gong"]`). A word matches whole and with
    the same capitals; a possessive `'s` stays after the rewritten word. It changes only what the voice says; the
    screen keeps the spelling (B32).
45. (8 Dec 2026) The English normalizer speaks British English: "one hundred and forty", "kilometres". Decades are
    said as people say them (`1990s` → "nineteen nineties", `1900s` → "nineteen hundreds", `2000s` → "two
    thousands"); `$5 million` → "five million dollars"; a range takes its unit (`1–2 km` → "one to two kilometres").
46. (8 Dec 2026) A voice adapter's moods are its options in the profile: a default `voice`, `mood_voices` (which voice
    speaks a mood, `"curious = Hugh"`) and `nearest_moods` (a mood it lacks borrows another, `"softly = warmly"`).
    A mood with no match uses the default voice: it is mapped, never rejected (B33).
47. (8 Dec 2026) Adapters that talk to a local server (Ollama) use Python's built-in web client, so there is no
    HTTP library dependency.
48. (8 Dec 2026) Asking a tool whether it is ready stays light: it asks the server and checks the model is there,
    and never loads the model. So `reel doctor` has nothing to release.
49. (8 Dec 2026) The aligner reads the WAV with Python's built-in `wave` module and measures loudness in plain
    Python, so it needs no number library. Its numbers (the sentence punctuation, the loudness level, the shortest
    pause of 120 ms, how far a split may move to reach a pause) are its options in the profile, with plain defaults.
    Its accuracy is proven on a test WAV built from known parts, so the right timings are known exactly.
50. (8 Dec 2026) The renderer gets a full timeline and decides nothing: per scene its start, length, picture, voice,
    camera move, how it comes in (cut or dissolve), its labels with their times, and its sound effects with their
    times and level; plus the title and the optional end card. The numbers come from the profile: the frame rate
    in `[video]`, the camera moves by name in `[camera]` (the brief's `Camera` names one; left out, the profile's
    default; changed by 128), the dissolve length, the text fade-out (0.28 s), how long the title shows, a short breath after the
    last word of a scene (`scene_tail_seconds`), the sound effect level, and the end card file and length. A
    `Camera` the profile does not name is a wrong brief. A `Sound: birds` plays the file `sounds/birds.wav`, found
    like any asset (video, theme, `shared/`). `reel check` finds a sound file that is nowhere or a sound name that
    leaves the project folders (a wrong brief), and an end card file that is nowhere (a wrong profile), as it does
    for images. A dissolve starts at its scene's start and blends from the previous scene's last frame over the
    dissolve length; labels show until their scene ends.
51. (8 Dec 2026) Pillow is installed with the package but imported only by the renderer adapter; a layer rule keeps
    it out of the domain, the ports and the application (this replaces the "adapter only" wording of 39). The
    renderer port also makes the preview sheet (a still at 30% and 85% of each scene, B57) and the look sheet
    (4×3 frames, B58), so the Render station never draws. (Extended by 72, 77, 116, 117 and 134: the image generator, vision model, picture inspector and picture changer adapters too.)
52. (8 Dec 2026) The text style lives in a `[text]` table of the profile's settings: the font file (an asset name,
    found like any asset: video, theme, `shared/`), and the sizes and colours of the title and the labels. The
    renderer and the font warning (B05) both read it; it is not an option of the renderer adapter.
53. (8 Dec 2026) Fonts are assets in `shared/fonts/`: Inter (English) and Hind Siliguri (Bangla), copied from the
    coffee project with their free (OFL) licences. The sample profile uses Inter.
54. (8 Dec 2026) The renderer port answers one more question: which characters of a text a font cannot draw.
    Validate asks it for the font warning (B05), so Pillow stays in the renderer adapter (51) and no new port is needed.
55. (8 Dec 2026) The taste checks that need timings (B07) run in the Render station right after it builds the
    timeline. They are warnings in the report and never stop the build. Their names join the one list of checks
    in the engine, so an unknown check name is still a profile error. `reel check` does not show them.
56. (11 Dec 2026) The `[text]` table also says where the text sits and how it stays readable on a light picture:
    the title's and the labels' height on the frame, the widest a line of text may be before it wraps, the title's
    outline colour and thickness, the labels' background colour and the space around and between labels (coffee: labels as pills high on the frame,
    the title lower with a dark outline, L16, L20). One font file serves the title and the labels. The Render
    station puts the text style, with the font's full path, into the timeline, so the renderer still decides nothing.
57. (11 Dec 2026) The renderer mixes the voice and the sound effects in plain Python with the built-in `wave`
    module, as the aligner does (49): no number library. A sound file in another sample rate or with two channels
    is converted to the voice's format.
58. (11 Dec 2026) The Pillow renderer is ready only when Pillow can shape text (its raqm layout, which needs the
    fribidi library). Without it Bangla letters come out broken, so `reel doctor` and `reel make` stop before any
    work and print the fix, for every profile: install fribidi (`brew install fribidi`) and link it once where
    Pillow looks for it (`sudo mkdir -p /usr/local/lib && sudo ln -s /opt/homebrew/lib/libfribidi.0.dylib
    /usr/local/lib/libfribidi.dylib`). An environment variable cannot do it: macOS strips it from `make`.
    No fallback to plain layout (13).
59. (11 Dec 2026) The preview and look sheets take their numbers from a `[sheets]` table in the profile: the moments
    of each scene in the preview (0.3 and 0.85, B57), the look sheet's columns and rows (4 × 3, B58), and the width
    of each small picture. The Render station asks the renderer for the preview before the full render and writes
    it to `preview.png` in the video's folder; after the render it asks for the look sheet, made from the drawn
    frames spread evenly over the video, and writes it next to the video in `output/` (`<id>-look.png`; numbered by 65: `<id>-N-look.png`).
60. (11 Dec 2026) `reel check` builds the renderer the profile names, only to ask which characters the font cannot
    draw (54) and, since 96, which words are wider than a line. The renderer is light and loads no model, so `reel check` stays fast. It is the one tool `reel check`
    builds; a number the voice cannot say is still found only by `reel make` (42). The font warning (B05) is always
    on: it is not a taste check, because a missing character is never what the brief meant.
61. (11 Dec 2026) The Render station builds the timeline and runs the timing checks on every run, even when the
    video itself is up to date and nothing is drawn again, so their warnings always reach the report. A timing
    check takes the timeline and the brief; its name and limits live in the same one list of checks (55).
62. (11 Dec 2026) B05's proof changes, not the behaviour: the font files in `shared/fonts/` (the same files as
    coffee's) do have the en dash, so the old example from L75 cannot fail. The proof is now a Bangla label with
    Inter, which warns, and the same label with Hind Siliguri, which does not.
63. (11 Dec 2026) The finishing targets are the platform's, not the tool's, so they live in a `[finish]` table of the
    profile: loudness (−14 LUFS), true peak (−1.5 dBTP) and the largest file (80 MB, counted as 80 million bytes, the stricter reading) (B56); 69 adds the peak limit. The finisher port receives
    them with the frame rate. How the tool reaches them (the H.264 quality, the audio bitrate) are the ffmpeg
    adapter's options.
64. (11 Dec 2026) The ffmpeg finisher encodes the frames and the mix (H.264, AAC), sets the loudness in two passes
    (measure, then correct), and makes the file smaller once when it is over the size limit. Then it measures the
    result (size, loudness, true peak) and raises a plain error naming what is off, so a video that misses the
    platform's targets is never handed over silently. ffmpeg and ffprobe are installed tools, called as programs;
    readiness checks both are there and names the fix (`brew install ffmpeg`). Tests that run ffmpeg are marked `real`.
    (The loudness steps are made exact by 66 and 68.)
65. (11 Dec 2026) Numbered builds (38): the project files port answers whether a file exists in the video's folder,
    so the Render station picks the next free number, `output/<id>-1.mp4`, `-2`, ...; the look sheet takes the same
    number (`<id>-2-look.png`). The report names the newest video. Counting starts one after the last recorded
    build (1 for the first), skipping a number whose file exists, so deleting old files by hand never reuses a
    number. When the recorded video was deleted by hand, the next run builds it again.
66. (11 Dec 2026) Two details of finishing. (a) The loudness is measured on the mix WAV and corrected inside the one
    encode of frames and sound, so the sound is compressed once; the correction aims the true peak 1.5 dB under the
    target, because the AAC encoder adds up to about that much (loud speech-like bursts went from −2.1 to −0.6 dBTP
    when encoded twice). (b) What the renderer writes and the finisher reads is fixed in one place, the project layout:
    frames `frame-000001.png`, `frame-000002.png`, ... from second 0 at the frame rate, and the mix as a WAV file.
    (The correction of (a) is made exact by 68; the headroom number by 70.)
67. (11 Dec 2026) The first real video is its own profile and video, `profiles/demo` and `videos/demo`, so
    `profiles/sample` stays the all-fake profile the tests and a new reader use without any tool installed. The demo
    uses the real voice (phonon), aligner (pauses), renderer (Pillow) and finisher (ffmpeg); its three pictures are
    supplied files, copied from the coffee project's generated pictures (`assets/ai-test`). The image generator,
    vision model and motion generator stay `fake` there until steps 3 and 4, since supplied pictures without motion
    never call them. The README opens with a "Getting started" that runs `reel doctor`, `reel check` and `reel make`
    on the demo.
68. (11 Dec 2026) A peaky voice must still reach the loudness target (found by the first real run: phonon mixed
    at −20.4 LUFS with a −3.1 dBTP peak, so the one linear gain of 64 and 66 stopped at −15.6 LUFS). The finisher
    now turns the sound up to the loudness target and then limits the sample peaks under the true-peak target less
    the headroom of 66, inside the one sound encode. It measures the encoded result; when the loudness or the true peak
    is still off, it corrects once more by the measured amount (the coffee project's `loudness.py` did the same),
    and only then raises the plain error of 64. The platform targets of 63 stay as they are. The correction moves
    the limiter's ceiling by the measured distance to the true-peak target in both directions (up into unused peak
    room, down on an overshoot), never above the target itself, and adds the measured loudness shortfall to the
    gain. (The stop line is made exact by 69.)
69. (11 Dec 2026) Aim and limit are two numbers. The finisher aims at the profile's `true_peak_dbtp` (−1.5) but
    stops only above `true_peak_limit_dbtp` (−1.0), the most the platform accepts, also in `[finish]`; aiming at the
    stop line itself failed about half the runs. The coffee project worked the same way (aim −1.5, check −1.0). The
    loudness keeps its ±1 LU around the target. (The overshoot after AAC is made exact by 70.)
70. (11 Dec 2026) The AAC sound is encoded at 256 kbit/s by default (the ffmpeg adapter's `audio_bitrate`), and the
    headroom of 66 is 0.5 dB. Measured on three real phonon takes over 96 gain and ceiling pairs: the limited WAV sits
    on its ceiling, but ffmpeg's AAC encoder at 128k overshoots it erratically by up to 1.75 dB (2 of 5 demo runs
    went over −1.0 dBTP), while at 192k and 256k it never overshoots by more than 0.4 dB. The limiter holds sample
    peaks only: on a sound with sharp clicks the true peak can pass the ceiling (1.9 dB on the test's clicks). The one
    correction of 68 catches both, because each overshoot is steady from one encode to the next. 256k costs under 3 MB on a
    90-second video. The limiter still takes about 1.5 LU off a phonon voice, so the correction of 68 runs on most
    takes and lands near −14.5 LUFS, −1.5 dBTP (5 of 5 fresh demo takes passed).
71. (11 Dec 2026) The blank-edge trim (B18) lives inside the image generator adapter, as its last step, so the
    Pictures station always receives a clean picture and no port is added (P6).
72. (11 Dec 2026) The image generator adapter may import Pillow too, for the blank-edge trim of its own picture
    (71, B18): the layer rule keeps Pillow out of the domain, the ports and the application, and names the two
    adapters that handle pixels (the Pillow renderer and the Draw Things image generator). This extends 51. (Widened by 134 and 144: the trim now lives in `pixels/`.)
73. (11 Dec 2026) The Draw Things adapter sends every setting with each request, so settings left over in the app
    never apply (as the coffee project's `ai_art.py` did): the picture size (B10), model, steps, guidance and
    sampler are adapter options in the profile, with coffee's values as defaults (864×1536, `flux_3_klein_i4x.ckpt`,
    16 steps, guidance 1, `DDIM Trailing`); so are the 3 tries 30 s apart (B19) and the largest blank strip, 8% of a
    side (B18). The prompt is the profile's picture style followed by the scene's description; no negative prompt,
    because at guidance 1 the model ignores it. (The size is made exact by 74.)
74. (11 Dec 2026) Draw Things rounds a picture's sides to multiples of 64: asked for coffee's 864×1536, it made
    832×1536. So the adapter accepts only sizes in multiples of 64, from 128 to 8192 (the app refuses others), and
    says so plainly; the default is 896×1600, the nearest such size to 9:16 and a little sharper than coffee's (B10:
    the file has the profile's size).
75. (11 Dec 2026) The vision port's yes/no question also receives the picture's description and the kind of
    questions, checks or facts, asked in separate calls. The adapter sets the thinking level per kind from its options
    (checks `low`, facts `medium`, B21) and gives the description with fact questions (B17). This settles the open
    point from the T1.6 review.
76. (Since 115 a page may turn the ranking off, and Molmo, 117, cannot rank. 11 Dec 2026) The hook's options are ranked (B12) by the same vision model, one adapter per port, at the facts
    thinking level, with a fourth fixed prompt file, `prompts/picture-rank.md` (extending 30). The coffee project
    ranked with Claude Sonnet; a second ranking model is not taken now, and could come later as its own adapter.
77. (What it says of Strata's unloading is corrected by 102. 11 Dec 2026) The Strata adapter sends each picture as a 768-px JPEG, as the coffee project did, so it may import
    Pillow too (extending 51 and 72: the three adapters that handle pixels). Measured on the real app: a first look at
    an 896×1600 PNG took 20–27 s, the same picture as a 768-px JPEG 5–8 s, with the same answers. Strata has no public
    unload call (its window's button uses a private, token-guarded one, which we do not use because it is
    undocumented); its own "Unload after idle seconds" setting frees the memory (B97), and since 97 its release
    waits for that.
78. (11 Dec 2026) When the vision model gives no readable answer, even after asking twice, its yes/no question
    says so as its answer (no answers at all) instead of inventing "no" to every question, the way the image
    generator says it made nothing (32). The Pictures station then flags that the checker could not answer,
    naming the likely cause, rather than failing a good picture as weak (12). A reply with fewer answers than
    questions counts as unreadable too, so no question is failed that the checker never answered. A ranking with
    no readable answer keeps the given order, which is harmless.
79. (11 Dec 2026) The profile's standard picture questions live in `prompts/picture-check.md`, as two lists under the
    headings `## Check questions` and `## Fact questions`, one question per `- ` line (B15, B16). The rest of the file
    is the judging prompt sent with every question. A generated picture is asked its checks in one call (the brief's
    `Must show` questions, then the profile's check questions) and its facts in another, with its description (75,
    B17). A profile without one of the headings asks no questions of that kind.
80. (11 Dec 2026) Pictures are made in rounds across all scenes (11, B24): a round paints option k for every
    generated scene that has no passing picture yet, then checks all of them. The first option that passes every
    check and fact is taken and no more are painted for that scene (B11), except the hook (scene 1), which gets every
    option; the vision model then ranks the ones that pass (76, B12). How many options a description gets is set in
    a new `[pictures]` table, `options` (coffee: 4). Scenes with nothing after the main description go through the
    same rounds with their `Backup` description.
81. (The tie is changed by 118. 11 Dec 2026) Near pass (B13, B14). After the main description's options, a scene with no passing option takes
    the first option that missed exactly one of the brief's `Must show` questions (answered no, not unanswered) and
    passed every profile check and every fact; such an option is always among the closest, and looking for it
    first stops a tie from hiding it. Otherwise the scene goes on to its backup. After the backup (or with no backup), it takes the closest
    option of all, whatever it missed. Closest means the fewest missed questions; a tie goes to the earlier option.
    An option the checker could not answer (78) counts as missing every question. A near pass is flagged with the
    questions it missed, and the report lists them. If no option of a scene was painted at all, nothing usable is
    left and the run stops (B94).
82. (11 Dec 2026) Every option is kept: `pictures/scene-N-K.png` for the main description and
    `pictures/scene-N-backup-K.png` for the backup. The job's Pictures record for the scene lists each option (its
    file, which description, its answers, passed or not) and marks the chosen one (B22).
83. (11 Dec 2026) The three picture taste checks of B07 are named engine checks, each switched on with its limit or
    words in the profile, and each only warns. Words are language content, so they live in the profile (34):
    `question_words` warns when a `Must show` question has a word the profile lists (coffee: "how many", "blur",
    "oval", "empty": a count, a camera effect, a fine shape, empty space); `printed_words` warns when a picture or
    backup description has one (coffee: "text", "logo", "letters", "newspaper", "book", "sign"). `library_pictures`
    counts the scenes whose `Image` is found in the page theme or `shared/` rather than the video's folder: more
    than its `max` (coffee: 3) warns, and one used for scene 1, the hook, always warns.
84. (Since 117 the page uses Molmo, not Strata, and since 115 the hook stops at its first pass. 11 Dec 2026) The descriptions-only demo is its own page and video: `profiles/painted` and
    `videos/painted/brief.md`, the same three-scene coffee story as the demo (67) but every scene a `Picture` with a
    `Backup` and `Must show` questions. The profile is the demo's with Draw Things and Strata in place of the fakes,
    `[pictures] options = 3` (the hook paints all 3), and coffee's prompts: the picture-book painting style, the
    standard check and fact questions (79) and the art director's ranking brief (76). The demo stays all supplied
    pictures, so a newcomer can make a first video without Draw Things or Strata.
85. (11 Dec 2026) Strata is ready when it lists the model, loaded or not. With "Unload after idle seconds" set (coffee:
    120 s, under Settings → Serving), Strata frees its 11 GB while pictures are painted and loads the model again on
    the next question, a few seconds slower (coffee's strata notes). Requiring "loaded" would stop `reel doctor` and
    `reel make` whenever the idle unload had already happened. A model Strata does not list is still not ready.
86. (11 Dec 2026) The motion port says whether it made a clip, like the image generator and the voice (32): a motion
    tool that makes nothing leaves the scene as its still picture, flagged for the report, and the run goes on (B94).
87. (Changed by 124: a clip no longer opens on the still picture, and it plays forward only. 11 Dec 2026) A clip is a folder of numbered frames at the video's size, `clips/scene-N/0000.jpg` onward, whose
    frame 0 is the still picture itself, so a scene opens (and dissolves in) on the painting. The renderer shows one
    clip frame per video frame and plays the clip forward then backward for as long as the scene lasts (B42). A
    moving scene has no camera move: the timeline gives it the still camera whatever the profile's default.
88. (Ended by 125: Wan, OpenCV and NumPy are removed. 11 Dec 2026) Motion is made by Wan 2.2 in the Draw Things app (`use = "drawthings"` for the motion port, in
    `adapters/drawthings/`, beside the painter), then optical flow bends the sharp original, as coffee's `move.py`
    did (B40). Optical flow needs OpenCV and NumPy: two new dependencies (`opencv-python-headless`, `numpy`),
    imported only by this adapter, which an import-linter contract enforces as it does for Pillow (51). The Wan
    settings, the motion size and the strength numbers are adapter options with coffee's values as defaults.
    Wan's own `style` and `avoid` words are adapter options too, set in the profile, because they are Wan's alone like
    its model name; the brief's `Motion` line stays the content. A Wan call that times out is a temporary error, not
    "made nothing": a clip takes minutes, so the manager decides whether to wait and try again.
89. (Replaced by 124, then ended by 125. 11 Dec 2026) A painted picture is one layer, so the motion weights are a vertical ramp: nothing moves at or below
    the profile's ground line, and motion grows to full towards the top (B41, options of the motion adapter). Coffee
    also made the background move less, but that needed its props drawn on separate layers; with one painted
    picture there is no background layer, so that part moves to "Not taken".
90. (The rule still holds; its reason "Wan draws people badly" is old, Wan is gone since 125. 11 Dec 2026) A moving scene (B43) is a wrong brief when it names a camera move other than the profile's still
    move, when a Text or Sound line has a timing cue, or when its picture description has a word from the profile's
    `[motion] people_words` (words are language content, 34; coffee: "person", "people", "man", "woman", "hand",
    "face", "child"). Wan draws people badly, and a cue cannot land on a looping clip. Because this refuses a brief, a
    people word matches only at the start of a word ("hands", «মানুষের» match; "surface", "Germany" do not), unlike
    the warning checks, which match inside words. A short word still catches longer ones that start with it
    ("man" catches "many"); such a moving scene is reworded.
91. (Its last line is old: NumPy is gone since 125. 11 Dec 2026) The Check station reads the finished video through a new port, the video inspector: the video's
    length, small grey frames at the frame rate, the sound as samples, and the frame at a moment saved
    as a picture. Its one adapter is ffmpeg, fixed in the wiring like project files (29) (the fake one beside the fake
    finisher, whose "video" is a placeholder), and `reel doctor` checks it like any tool. The fault rules (B54, B60)
    run in the station in plain Python on the small frames and samples, so they are tested with made-up frames and
    need no new dependency (coffee's `check_reel.py` read and judged in one script with NumPy; NumPy stays in the
    motion adapter, 88).
92. (11 Dec 2026) Each fault of the finished video is a named check in `[checks.*]`, like the brief checks: the
    engine names it, the profile turns it on and sets its limit (for example `[checks.held_view] max = 9` seconds,
    coffee's numbers as the starting values). The numbers a detector needs to tell a fault from noise (the small
    frame size, what counts as no change) are named constants in the engine. A fault is a flag of the Check station
    naming the time and the scene; it never stops the build. A too big video is not a Check fault: the finisher
    already refuses it (`[finish] max_megabytes`, 64). A frozen picture is coffee's rule, not a long hold: where the
    timeline says the picture moves (a camera move's `seconds`, a playing clip), the change from frame to frame stays
    under a tiny level for longer than `[checks.frozen_seconds] max` (1 s). Holds are planned, so a long one is the
    held view (T4.2b) or `picture_seconds`, never "frozen".
    A picture is meant to change at once at a cut, at the end card and when a label appears (labels pop in, they
    do not fade in), so a one-frame jump at those moments is planned, not a fault.
    The hook's "nothing popping in" (B54) compares the change in the first half second with the change in the next
    half second, not frame 0 with the frame at 0.5 s as coffee did: our first scene pushes the camera in from frame
    0, which alone changes the picture by 6 to 10, while a picture that fills in changes much more at first.
    Its blind spot: a picture that fills in slowly, over a second or more, changes both halves alike and is not
    caught (a fade from black still is, by the full first frame).
93. (11 Dec 2026) The contact sheet (B61) is drawn by the renderer, like the look sheet (51), from the frames the
    inspector saved: one small picture for every scene change and every flagged moment, with its time and scene
    under it, in `output/<id>-<n>-check.png`.
94. (11 Dec 2026) The vision check of the finished video (B62, and the hook's readable title, B54) uses the vision
    port with a new fixed prompt, `prompts/video-check.md`: `## Scene questions` are asked of a frame near the end
    of each scene, once every label is on screen (a label shows until its scene ends) and before the text fades,
    `## Hook questions` of the first frame, and `## Whole video questions` of the contact sheet (one consistent
    look). A "no" or no answer is a flag; the build goes on.
95. (11 Dec 2026) Check is up to date only while the video file is the same: its "made from" holds the fingerprint
    of the recorded video and its file name (a rebuild can be byte for byte the same), its check settings and
    `prompts/video-check.md`. A video deleted by hand and rebuilt is
    checked again (the T2.6b note).
96. (11 Dec 2026) A label that is too wide or of low contrast is found by `reel check` before the build, since both
    come from the brief and the profile, not from pixels: the renderer says which texts have a word wider than
    `[text] widest_line` (a warning that is always on, like 54; the title is measured too, at its size), and
    `[checks.label_contrast] min` (4.5, the usual contrast ratio) is compared with the label colour against its pill
    colour. A label shown too briefly is `[checks.label_seconds]`.
97. (Corrected by 102, and there is no Wan since 125. 11 Dec 2026) Strata's vision model (about 11 GB) and Wan cannot be in memory together on a 16 GB Mac: Strata
    crashed while Wan made a clip. So Strata's release, called by the pipeline when the Pictures station is done
    (B97), now waits until Strata says its model is unloaded, which its own "Unload after idle seconds" (120) does;
    it checks every few seconds, up to `release_wait_seconds` (an adapter option, 180 by default). It waits only when
    this run asked Strata something and the model is still loaded, so an unchanged rerun does not wait. It still
    raises nothing (the tool port's rule) and never calls the private unload (77). A build that checks pictures is
    about 2 minutes longer. Check asks Strata too (94), so a run whose video is checked also ends about 2 minutes
    later, waiting for nothing after it; that is accepted to keep one rule. Whether Draw Things still holds Wan when
    Check needs Strata is measured in T4.1c; until then the painted `reel make` is unproven.
98. (11 Dec 2026) The label pill and the title's outline sit outside `[text] widest_line`, so a profile whose
    `widest_line` plus twice `label_padding`, or plus twice `title_outline_width`, is wider than the video is a profile
    error: a word that fits its line would still run off the frame. (Today: 960 + 2 × 28 = 1016 of 1080.)
99. (12 Dec 2026) The Review station's answer comes through a new tool port, the art reviewer: two sheet pictures
    (the video's and the reference's) and the review prompt in, the reviewer's raw answer text out, or nothing when it
    gave none. The profile chooses its adapter like the other tool ports (29, now ten). The first real adapter runs
    Claude headless (`claude -p`, allowed only to read the two sheets), as coffee's `art_review.py` did; the owner
    chose it for its art judgement, knowing the sheets leave the Mac and use the owner's Claude usage. A usage limit
    is a temporary error naming the reset time, so the manager waits (B93, coffee's L56). The station builds the
    prompt, reads the scores from the answer, asks once more when the answer is broken and keeps the raw answer (B73).
    Strata is a possible later adapter.
100. (12 Dec 2026) The profile's `[review]` table names the reference video (an asset name, looked up like any
    asset), the parts with what each means, the bar (overall at least 7, no part under 6) and the seconds between
    frames on a sheet (1.5); `prompts/review.md` holds the art director's prompt and the house lessons (B74). A
    reference video is large (coffee's is 81 MB), so it is not kept in git: the painted page expects coffee's
    approved video copied to `profiles/painted/theme/reference/painted-reference.mp4` (the coffee-bd page:
    `profiles/coffee-bd/theme/reference/coffee-reference.mp4`), and a missing one is a profile
    error naming that path.
101. (12 Dec 2026) When the art reviewer's answer cannot be read twice, the build has no review: nothing is flagged and
    the job ends normally (the review only advises, B72); both raw answers are kept and the report says "no review".
    The profile's `prompts/review.md` may use three placeholders the Review station fills in: `{parts}` (the parts and
    what each means), `{scenes}` (each scene with its start and end time) and `{sheet_seconds}`. Other braces, such as
    the JSON shape the answer must follow, are left as written. The reference video is an asset name in `[review]`
    (`reference/painted-reference.mp4`), looked up like any asset.
102. (Its lines on Wan are history since 125. 12 Dec 2026) Corrects 77 and 97 after reading Strata's own docs (github.com/Niko1221/Strata, docs/DETAILS.md,
    "Sharing the GPU with other programs"): Strata keeps its model loaded until the app closes; its "Unload after idle
    seconds" (`idle_unload_s`) is off by default and set in the app under Models → Expert mode → Expert settings. It
    also has a documented unload call (`POST /unload`), but only on the engine's own address, which needs its API key;
    we do not use it. The painted page now does what coffee did: it does not wait (`release_wait_seconds = 0`), and
    Wan runs beside Strata while macOS swaps. The 11 Dec crash happened while a second Strata server (started 8 Dec
    from the terminal) was also running; it was stopped. The wait stays an option for a Mac where this fails.
    Later on 12 Dec the owner set Strata's "Unload after idle seconds" to 180 (it applies once the model is loaded
    again). The painted page still does not wait: Strata now frees its memory about 3 minutes into a 5-minute Wan clip.
    If a moving build fails, set `release_wait_seconds = 240` so Wan starts only after Strata has let go.
103. (121 adds `reel clean`, 122 adds `reel script`, 150 adds `reel export` and `reel connect`, 153 adds `reel insights`, 155 adds `reel detail`, 156 adds `reel sync` and `reel list`, run without asking, 149 replaces `ollama pull phonon` with the five mlx-audio lines and adds mlx-audio to the tools never driven by hand. 12 Dec 2026) An agent works reelfactory only through its commands: `make check`, `reel doctor`, `reel check`,
    `reel make`, `reel status` and, since 153, 155 and 156, `reel insights`, `reel detail`, `reel sync` and `reel list` (they only read and cost nothing, and `reel detail` writes nothing but its `detail.html`, so no asking; `reel sync` writes only found records, `insights.json` and the cache, 156). It asks the owner before every `reel export`, `reel export next` too (only `reel export next --show` needs no asking) (it puts a video on a channel, even as a draft) and never runs `reel connect` (it needs the owner's browser and login). It never drives a tool by hand (no direct calls to Draw Things, ComfyUI, Strata or Ollama,
    no hand-run ffmpeg, no one-off scripts). It customizes only when the user asks to change an existing reel, and
    then only that video's own files in `videos/<id>/`, ending with `reel check` and `reel make`; engine code, a
    profile or a prompt never changes for one reel (the verdict table of a page's guide is the one exception, decision 105). During setup only, and after the user says yes, it may run the install
    commands `docs/setup.md` lists (`brew install`, `brew services start ollama` (for Molmo), the five mlx-audio lines of step 2, the reference
    video copy). The setup skill (`.claude/skills/reelfactory-setup/`) follows this.
104. (17 Dec 2026) The Bangla voice (T6.2) is ElevenLabs, through its API, the voice the coffee reels used. An
    experiment on 17 Dec with OpenAI's voices (gpt-4o-mini-tts and tts-1-hd) spoke Bangla clearly (five of eight
    files transcribed back word for word; `৩৫০ টাকা` written as digits came back «তিনশ পঞ্চাশ টাকা», which confirms
    the number rule), but the owner liked none of them. Development uses the owner's free ElevenLabs plan, whose
    API works but whose sound is non-commercial: a paid plan is needed before a reel is posted (owner gate 6). API
    keys live in the project's `.env` (git-ignored, never committed); the adapter reads its key from there, and
    `reel doctor` names a missing key with its fix. Gate 5 is passed by the manager; gate 6 (does Bangla sound good
    enough to post, and the Bangla number table of T6.1) is the owner's.
105. (17 Dec 2026) The studio guide of a page is one file an agent reads: `profiles/<page>/guide.md` (the fixed name,
    decision 30). For coffee-bd it holds, in order: the page, how to work (write `videos/<id>/brief.md`, loop
    `reel check`, never `reel make` unless asked, decision 103), the house rules (each with its lesson number),
    spoken Bangla, the limits the engine checks (with the numbers of the profile), the brief template (between
    `brief-template` markers, so a test reads it with the real brief reader) and the verdict table (B101). The map
    from every L number of the old coffee project to where it went (an engine check, a guide rule, a prompt, an
    engine behaviour, or "not taken") is `profiles/coffee-bd/lessons.md`, for humans; `tests/test_lessons_map.py`
    keeps it complete (B100). A project skill, `.claude/skills/reelfactory-write-brief/`, tells an agent how to
    write a brief from the guide and stop at a passing `reel check`. The guide's verdict table is the one profile file an agent may change: when the user gives a verdict on a video, the agent adds the row. The guide also tells which limits `reel check` shows and which only `reel make` tests, so the agent counts those itself.
106. (Amended by 109: how a case suffix is said. 17 Dec 2026) The Bangla text normalizer is a new adapter, `adapters/bangla/`, chosen with `use = "bangla"` and
    the same `pronounce` option as English (B32). Own rules, no number library (40), driven by the example table
    `tests/adapters/bangla/examples.toml`, which the owner checks at gate 6. Numbers are said as people in Bangladesh
    say them: every number to 99 has its own word (a table); hundreds join «শো» («দুশো», «তিনশো বিশ»); above a
    thousand the groups are হাজার, লাখ, কোটি (so `১,০০,০০০` is «এক লাখ»); halves have their own words («দেড়শো»,
    «আড়াইশো», «সাড়ে তিনশো», «দেড় হাজার», «আড়াই লাখ»). Both digit scripts are read. Year rule: a four-digit number
    from 1100 to 1999 is said in hundreds (`১৯৭১` «উনিশশো একাত্তর»), unless it has a comma, a unit word after it, a
    percent, a count suffix (টা, টি, জন, গুলো ...; every other suffix keeps a year a year: `১৯৭১-এর`, `১৯৭১-তে`), or is
    a half like `১৫০০` (an amount, «দেড় হাজার»); a year word after it (সাল, সালে, সনে, খ্রিস্টাব্দ, বঙ্গাব্দ) makes it a
    year whatever else; every other number is plain (`২০২৮` «দুই হাজার আটাশ»). `৳৩৫০` is «সাড়ে তিনশো
    টাকা» (with decimals, «... টাকা পঞ্চাশ পয়সা»); `৮০%` is «আশি শতাংশ»; a decimal says «দশমিক» and each digit, except
    a half after a whole number from 1 to 99 (`২.৫` «আড়াই»); a range `১০-১২` is «দশ থেকে বারো». A number is one piece
    (its unit word after it stays its own piece); a suffix stays joined (`২০০টা` «দুশোটা»), so a cue on the written
    word still finds it. Ordinals `১ম` to `১০ম` are words («প্রথম» ... «দশম»); a percent is said before a suffix (`৫০%-এ` «পঞ্চাশ শতাংশে»); the day suffixes belong to days only: `১লা` «পয়লা», `২রা`, `৩রা`, `৪ঠা`, `৫ই` to `১৮ই`, `১৯শে` to `৩১শে` («একুশে»), and on any other number raise the named error. A leading minus or dot, a leading zero (a phone number) and a comma that is not a grouping are refused too, never read wrongly. A number it
    cannot say (over 10^14, an ordinal past ten, a broken shape) raises the named error (42).
107. (17 Dec 2026) The ElevenLabs voice (T6.2): a new adapter `adapters/elevenlabs/`, chosen with `use = "elevenlabs"`,
    plain urllib (47). It speaks `POST /v1/text-to-speech/{voice}` with the model `eleven_v3` (since 111 coffee-bd
    uses `eleven_v4`) and asks for raw `pcm_24000`, which it writes as a WAV with Python's `wave` module, so the aligner and the
    mix get the same file as from phonon. Every voice choice is a profile option, none is in code: `voice` (coffee-bd
    started with George, a built-in voice the free plan allows; now Liam, 112; Rahat is a library voice that needs a paid plan, a
    one-line change), `mood_voices`, `mood_tags` (a v3 audio tag put before the text sent to ElevenLabs only, never into
    the spoken text), `nearest_moods` (B33), `model`, `language`, `stability`, `similarity_boost`, `style`, `speed` (only
    those set are sent), `output_format`, `url` and the two timeouts. The API key is not an option: it is read from the
    project's `.env` (or the environment, which wins) by the wiring, which hands it to the adapter; the adapter reads
    no file and no environment, and never prints the key or puts it in a message. So changing the key respeaks
    nothing (B31), while changing a voice option does. Readiness only looks up the voices (free, decision 48): no key,
    a key that is not accepted (401) and an unknown voice each stop with their fix. A paid-plan refusal while speaking
    (402 `paid_plan_required`) is a clear stop with the fix, not a skipped line; 429 and 5xx are temporary errors (B93),
    with the retry time when the answer has a `Retry-After`. Not done here: the brief has no way to write a laugh or
    a gasp (B34 stays open, an owner decision about the brief), and `[softly]` lines are not louder yet (coffee
    found them about 9 dB quieter). Errors are sorted by the body's error code before the status number (ElevenLabs'
    own advice, both body shapes read): `quota_exceeded` (credits used up) is a stop, never a wait; so are
    `detected_unusual_activity`, `paid_plan_required` and a bad key; only 429 (too many at once) and 5xx are
    temporary. Every option written in the profile counts in "made from" (B31), so changing one respeaks every line
    and spends credits: coffee-bd leaves `url` and the two timeouts as commented defaults. No test calls the real
    API, because it costs credits: tests use a played local server. The real tests carry two markers: `real`
    (`make test-real`, which spends nothing here: the ElevenLabs ones are skipped) and `paid`; spending needs
    `--real --paid`, run only when the owner asks, and speaks 2 one-word lines (one in the speech contract test, one
    in `test_elevenlabs_real.py`). The readiness lookups in the tool contract test are free and need only `--real`.
108. (17 Dec 2026) Bangla fonts and word timing (T6.3): "fonts in the coffee theme" is met by coffee-bd naming the
    shared `fonts/HindSiliguri-Bold.ttf`. The asset lookup (video, theme, `shared/`) finds it there, and a global asset
    is kept once and never copied (AGENTS.md), so nothing is copied into the theme. The pause aligner needed no change:
    `।` is already in its default `sentence_punctuation`, so phrases cut there with no change. What did change: a word's
    weight for sharing a phrase's time was its code-point count, and Bangla vowel signs and virama inflate it (a real
    coffee phrase, «সন্ন্যাসী সেগুলো ছুঁড়ে ফেললেন...», came out about 0.24 s off, over B34's 0.2 s bar). It is now the
    number of characters that are not combining marks (Unicode category M), plus 2 as before. That is language-neutral:
    English words have no marks, so English timings are unchanged. Tests prove `।` and `,` cuts and that real
    phrase on a built WAV, and the font check on real coffee text: no missing character with Hind Siliguri, many with
    Inter (B05). B34's laugh or gasp and louder `[softly]` lines stay open (steps 6 gate or 7).
109. (18 Dec 2026) Gate 6, the Bangla number table (amends 106; the owner took the manager's advice). A case suffix
    written after a number with a hyphen (`-এ`, `-এর`, `-তে`) is joined onto the spoken word the way it is said:
    after a word ending in a consonant sound `-এ` and `-তে` give «-ে» and `-এর` gives «-ের» (`২০২৮-এ` «দুই হাজার আটাশে»,
    `১৯৭১-এর` «উনিশশো একাত্তরের», `১৯৭১-তে` «উনিশশো একাত্তরে», `৫০%-এ` «পঞ্চাশ শতাংশে»); after a word ending in a
    vowel sign `-এ` and `-তে` give «-তে» and `-এর` gives «-র» (`১৯৮০-এর` «উনিশশো আশির»); after a final ই or উ
    letter `-এর` gives «-য়ের» (`১৯৯০-এর` «উনিশশো নব্বইয়ের»). A year with such a suffix is
    still a year. A cue on the written word still finds its spoken words. Kept as built: money from 1100 to 1999 said
    in thousands (`৳১২০০` «এক হাজার দুশো টাকা», clear in a price); a count suffix makes an amount (`১৯৭১টা`); the
    «উন» spellings (উনত্রিশ ...), which only the voice receives and which sound the same as «ঊন».
110. (The voice is changed by 112, then 123. 18 Dec 2026) Gate 6, the voice and the look of coffee-bd. The owner heard the first Bangla video with George: "perfect
    for BBC podcast or some kind of story telling not marketing". So the page's voice is Rahat (the owner's choice; it
    needs a paid ElevenLabs plan, and so does posting), every mood the page uses has an ElevenLabs tag (until now the page
    set none, so every `Mood` was ignored), and the voice is set to its most expressive (`stability = 0.0`; if it
    misreads words, go back to 0.5). The guide asks for a lively voice that speaks to the buyer, no longer a calm one.
    The same video showed two children nobody asked for: the style prompt no longer says "Children's", and a new check
    question refuses faces (L17). The second part and the mood tags are the manager's recommendation, taken when the
    owner answered "Rahat". All of it is in the profile, none in the engine.
111. (18 Dec 2026) coffee-bd speaks with ElevenLabs' newer model, `eleven_v4` (the owner's choice; corrects 107, which called
    v3 the only model for Bangla). ElevenLabs' docs list Bengali for it and promise better emotion and audio tags. It takes
    the settings `stability` and `similarity_boost` only, not `style` or `speed`. The free plan's API allows
    it with a built-in voice (the two-word paid test passed with Liam on 18 Dec). Also found there: every built-in voice (George, Liam ...) expires on 31 Dec
    2026, and their replacements are library voices, which the free plan's API refuses.
112. (Since 123 coffee-bd's voice is one take from the website, so Liam no longer speaks its reels. 18 Dec 2026) Until the owner has a paid ElevenLabs plan, coffee-bd speaks with Liam (`TX3LPaxmHKxFdv7VOQHJ`), a built-in
    voice ElevenLabs describes as energetic and suitable for reels, with the mood tags of 110 (the owner's choice: "Use
    liam with mood"). It is a trial voice: the free plan's sound may not be posted, and Liam expires on 31 Dec 2026. Rahat
    stays the voice the owner wants; after the upgrade it is a one-line change in the profile that respeaks every line.
113. (18 Dec 2026, the manager, on the owner's "complete the project") Step 7's other image provider is OpenAI's Image API: a
    new adapter `adapters/openai/`, chosen with `use = "openai"`, plain urllib (47), the key `OPENAI_API_KEY` from `.env`
    handed in by the wiring (104). Model, size and quality are profile options; the size is 1088 x 1920 (sides must be
    multiples of 16), and it asks for PNG, so it writes the bytes as they come and needs no Pillow. It does not trim blank edges
    (71): that cured Draw Things' paper borders; the picture check still asks about blank strips. A prompt OpenAI's safety check
    blocks is a weak result (that option is skipped and flagged); a missing or refused key, used-up credit or a refused request
    is a stop with its fix; rate limits and server errors are tried again a few times inside the adapter, then are a
    temporary error; a timeout or a dropped connection is a temporary error at once, because the picture may already be billed.
    Readiness looks up the model, which costs nothing. The proof is a second page with its own small brief.
    Real calls cost money: tests marked `real` and `paid` only, and only when the owner says yes.
    The proof page is `profiles/openai-demo` with `videos/openai-demo/brief.md` (T7.1b): 3 scenes, no motion, `options = 1`, so a
    build asks for 3 pictures (6 at most), and `retries = 0`, because a picture that timed out may already be billed, so asking
    again is the owner's choice (changed by 114: first written because the station recorded pictures only when all were done, 35). Its vision model is a fake, so nobody checks the pictures. The engine
    did not change: only the adapter and its registration. Cost and use: docs/setup.md 4c.
114. (19 Dec 2026, the owner: "complete the project" after the proposal) A painted picture is kept as soon as it is painted; this
    changes 35 for pictures only. Right after each option is painted, the Pictures station writes a small text note beside it
    (`pictures/scene-1-1.png.json`) saying what it was painted from (the description, the picture style, the image generator and
    its options) and the picture file's fingerprint. Before painting an option, the station reads its note: when everything matches and
    the file is unchanged, it keeps the picture and goes on to the check; else it paints. So a crash or a stop no longer loses the
    paintings (18 Dec: 11 pictures, twice), a paid picture is not paid for twice, and a change of the checker alone checks the kept
    pictures again without repainting. An option that could not be painted gets no note and is asked again. To get a new painting of the
    same description, delete its picture file: the scene's record holds the chosen picture's fingerprint, so a deleted or replaced file
    paints that scene again, and its motion clip and the video are made again too (an unchosen option's file does not count). A build made before
    19 Dec 2026 has no notes, so its next `reel make` paints, and for OpenAI pays, again. The job's records are still saved only when the whole station is done. The project
    files port gets one more question: the text of a file in the video's folder, or nothing when it does not exist.
115. (19 Dec 2026, the owner: Strata is too big for the 16 GB Mac, and nobody checks pictures by hand) A question in `picture-check.md` or
    `video-check.md` may end with `(good answer: no)`, and may wait for another: `If yes to "Is a hand visible?": Does it look natural?`. A
    small model answers "Can you read any words?" well and "Is the picture free of words?" badly, and a question that says "answer yes when
    none is shown" it answers no. The adapters only say yes or no; the application works out which is good (`application/asking.py`), and the job
    and the report keep True for the good answer. `[pictures] rank_hook` (true when left out) turns the hook's ranking (B12) off: it then stops
    at its first pass like any scene. The painted pages set it to false. They ask the video check about the main subject only: cut-off
    labels are impossible or warned by the layout (96, 98), and the title and the one look are scored by the art review (99). The owner's bar: a
    fault no viewer notices in 5 seconds is acceptable.
116. (19 Dec 2026) Bare paper at a painting's edges is found by plain code (`application/bare_edges.py`), not by a model: both models
    tried were poor at it or slow, and paper has one colour. The page names it, `[pictures] paper_colour`; left out, nothing is checked. On 135
    coffee paintings it found 6 of the 8 that Strata called bare and refused one that Strata passed, which does show paper. A bare edge is one more bad
    answer, so the next option is painted. The colours come through a new port, the picture inspector: Pillow, fixed in the wiring
    (the fake beside the fake painter). It is not a tool: nothing to load, nothing to be ready.
117. (19 Dec 2026) Molmo 3 (4B) through Ollama is the painted pages' vision model, `use = "molmo"`, in `adapters/ollama/`. One question per request,
    a 768-px JPEG (so this adapter may import Pillow too), temperature 0. Its memory grows with every picture, so it is unloaded after 8 pictures,
    by Ollama itself after 15 idle seconds (so it is gone while the next round is painted) and when its station is done. It cannot rank, so `rank` keeps
    the given order. Tried on 85 judged pictures outside reelfactory (`~/Sites/picture-checker`; the answers were proposed by the agent, not confirmed by the owner):
    4 of 47 bad ones passed and 3 of 38 good ones were refused, hands not counted; it finds about half of badly painted hands, which the
    owner accepts. Its page says some of its training data is for non-commercial use only; the owner accepts that for the coffee page. Strata stays as
    an adapter (`use = "strata"`), not as a fallback. Fine-tuning is not needed now.
118. (19 Dec 2026) Changes the tie in 81: when no option passed, the fewest misses still win, but on a tie the option that breaks the fewest
    page rules (the profile's checks, the edges and the facts) wins over one that misses a `Must show`; only then the earlier one. Found in the first
    Molmo reel: six paintings of one scene each missed one thing, and the engine took one with a child's face over a good one without pouring water.
119. (19 Dec 2026, the owner: "we need a way to add styles without doing a major work") A picture style is one file, `styles/<name>.md`: the
    look, its words for a moving scene and for the art review, and the colour of its bare paper. A brief names one (`style = "clay-miniature"`),
    else the page's `[pictures] style` is used; one style per video. A page's `picture-style.md` then holds only the page's own rules, and
    the look comes before them. The profile loader joins the two. A page without `[pictures] style` (openai-demo, demo, sample) keeps its whole look
    in `picture-style.md` and refuses a brief that names a style, so two looks never mix. Moved for coffee-bd and painted: their old videos paint
    again on the next `reel make`. The hand question stays as it was. "Are the hands or arms twisted,
    doubled or melted?" was tried for paper and clay and refused all 6 hand paintings, good ones too; the old one refused 12 of 12 in paper and chunky clay
    but passed a hand in `clay-miniature`. Paper-cut was tried and dropped: the
    owner does not consider it viable for video. The styles are `gouache`, `clay-miniature`, `realistic-photo` and, since 21 Dec, `flat-lantern` (the owner's choice; coffee-bd's default since 126).
    The review's reference video stays the page's, and the prompt says to compare quality, not style.
120. (20 Dec 2026, the owner: "videos folder will be completely ignored") Git ignores all of `videos/`: a reel, its brief too, stays on
    the Mac that made it. Only the files of `demo`, `sample`, `painted` and `openai-demo` that were already tracked stay, because
    the tests and the setup guide use them.
121. (20 Dec 2026, the owner: "a logic so deleting is easier and safer") `reel clean` frees disk space: 96% of `videos/` was the
    temporary frames in `work/`, which no later run reads. It shows what can go; only `--delete` deletes. A video is cleaned only when its
    job has the render and the report, the recorded mp4 exists, and its last run was before today (the Mac's own day, not UTC) and at
    least 12 hours ago, because a rebuild over midnight still holds the old report. Any doubt keeps the folder and says why. The project files port
    gets two methods, the size of `work/` and deleting it; neither takes a path, so nothing else can be deleted. Finished
    videos, pictures, voice and clips are never touched. Moving whole old videos to Google Drive is an idea for later, not decided.
122. (21 Dec 2026, the owner: copying, downloading and renaming every line from the ElevenLabs website is slow and boring) `reel script <brief>`
    prints the reel's whole spoken text in one piece, to paste into a voice website once: every line in order, numbers as words, the mood's
    tag in front. It speaks nothing and writes no file; an error goes to the error output, so `| pbcopy` never copies one. The voice
    adapter says how it writes a line (`text_to_send`), and `reel make` sends the same text. The break between lines is the profile's
    `[voice_script] line_break` (a blank line when left out), not a voice option: those count in "made from" (B31), so changing one would respeak every
    line. Cutting the one download into lines is 123.
    The free plan's sound stays non-commercial, from the website too.
123. (127 adds a second way to cut, for a fast take. 21 Dec 2026, the owner: "sure", after the first real take) A page with a `[voice_take]` table gets its voice from one supplied sound file per video,
    `videos/<id>/input/voice.mp3`, cut into lines; its voice adapter then only writes the text of `reel script` and is never asked to speak
    or to be ready. The first take (Rahat, 11 lines) has 0.85 to 1.52 s between lines and at most 0.46 s inside one, so the breaks are clear.
    ffmpeg finds the pauses and cuts, behind a small port, the take cutter; plain code (`application/take_cuts.py`) chooses where: every line must get a
    stretch whose talking time is within `length_tolerance` of what its text suggests, and of all ways that fit, the longest pauses win. When none
    fits, the run stops and names the lines; it never guesses. A long pause left inside a line is flagged for a listen. A missing take stops
    `reel make` and `reel doctor` before anything is made; `reel check` does not ask for it, because the brief comes first. A new take is
    cut again (its fingerprint counts); a line edited after the take was made stops the run, because the new words are not in it. A changed
    `Mood` alone is not noticed. A short line said twice can slip through when it is small beside its neighbour: its pause is then flagged. A separate station does this
    (`application/voice_take.py`), so the speaking one did not change. coffee-bd uses it; since 143 the page's own voice, now IndicF5, speaks when the take is missing.
124. (Replaced by 125: Wan is removed. 21 Dec 2026, the owner: "current video effect is useless", then "text to video", "1/2 video that necessary for our reels", "matches the choose
    style") A moving scene is filmed by Wan from words alone, and Wan's own frames are shown. This replaces 88's optical flow and 89, and changes 87:
    a clip no longer opens on the still. Why: bending a painting by 14 pixels cannot make steam rise, and Draw Things ignores a first picture for
    this model (tested 20 Dec at full strength: it filmed another glass). The words are the Motion line, the Picture description and the style's
    whole look, so the clip wears the brief's style; the motion port takes that text and no picture. Wan runs at the size and rate it was made
    for, 704 by 1280 at 24 frames a second, 81 frames: about 22 minutes a clip. Draw Things hands over each frame with two pixels swapped in
    every block of 2 by 2 (a fine mesh on every edge); the adapter puts them back, and leaves right frames alone. The clip keeps its real speed,
    its last 12 frames are blended into its first, and it plays forward only (B42). A moving scene needs a Picture, not an Image. The still is
    still painted: it is what the scene shows, flagged, when Wan makes nothing. The filmed scene has its own objects and room, so coffee-bd
    allows at most 2 in a reel, where the voice tells of something happening; its limit of zooming scenes went from 8 to 10 to make room.
    Wan cannot match every look: its gouache was acid yellow-green beside the muted paintings and hardly moved, while photo and clay fit. So a
    style file says `filmed = true` once it was seen to work, and `reel check` refuses a Motion line in any other style.
    No model checks the clip itself against `Must show`: only the finished video's frames are looked at.
125. (22 Dec 2026, the owner: "Lets remove the wan", then "Remove everything") Wan is gone: its adapter, tests, settings, model files, and
    OpenCV and NumPy, which only it used (this ends 88 and 124). Why: 22 minutes a clip for a weak picture, and the better video models need more
    memory than a 16 GB Mac has. The motion port, its station and its fake stay, so another tool can be added as one new adapter. Until then no
    style file says `filmed = true`, so `reel check` refuses every Motion line in a picture style, and coffee-bd allows 0 moving scenes. Its
    scenes move by the camera.
126. (22 Dec 2026, the owner: "choose lantern style to coffee-bd", "the testing phase is over") coffee-bd's default style is `flat-lantern`, for every
    reel; `gouache` stays for a brief that names it. A video whose brief names no style (gate5-fresh-beans) would paint again in lantern on its next `reel make`.
    The old coffee project's plan, briefs and research are copied to `profiles/coffee-bd/marketing/`, tracked by git; the engine never reads them.
    There `fact-bank.md` is edited by hand: the old script that built it was left out, because it renumbers the facts the plan points to. A fact is
    verified (its source opened) when its reel is written, not the whole bank at once. The old project's finished reels are in `archive/coffee-reels/`,
    which git ignores: they are to look at, not to post, and good stories are made again in lantern. Two reels a week, the first 12 posted by hand.
127. (23 Dec 2026, the owner: "Same script why should i download the audio again?") A fast voice take is cut by the script's punctuation. This adds to 123:
    its long-pause rule is tried first and is unchanged; only when that fails are all stops of 0.1 s or more matched to the commas, full stops
    and line ends of the script (`application/take_phrases.py`), and the closest match is used. Why: in the take of 05-grind-three-rules some
    commas have longer stops than some line ends, so length alone cannot find the lines, yet every line was there.
    The match may miss the script by `most_misfit`, 0.12 of the talk. Measured on 8 real takes: the fast one misses by 0.08, the closest wrong
    script by 0.149; with one line left out of or doubled in the script, all 186 tries were refused. Only one fast take was there to measure on,
    so the limit may need another look. The page's `shortest_break_seconds` stays 0.6.
128. (Changed by 137: 1 to 4 special moves, not 3 or 4; 129 adds to it. 23 Dec 2026, agreed with the owner: camera moves with a meaning) The camera can also pull back, pan, tilt and crane, not only push in. This adds to 50.
    A move says where the camera looks at its start and its end, across and down, each as a share of the spare picture (0 is the left or top edge,
    1 the right or bottom, left out the middle), so no move shows an empty edge. Every move starts and stops softly, the push in too. The move
    names, which of them are special, which is the crane and which pairs are opposites are all in the page's settings: the engine knows no move
    by name, and a check that names a move not in `[camera].moves` stops the profile from loading. coffee-bd has 8 moves; a reel has 3 or 4 special ones
    (`reel check` warns above 4), at most 1 crane, no pan or tilt straight after its opposite, the follow call stays still, and every other scene
    pushes in or is still. A move needs a reason in its line (the guide's table). Limits: a painting is flat, so the camera slides over it and near
    and far things do not move apart; a slide zooms in first (at 1.2 there are 216 pixels to slide across and 384 up or down in 1080 by 1920, so
    tilts look stronger than pans); the soft start moves less in the first second. An old reel's video is made again on its next `reel make`
    (the push in changed), but its pictures and voice are not. Pictures cut into layers and wider paintings are not taken now.
129. (23 Dec 2026, after gate 13: the owner, of 07-camera-test: "Camera test 1 looks better"; the two points below are the manager's
    recommendations, not answered by the owner) This adds to 128. coffee-bd allows 11 moving scenes, not 10: a reel of 12 scenes moves in every
    scene but the follow call, which stays still. The 10 kept room for filmed scenes, which are gone (125). And a pan zooms in first, so a row as
    wide as the picture is cut at the frame's edge (07-camera-test, scene 4): a pan needs a row narrower than the picture.
130. (24 Dec 2026, the owner: "yes to all three", of `reports/Maps and visuals for lantern reels.md`) The line decides the kind of picture. The owner
    chooses the menu: painted scene (the default), inside view, steps, comparison, amount. The brief's writer (for coffee-bd the coffee-director)
    picks from it while writing the brief, before the voice take; the owner sees the choice with the script and may say no; the engine never
    chooses. 0 to 2 special pictures in a reel, no minimum: judgement, not research. The table is in the guide.
    An agent may supply an exact picture made from a trusted source, not only the user, and this changes 5 a little. The engine still draws
    nothing and does not check an `Image`.
    A real-geography map was tried and refused the same day (`videos/coffeehouse-map-test`): "The map is terribly failed", "It does not add any value". So a
    special picture must show something the voice does not already say.
131. (24 Dec 2026, the owner: "yes, add the travelling cup and rebuild scene 2") A small picture may travel over a scene's picture, as in the old
    coffee project's first coffeehouse reel. The brief names a `Traveller` (a see-through picture file) and two or more `Stop` lines, each a name, a
    point in pixels of the finished frame, and a cue. The traveller is at each stop when its cue is said, and the stop's name, an ordinary label,
    shows below the point from then on. The look (size, trail, how far the way bows) is the profile's `[journey]` table; a page without one may not use
    a Traveller. The camera holds still, so the points stay on the picture. This narrows 5: the engine still draws no illustrations, but it draws
    the dotted trail. The path is plain geometry in the domain (`route.py`), drawn by `adapters/pillow/journey.py`. The owner, of
    `videos/coffeehouse-map-test`: "That moving cup is much better", so it is on the guide's menu.
132. (24 Dec 2026, the owner: "its about making some new kind of effects so that make the reel more attractive to watch", then "Yes exactly" to
    light that wakes, living air and things that arrive, in one test reel) A brief may name an `Effect` in a scene: `light`, `steam`, `rain` or
    `arrives`. The look (night and glow colours, seconds, heights) is the profile's `[effects]` table; a page without one may not use an Effect.
    Effects are drawn on the painting before the camera looks at it, so they move with it, and the painting itself is never bent (B40, B41 stay out).
    This narrows 5 again: the engine draws light, steam and rain; an arriving thing is a supplied picture. Two new checks limit them: coffee-bd allows
    5 scenes with an effect, one kind in a scene. Of the test reel `videos/coffeehouse-effects-test` the owner said "I liked the improvement", and of `videos/16-effects-test` "I liked it.": the effects stay.
    Sounds: the owner asked for "subtle sound", then "just few common one". coffee-bd has six CC0 recordings in `theme/sounds/`. A sound now ends
    with its scene and fades out before it (`[sound] fade_out_seconds`), so one scene's rain never falls in the next.
133. (Changed by 141: the way of working is now paint with `--pictures-only`, place the effects, build once; building twice still works. 24 Dec 2026, the owner: "But how our engine will produce it ?", then "Sure" to a fixed step for the agents) An effect is made in two builds,
    because nobody knows where a painting's lamps or cup are before it is painted. The brief first plans it without places (`Effect: light @ word`);
    `reel make` paints, builds without it, and the check `effects_without_places` names it. An agent then looks at the painting, writes the places in
    the brief, and the second `reel make` only draws the video again. An agent places them, not the owner, so README 115 stands. A `Sound` with the same cue as an arriving
    thing is heard as it lands, so nobody has to count the fall. Not taken yet: Molmo
    finding the places itself, untested.
134. (25 Dec 2026. The owner said "yes" to keeping it after `videos/16-changes-test`. The owner, of held pictures of one scene with one thing changed in each:
    "That much better and realistic to produce", then "Sure go ahead" to the plan) A scene may show two or three held pictures instead of one. The brief
    names each next picture with a `Change`: what is different from the scene's first picture, and the word where it appears. The owner's two rules:
    "Do not overuse. this is the rule", so most scenes keep one picture and a reel with none is normal (coffee-bd allows 2 such scenes, never two in a
    row, and nothing ever asks for more); and "If its a changing rule. Then no camera movement", so the camera holds still. A scene with a Change has no
    Traveller, Effect or Motion.
    A new port, the picture changer, makes them: a picture and a request in, a picture out where only the asked thing differs. It is the one port a page may
    leave out; its briefs may then not have a Change. Its adapter is Draw Things, which paints the whole picture again from the first one; the adapter gives
    that painting the old colours and takes only the changed part from it. So Pillow is now allowed in the whole Draw Things package (this widens 51 and 72). Its words are the page's `prompts/picture-change.md`.
    A tenth station, Changes, runs after Pictures. Every change is painted into the first picture, never into another change. Plain code refuses a change
    that is too small to see (under 1% of the picture) or that is another picture (over 60%), then the vision model answers whether the change is true. Tested on real
    paintings (T15.1): filling, sinking, colouring and falling leaves work; tiny things (buds that open) do not. Not taken: moving a thing to an exact
    place (it needed positions made by hand) and movement that never stops, which the owner refused: "Unnecessary movement."
135. (25 Dec 2026. The owner asked for at least one sound effect and one moving scene in `reel check`, then, after talking it over: "one gentle reminder is
    fine, go ahead") When a reel has no effect, traveller, change, motion or sound at all, `reel check` says so once and asks if any line wants one: the check
    `no_effect_change_or_sound`, on for coffee-bd. A camera move does not count, nearly every scene has one. "No" is a fine answer, so 132 and 134 stand: the
    line decides, never a number. Not taken: a least number of sounds or moving scenes, because a quota invites decoration.
136. (25 Dec 2026. The owner, of `18-arabica-parents`: "6 lac years ago where no human there so how come scenes has coffee house or house at all", then "let
    checking minimal as possible. properly write the picture prompt") A page's `picture-style.md` names no kinds of place. coffee-bd's said "a home kitchen, a tea
    stall, a hillside farm, a village courtyard", which went with every picture and put huts into a prehistoric forest, even when the brief said "nothing built
    anywhere". The brief's writer decides the place, the era and the culture of each line and writes them in `Picture`; the prompt
    names no country either ("Not every reel should be related to Bangladeshi culture and environment"). Not taken: a check question about the era, because a good description is cheaper than a repaint. Not taken: a negative
    prompt. Draw Things accepts one, but our model ignores it at guidance 1 (73).
137. (26 Dec 2026, the owner's choice) A coffee-bd reel has 1 to 4 special camera moves, each only with a reason in its line. This changes the "3 or 4"
    of 128; at most 1 crane stays. Why: more than half of the briefs have fewer than 3, because no move was invented to reach a number.
    `reel check` already warns only above 4, so no setting changes.
138. (26 Dec 2026, from the engine review; adds to 90, 114 and 123) A voice line is done only when what it was made from is the same, its sound file is there, and, if its record holds a
    fingerprint, the file still matches it, as a painted picture already does (114). A new record holds the fingerprint of its sound file as `file.voice/scene-N.wav` in "made from", taken only
    after the file is complete. Why: deleting a file in `voice/` made every later `reel make` stop with "is gone" (the setup guide calls the folder safe to delete), and a file swapped by hand was not
    noticed. An old record has no such key and is accepted when its file is there, and it is never rewritten: Render's `depends.voice.<n>` is a digest of the voice record, so a changed record would
    draw every built reel again. On a page with a voice take, any line not done cuts all lines again from the same take (cutting is repeatable, the take is not asked for again, and a line changed after the take is still
    refused). On a page without a take, a deleted line is spoken again, and that costs money when its voice is a paid API.
139. (26 Dec 2026, from the engine review; adds to 121) Before the Render station draws anything, the preview sheet too, it compares the free disk space with what the frames can need: the number of
    frames x width x height x 3 bytes (a PNG frame never needs noticeably more, a real reel uses about 70% of it). The old frames of the same video are deleted before the new ones are drawn, so its whole `work/` folder counts as room.
    Too little stops the run with its own error kind (`NotEnoughSpaceError`): the message gives what the frames can need and the disk's free space in GB, and, when this video has an old `work/` folder, its size as already counted, says the pictures and the voice are kept so a rerun is quick, and names
    `uv run reel clean --delete`; the manager notifies, exits with 3, does not retry and writes no `error.log`. A video that is up to date asks nothing. The free space is one more question of the project files port.
    When `error.log` itself cannot be written, the message holds the first error and its traceback. Why: one reel leaves 7.6 to 8.8 GB of frames and nothing looked at the free space. The owner chose to keep a finished
    build's frames, so decision 121 stands: only `reel clean --delete` deletes them. No new setting.
140. (26 Dec 2026, from the engine review; adds to 35, 93 and 114) `reel make` says what it is doing, one short line at a time on standard error, with the time in front: `HH:MM:SS  line`, this Mac's own time, not UTC. One new port with one method (`say`), a terminal adapter that is given the clock, and a fake that keeps the lines. It is not a tool and not a profile choice, like the clock: the wiring fixes it. It is not Python's logging and not the notifier, whose block is for endings. The pipeline says `<station>: started` and `<station>: done` (a station that raises gets no "done": the manager says why), the Pictures and Changes stations say each picture (`scene 5, option 1: painted (picture 4 of 12)`; a backup round says `scene 5, backup option 1: ...`; or `kept from an earlier run`, or `not made`) and when a round of checking starts (`checking 12 pictures`), and the manager says before each wait why (the error's own words), until when and which retry it is. Scenes already done and supplied images say nothing. Every time a human reads is this Mac's own time, with the date when it is not today, also in the "Gave up: waiting until ..." message; `error.log` starts with a line `Time: <date> <time> <zone offset>` (also when the traceback goes into the message because the log cannot be written). Why: a build is silent for 20 to 45 minutes, and a wait for a usage limit, up to 6 hours, looked like a hang. Only `reel make` speaks; the normal output and the notifier's block are unchanged, and nothing about speaking enters a "made from". Also corrected here: the disk-space message (139) says the old frames in `work/` are deleted before drawing, not the whole folder. No new setting.
141. (26 Dec 2026, from the engine review; the owner said yes to the name and the form; adds to 114, 123 and 133, and changes the way of working of 133) `reel make <brief> --pictures-only` runs only Validate, Pictures and Changes, saves the job and stops. It writes no voice, no report, no preview and no video, and leaves an older build's report and videos alone. Why: `reel make` stops at once when the voice take is missing (123), so nothing could be painted overnight, and on 26 Dec 20 of the 25 waiting briefs needed the finished painting before their effects could be placed (133). It asks only the tools of those three stations and the notifier, so a missing take, a stopped voice, a missing ffmpeg or a missing Claude does not stop it, and a stopped painter does, before any work and with nothing saved. The same manager runs it, so waiting, errors, the log, notifying and the progress lines (140) are the same; only the ending differs. Its last lines say where the pictures are, how many things there are to look at (this run's warnings and the flags of Pictures and Changes; `reel status` shows the flags, `reel check` the warnings), and what comes next: each scene whose effects need places with the picture file the video will use, the voice take (only on a page with `[voice_take]` when the file is not there, with its path and `reel script`), then `reel make`. The exit code is 0 or 1 as for a full run, but only this run's warnings and the flags of the stations that ran count: flags an older build's Render, Check or Review left in the job do not. The normal `reel make` afterwards paints nothing and checks no picture again (114). The way of working of 133 becomes: paint with `--pictures-only`, place the effects while looking at the pictures, make the voice take, build once. Building twice still works. One brief per run stays; `docs/setup.md` shows a shell loop for several briefs in one night, and it can be started again safely because finished pictures are kept. On a page with paid pictures it spends money, so `AGENTS.md` names the option in the "ask first" rule. No new setting, and nothing new in a "made from".
142. (26 Dec 2026, from the engine review; adds to 47 and 93) A lost connection is waited out in every adapter that talks to a server: a connection that drops while a request is still being sent (urllib wraps it in another error), an answer cut off in the middle, and an error answer that stalls or is cut off while its words are read are a temporary error for the manager, as OpenAI's adapter already did. A refused connection (nothing is listening) and a name that cannot be found stay "not running". Draw Things counts all of it as "gave nothing" (19), so its own tries go on. A server that does not speak HTTP is "not ready" for Ollama, ElevenLabs and Strata; OpenAI's adapter calls it temporary and Draw Things "gave nothing", and these two are unchanged. The readiness questions still turn every trouble into "not ready", and `release()` still raises nothing. ElevenLabs also refuses a key with a space, a line break, a curly quote or any character a header cannot carry, with the `.env` fix and without showing the key (as OpenAI does). Why: a drop mid-request ended the run with "is not running" instead of waiting. Four small fixes in place, no shared helper, and no change to any adapter option, default or time out.
143. (26 Dec 2026, the owner: "if there is already voice inside the folder then engine should use it", and IndicF5 "as the default rather than the Elevenlabs for now"; changes 123 and, for coffee-bd, 112) A page with a `[voice_take]` says what happens when the take is missing: `when_missing = "stop"` (the default, as before) or `"speak"`, which says a warning on standard error and lets the page's own voice speak every line. A take that is there always wins, and then the voice tool is not asked for anything. When the take arrives after a draft, the next run cuts it and paints nothing again. `--pictures-only` does not warn, because it speaks nothing. This is the page's choice, written in its settings, not a silent fallback (13): a page with a paid voice keeps "stop", so a forgotten file never spends credits. `when_missing` is not part of what a cut line is made from, so no finished video is cut again. coffee-bd uses "speak" with a new adapter, `adapters/indicf5/` (`use = "indicf5"`): it runs the owner's `say.py` in its own folder (`folder`) and its own Python environment, one line at a time, so no voice library is an engine dependency and nothing stays loaded. Measured on two short lines: 32 and 56 s each, loading included. Drafts only: its mood samples were cut from free-plan ElevenLabs sound. It has no sample for thoughtful, serious or worried, so these are spoken warmly, and `reel script` writes `[warmly]` where it wrote `[thoughtful]`. The ElevenLabs tables stay in the page's settings, switched off.
144. (26 Dec 2026, step 18; adds to 71, 72 and 134) The two picture helpers, the blank-edge trim (71) and "keep only the changed part" (134), move out of
    `adapters/drawthings/` into a new package `reelfactory/pixels/`. No number and no behaviour changes. Why: a second painter, ComfyUI, needs both, and adapters may
    not import each other (the layers). A copy would drift apart, and the numbers in them were tuned on real paintings. Two rules keep the package small: it imports
    nothing else from the project (it only uses Pillow), and only adapters use it (the wiring may reach it through an adapter, but not directly). Pillow is now allowed
    in `pixels` as well (this widens 51 and 72). Compare PHP: a shared utility folder that every module may use, and that itself uses no module.
145. (26 Dec 2026, step 18; adds to B24 and B97, and to 80, 97, 102 and 117) The Pictures and Changes stations release their painter (the changer) between the painting of a round and its checks, only when there is something to check. The pipeline still releases every tool of a station when the station is done, also when it raised. Why: B24 ("the painter and the checker are never loaded together") held only because Draw Things and OpenAI unload themselves or hold no model; ComfyUI, started by the engine (step 18), stays open and would hold its model while Molmo loads, and the two may not fit in 16 GB. A tool may be used again after `release`; it loads again. The checker is not released between rounds: Molmo unloads itself after 15 seconds, and Strata's release can wait for minutes (97, 102). Draw Things and OpenAI are unchanged, because their `release` does nothing. No new behaviour number: B24 and B97 are updated. No setting.
146. (26 Dec 2026, step 18; adds to 13, 19, 71, 73, 114, 142 and 144) A second painter, `use = "comfyui"` (`adapters/comfyui/`), next to Draw Things; a page chooses in `settings.toml` and nothing else in the engine knows which. Five points were decided in the plan: (1) the engine starts and stops ComfyUI itself, on a free port, for this Mac only (127.0.0.1), offline and without its paid nodes, so nobody opens an app and an open Comfy Desktop is not disturbed (B114); (2) it stops before the checker starts (145), because ComfyUI and Molmo together may not fit in 16 GB; (3) no fallback: a missing part of ComfyUI is named before any work (B115) and a refused workflow stops the run (13), never a secret painting with the other tool; (4) the workflow is code in the adapter and its numbers are options; it fits FLUX 3 Klein as a `.gguf` file, and another family of models needs its own workflow, a later decision; (5) no new Python dependency, because ComfyUI runs in its own Python, as IndicF5 does (143). The options and their defaults are those of Comfy Desktop's usual place and of the coffee page: `folder`, `models_folder`, `model`, `text_encoder`, `vae`, `width` 896, `height` 1600, `steps` 16, `guidance` 1, `sampler` "euler", `scheduler` "simple", `tries` 3, `wait_seconds` 30, `largest_blank_strip` 0.08, `timeout_seconds` 1200, `start_timeout_seconds` 180. A side is a multiple of 16 from 256 to 4096 and `model` ends in `.gguf`. The prompt is the style followed by the description, as in Draw Things (73). The seed is a new random number for every try, because ComfyUI answers a repeated request from its memory without painting and a second option would be the same picture; the seed is never stored or logged, and the adapter's options (what `made_from` holds, 114) do not include it. A try that gives nothing is asked again after `wait_seconds`, up to `tries` times, then the option is skipped (B19); a refusal is never tried again (13). The blank edge is cut as in Draw Things (71, 144). `release` stops the program and the next picture starts it again. Measured on this Mac (M6, 16 GB), 896x1600, 16 steps: a picture 131 s (Draw Things about 76 s); highest locked memory 9.6 GB (with Draw Things open). The owner, of the same scenes painted by both: "The right one is winner" (ComfyUI). The picture changer, `use = "comfyui"` for the port `picture_changer` (`adapters/comfyui/picture_changer.py`), has the painter's options without `width`, `height` and `largest_blank_strip`, and `steps` 4. Its workflow is the painter's with the old picture added as a reference (it is encoded and goes into the words), the old picture is put into the program's input folder again inside each try (a stop between two tries empties the folder), each side goes to the nearest multiple of 16 from 256 to 4096 and back, and only the changed part is kept (134, 144). It owns its own program, apart from the painter's; the pipeline releases the painter before the changer starts. Measured at 896x1600 with 4 steps: 72 to 73 s a change, highest locked memory 12.4 GB with Draw Things open. A page may choose Draw Things for one port and ComfyUI for the other. coffee-bd paints and changes with ComfyUI since T18.7, with `when_painter_changes = "keep"` (147). Setup and the model's licence: `docs/setup.md` section 4.1b.
147. (26 Dec 2026, step 18; adds to 35 and 114, and to 134 and 146) A page may keep its finished pictures when it changes its painter: `[pictures] when_painter_changes = "repaint"` (the default, as before) or `"keep"`. Why: a picture notes which painter made it, with its options, so changing `use`, or one option, painted every finished picture again and then drew every reel again. With "keep", a difference only in the painter does not make a picture old. It is one key in each of four comparisons: the painter in the Pictures record and in the note beside a picture, and the changer in the Changes record and in the note beside a changed picture. Every other difference works as in 114: changed words, a changed style, and a changed or deleted file paint again, with the new painter; changed questions, a changed checker or option count check again and paint only the options that are missing. A kept record and note are never rewritten, because the Render station takes a digest of the record and would draw the whole reel again. A picture whose record was never saved (a stopped run) is found by its note, and the record made then names today's painter. The painter's options include `width` and `height`, so with "keep" a changed size also keeps the old pictures at their old size. A supplied image has no painter and does not change. The setting is in no "made from": switching it from "repaint" to "keep" and back makes nothing again while the painter stays the same. The comparison lives in one small function (`same_apart_from` in `made_from.py`) that ignores exactly one named key. **A trap:** records keep the name of the painter that made them, so once a page has changed its painter under "keep", the line must stay. Taking it out, or setting "repaint", would paint every picture of the earlier painter again. Going back to the earlier painter is only the `use` line, with "keep" left in. **To paint again with the new painter:** a record knows only its chosen option, so deleting another option's file makes nothing again, and for the ranked hook the other old options may still win. Delete all files of that scene, `pictures/scene-<n>-*` (its options, backups, changed pictures and their notes, and no other scene's: `scene-1-*` does not match `scene-10-1.png`), or the reel's whole `pictures/` folder (supplied images are not in it), then run `reel make`; only those pictures, and what depends on them, are made again. A changed changer alone makes only the changed pictures again.
148. (27 Dec 2026, step 19; adds to 144 and 146) The code that starts a program, waits until it answers, reads the end of its log and stops it without leaving anything moves out of `adapters/comfyui/program.py` into a new package `reelfactory/programs/` (`local_server.py`). No number, message or behaviour changes. Why: the mlx-audio voice (step 19) must start and stop a program in the same way, adapters may not import each other (the layers), a copy would drift apart, and this is the code that keeps up to 12 GB from staying in memory after a run. It makes the temporary folder, finds a free port, starts the command with its log in a file, asks an address until it answers, says whether the program runs, and stops it (ends it, kills it when it does not end, deletes the folder, never raises, safe twice). It raises its own small error, which each adapter turns into its own words. What is ComfyUI's stays in `ComfyUiProgram`: the parts it needs, `models.yaml`, the command, the workflow and the history. Two rules keep the package small, as for `pixels` (144): it imports nothing from the project (only Python's own library), and only adapters use it (the wiring may reach it through an adapter, but not directly). Two import-linter contracts say so. No setting.
149. (27 Dec 2026, step 19; adds to 9, 46, 103, 143 and 146 and 148) The English voice can come from mlx-audio, `use = "mlx-audio"` for the port `speech_synthesizer` (`adapters/mlx_audio/`), a program that runs many voice models; its default model is phonon, so the voice stays the same, and another model is one changed line. Why: the owner, 27 Dec, "add tasks for implementing MLX-audio adapter and phonon will be default on there. So we no longer use ollama for phonon"; and on 26 Dec, hearing Qwen3-TTS beside phonon, it "sound[s] better". The options and their defaults: `folder` "~/mlx-audio", `model` "phonon-31m-en", `voice` "Hugh", `mood_voices`, `nearest_moods` (as for the phonon voice, 33), `language` "" (none is sent), `seed` none, `timeout_seconds` 180, `start_timeout_seconds` 60. Measured on this Mac (M6, 16 GB) with mlx-audio 0.6.13, 26 and 27 Dec, each model through its server: phonon 31M, one line 0.2 to 0.3 s (the first after a start 0.3 to 6 s), highest memory 1.4 GB, 24 kHz, a voice per mood; Ming 0.5B 8-bit, 1 to 3 s, 2.4 GB, 44.1 kHz, a voice per mood; Qwen3-TTS 1.7B 8-bit, 2 to 7 s, 10 to 11 GB, 24 kHz, an instruction per line with the same speaker (not built: `instruct`, cloning a voice and `speed` are out of this step). Six points were decided in the plan: (1) the engine starts and stops the server itself, as with ComfyUI (146): a free port, for this Mac only (127.0.0.1), offline (`HF_HUB_OFFLINE=1`), stopped when the Voice station is done (B117); this also frees the memory before painting, which Qwen needs, and a server that lives for one build cannot grow over days; (2) one folder holds everything: `~/mlx-audio`, with its own Python in `.venv` and each model in `models/<name>/`, and the engine never downloads a model; (3) the phonon adapter of Ollama is taken out (T19.3), not kept as a second way (one adapter per port, no fallbacks); Ollama stays for Molmo, and the demo page then needs no Ollama; (4) no seed by default: to speak a line again one deletes its sound file, and with a fixed seed the same bad take would come back; (5) never `phonon-40m-en`, whose licence forbids commercial use; `phonon-31m-en` is Apache 2.0; (6) coffee-bd does not change: its voice is the take, or IndicF5 for a draft (143). Seven things were found by trying it: (1) phonon knows a voice by name only from a file `voices/<Name>.safetensors` in the model's folder (small letters too), so readiness looks there (B118); (2) a wrong voice fails in three ways: phonon HTTP 400 with the list of voices, Qwen HTTP 200 and then the answer breaks off with the reason only in the server's log, Ming no error and some other voice; (3) HTTP 200 with a broken answer also comes from a voice together with `instruct` in Ming; (4) a model that is not there is HTTP 500 "Failed to load model", not a passing trouble; (5) the answer is MP3 unless `response_format` is `"wav"`, and a WAV has true lengths, so phonon's length repair is not needed; (6) with the same `seed` the sound is the same file, without one each take differs a little; (7) the server allows requests from every website unless `--allowed-origins` is given, and writes a `logs` folder where it is started unless `--log-dir` is given; it stops in 0.3 s and leaves no process. How it speaks: the program is started at the first line and not before (checking readiness starts nothing), with its own temporary folder as its working folder, by `<folder>/.venv/bin/python -m mlx_audio.server --host 127.0.0.1 --port <port> --log-dir <temp>/logs --allowed-origins http://127.0.0.1:<port>`, and it is up when `GET /v1/models` answers; the start, its log and its stop are the shared code of 148. A line is a `POST /v1/audio/speech` with a JSON body: `model` (the full path of its folder), `input` (the line as it is; numbers are words by then, 46), `voice` (of the mood), `response_format` "wav", and `lang_code` and `seed` only when set; never `temperature`, `instruct` or `speed`. The whole answer is read first and the file is written only when it is a WAV with sound in it; with none the answer is "gave nothing" (False, B94) and nothing is written. An HTTP 400, an HTTP 500 saying "Failed to load model" and any other 4xx are "not ready" with the server's words (at most 200 characters) and a hint on the options, and are never asked again; any other 5xx is a temporary error. An answer that breaks off (status 200, then the body is cut off: a connection reset or closed too soon) while the program still runs is also a refusal, "not ready" with the last `Error:` line of its log (or its last lines), because this request can never work; it is not a lost connection (B112). Time running out is never a refusal: the server sends its status and headers before the voice is made, so a slow line stalls while the body is read, and a `TimeoutError` at any moment, before the headers or in the body, is "the time is up". A program that ended (or did not answer in time, or refused the connection) is stopped, started again on a fresh folder and port, and asked once more; if that also fails, a temporary error and the manager decides (B93). `release` stops the program, deletes its folder, raises nothing, is safe twice, and the next line starts it again. Setup: docs/setup.md section 2 (T19.4).
150. (28 Dec 2026, step 20; changes 1 and adds to 47 and 104) A finished reel goes to YouTube and Facebook with one command. The owner, 28 Dec: "Currently we need to manually upload Reels to Facebook and Youtube by hand. I would like you to find a way it can be a simple command [...] It can be draft on the Facebook or Youtube or with schedule date it does not matter." `uv run reel export <id>` takes `--youtube`, `--facebook` or both, `--at "2027-01-05 19:00"` (this Mac's time) and `--again`, and runs in the project folder as `reel status` does. It is always a draft or a time, never public at once: YouTube gets `privacyStatus` `private` every time (a missing one means public), with `publishAt` for a time; Facebook gets `DRAFT` or `SCHEDULED`. Posting a draft publicly stays the owner's step, in YouTube Studio or Meta Business Suite. The job has a new port, "channel" (who is logged in; send one video as a draft or at a time and give back its link), with a YouTube adapter, a Facebook adapter and a fake. The flag picks the adapter; neither is a fallback for the other. It is not a station, `reel make` never uploads, and no new library is used (47: Python's built-in web client and web server). The page says where it goes in an optional `[export]` part of `settings.toml`: `ai_label`, `made_for_kids`, `youtube_channel_id`, `youtube_category` and `facebook_page_id`. coffee-bd: AI label on, made for kids off, category 27 (Education), the two ids empty until the owner has connected. A page without `[export]` cannot export. The text of the post is `videos/<id>/post.md` (now `post.toml`, decision 153; read every `post.md` in this decision that way), written by the studio, and `videos/<id>/exports.json` records each success (place, build, time of sending, draft or the time, the link). Six names in the project's `.env` hold the secrets: `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`, `YOUTUBE_REFRESH_TOKEN`, `FACEBOOK_APP_ID`, `FACEBOOK_APP_SECRET` and `FACEBOOK_PAGE_TOKEN`. Only the wiring reads or writes `.env` (as in 104); it keeps every other line and makes the file readable by the owner only; no message, log or error shows a secret, also not inside a quoted web address. `reel connect --youtube` opens the browser, takes the answer on this Mac (127.0.0.1) with PKCE and `state`, and saves the refresh token. `reel connect --facebook` asks for a user token copied from Meta's Graph API Explorer (it is not shown), swaps it for a long one, checks the three permissions, and saves the chosen Page's token, which has no expiry date. Each prints the id to paste into `[export]`. **What `reel export` refuses before any upload** (B120, B121), all named in one go with what to do: no finished video or its file gone; a `post.md` problem (only the asked place's part is needed; YouTube's limits are checked); a wrong time (not the written form, in the past, sooner than 15 minutes, or for Facebook more than 29 days ahead); no `[export]` part or an empty id ("run `reel connect` first"); a login that is missing, ended, or belongs to another channel or Page; the same build already sent to that place, unless `--again`; an `exports.json` that cannot be read, also with `--again`, because the send must add to it. **The voice-take trap:** on a page with a `[voice_take]` it refuses a build with a scene spoken by the draft voice (143), and a video that is not made from the recorded voice, because a take may be cut after the last render, so the voice records can be newer than the video; then it says "run `reel make` again". Each place runs alone, so one failing does not stop the other, and `exports.json` is written after each success. The exit codes are those there are: 0 all arrived, 2 refused with nothing sent, 3 a place failed. The end message gives each link, the "Before posting" reminders of `post.md` and the first comment to paste by hand. Decisions taken during the step: all refusals, the logins too, are exit 2 with nothing sent, and an error while asking who is logged in is exit 3; `--again` still refuses an unreadable `exports.json`; 15 minutes and 29 days are the platforms' fixed rules, not settings; YouTube gets the file in pieces of 8 MiB read from the disk and, after a drop, asks how much arrived and goes on, and never starts a second session; Facebook's finish is sent once and never again, and a finish whose answer is lost or cannot be read is settled by one ask of the status; when a video may already be there the hint says "look in YouTube Studio before running `reel export` again" or "look in Meta Business Suite before trying again"; the links are `https://studio.youtube.com/video/<id>/edit` and `https://www.facebook.com/reel/<video_id>`. There is no `real` upload test: the tests use pretend servers on this Mac, and the owner's gate 20 tests the real places by hand. **Not proven (gate 20 tests it):** Facebook's table asks for stereo sound and ours is mono; where a Facebook draft shows in Meta Business Suite; what a Meta app in Development mode may show to the public (probably Live mode and a public privacy policy page are needed); that a Google login in Personal mode still works after 8 days (in Testing it ends after 7); how YouTube counts the characters of a Bangla title (we count code points, as Python does); that Facebook's `publishing_phase` leaves `not_started` once a finish went through, and that its `processing_phase` says `complete` or `completed` (Meta's guide writes both), or names an error; and that the field names `is_ai_generated` and `containsSyntheticMedia` do what their documents say. Setup: `docs/setup.md` section 4d. What stays a plan: `docs/posting-plan.md`.
151. (28 Dec 2026, step 20; adds to 150; changed by 154: the number on the thumbnail, and Facebook gets the thumbnail too) Three things the owner asked for after the first real YouTube upload ("it works. But it need few adjustment"). (1) **The thumbnail goes with the video.** It is the picture of the first scene, already 9:16; a file the owner saves as `videos/<id>/input/thumbnail.png` wins. YouTube says a Short's thumbnail may be lost when it comes before the video is processed, so the engine asks YouTube how far it is every 5 seconds, at most 10 minutes, and then sends it. `exports.json` is written before that wait, so stopping there cannot lead to a second upload. A thumbnail that fails does not undo the arrival: the message says why and names the picture to set by hand in YouTube Studio, and the exit code is 1. No picture at all is a refusal before any upload. The channel must be verified (youtube.com/verify). (2) **The video language is set** from the page's own `language`, for the voice (`defaultAudioLanguage`) and for the title and description (`defaultLanguage`); there is no new setting. (3) **The link opens in the default browser** when the export ends, one tab for each video that arrived. The channel port has one more call, `set_thumbnail`; Facebook does nothing there and picks its own picture. The logins need no new permission: YouTube's documents say the two scopes of 150 are enough. The owner, the same day: "Youtube upload works so no need testing".
152. (28 Dec 2026; adds to 103) A setup agent, `.claude/agents/setup.md`, started with `claude --agent setup` right after a clone. The owner asked for an agent that takes a person through the whole setup as a checklist and asks them the choices. It looks at the Mac, asks what they want to make (the demo, painted pictures, a page of their own, coffee-bd), who types the commands, and whether they want to post, and writes only the items they need into `setup-checklist.md`, which git ignores, so a later session goes on from there. An item is ticked only when its proof ran. It holds no install commands of its own: `docs/setup.md` stays the one place for the steps, and the skill `reelfactory-setup` for how an agent does them. The limits of 103 stay: a yes before each install, and `sudo`, app windows, sign-ins, `reel connect` and `.env` are the person's. It must be the main session, because an agent started by another agent cannot ask questions. Another coding agent can read the same file and follow it.
153. (30 Dec 2026, step 21; changes the `post.md` of 150, adds to 103, 150 and 151) `reel insights` shows how the reels we exported do, and the post text becomes a strict `post.toml`. The owner, 30 Dec: "Now we have facebook page and Youtube channel connected. We need command to reels insights only reel that generated by ours application. Once we post to Youtube or facebook , we save the reel id. plus we need to change post.md to something more strict format like toml or yaml." **The post text.** `videos/<id>/post.toml` replaces `post.md`. It is TOML, as every other settings file, so no new library. At the top: `reminders` (a list of texts) and `first_comment`; then a `[facebook]` table with `text`, and a `[youtube]` table with `title`, `description` and `tags` (a real list). Each place needs only its own table, YouTube's limits are as in 150, a tag with a comma is refused, and an unknown name, a wrong type or broken TOML is an error named with what to change. The engine reads only `post.toml`; when only a `post.md` is there, the message says it is the old form. `reel check` also checks a `post.toml` that is there (a missing one is no fault of a brief). The format is described once, in `docs/brief-format.md`. The 21 old files were converted, proven equal text for text, and kept in `archive/post-md/<id>/post.md`. The note in `profiles/coffee-bd/marketing/campaigns/2026-12-p11-hill-coffee/post.md` is a marketing note, not the engine's format, and stays. **The id.** Each record of `exports.json` now holds `video_id`, the video's own id on the place, written before the link and required; the three records that existed got it from their links. **The command.** `uv run reel insights` and `uv run reel insights <id>`, run in the project folder as `reel status` is. It asks only about the ids written in `exports.json`, never for a list of the channel or the Page, so a reel not made here is never seen (changed by 156: `reel sync` reads the list, and what it finds is written there). One row per place and video, never a total over both places, because they count views differently. The columns: reel, place, state (draft, scheduled, public or deleted), views, average watch time in seconds, that time as a share of the reel (the "of reel" column, from the length of the recorded build, so it may be over 100% when people watch a reel more than once), likes, comments, shares and new followers. A number a place does not give is shown as `-`, never as 0, because 0 would say that nobody watched. With nothing exported, or a reel that was not exported, it says so and exits 0 without asking any place. A reel sent twice (`--again`) has a row for each video id. **Where the numbers come from.** YouTube: the state, views, likes and comments from the Data API's video list (an id missing from its answer is a deleted video; `private` with a time still ahead is scheduled, `private` otherwise a draft, `unlisted` counts as public); average watch time, shares and new followers from one report of the Analytics API, from 1 Dec 2026 (the first day `reel export` could have sent a reel) to today, so the newest days can be missing from it for a while, and a video with no row there shows `-`. Facebook: the state from the video's status (draft, scheduled or published), and one `video_insights` request for the totals to date: views are `fb_reels_total_plays` (plays with replays, as YouTube counts a Short's views), average watch time is `post_video_avg_time_watched` (milliseconds, made seconds), likes are all reactions added up, comments and shares come from the social actions, new followers from `post_video_followers`. Reach is left out: Meta removed several reach numbers in 2026. A reaction or action that is not in a map, an empty map or a value that is not understood is `-`, never 0. If Facebook refuses the whole request with code 100 (a number it no longer gives), each number is asked alone, and one that is refused alone is `-`; when every one is refused the place has failed. **The new port, "insights"** (who is logged in; the numbers of a list of ids), is separate from "channel" because it only reads. It has a YouTube adapter, a Facebook adapter and a fake, and no new library (47). **`insights.json`** in the video's folder keeps the numbers: a list of entries, each with the place, the video id, the day (this Mac's date), the time it was read, the state and the numbers (a missing number is `null`). A second run on the same day replaces that day's entry of that place and video. When YouTube says a video is gone, the kept YouTube numbers of that video are removed and none is added, because YouTube's developer policy (III.E.4) allows keeping them only while the video is checked every 30 days; a deleted Facebook video keeps its entries. A failed place removes nothing. An `insights.json` that cannot be read stops the command and is never written over. **Each place alone.** One failing does not stop the other: its rows are shown and the failure is told after them. The exit codes: 0 all read (also when nothing was exported), 2 something asked for is wrong (a reel that is not there, an unreadable `exports.json` or `insights.json`, a page without its id in `[export]`; nothing is asked then), 3 a place failed (no login, an ended login, a login for another channel or Page, an old login without the new permission, a lost connection, a refusal), or an error that stopped the run. **The new permissions.** YouTube: the scope `yt-analytics.readonly` and the YouTube Analytics API switched on in the Google project. Facebook: `read_insights` and `pages_manage_engagement`, besides the three of 150. `reel connect` asks for them and checks them: `reel connect --youtube` saves nothing when one of the three scopes was left unticked, and `reel connect --facebook` names each missing permission of the five. A login made before this step still exports (the two scopes of 150 are enough for upload); `reel insights` then says to run `reel connect` again. **It only reads and costs nothing,** so an agent may run `reel insights` without asking (AGENTS.md); `reel export` and `reel connect` stay as they were. **The 7-day login (decision 150's Testing project).** Google's pages say that a project with the user type External and the status Testing gets a login that ends after 7 days, unless the scopes are only name, email and profile; ours are not. The official way out for one person is a Personal mode project, which is a one-time choice when a project is made: it needs no verification and is not subject to the 7-day end (Google, "Manage App Audience"), but an existing project cannot be switched, so it means a new project, a new OAuth client and a new `reel connect --youtube`. Publishing an External project without verification is not recommended: Google says that sensitive scopes need verification, and no page promises a longer login. `docs/setup.md` 4d has the links. **Not proven (gate 21 tests it, with the owner's real accounts):** that a Facebook draft keeps its id after it is published; what each place answers for a draft; that every Facebook metric above still answers, the form of its reaction and action maps, and that code 100 with subcode 33 is what a deleted video gives; the exact form of YouTube's two 403 answers (a login without the permission, and the Analytics API not switched on); that an end day ahead of Google's own day is taken; that the owner's project is External (Personal mode was not offered on 28 Dec, gate 20), in Testing, which a login that ends after 7 days confirms; that a Personal mode login still works after 8 days (also open from 150); whether a published, unverified External project keeps its login past 7 days; and whether the YouTube scopes count as sensitive. Setup and what to read: `docs/setup.md` 4d and "Seeing how the reels do"; the plan is `docs/tasks.md` step 21.
154. (31 Dec 2026, step 22; changes 151) The reel's number is on the thumbnail, and Facebook gets the thumbnail too. The owner, 31 Dec: "I would love to add Reel ID like #1 to the somewhere on the Thumbnail like on bottom right or somewhere", then "Can we sent facebook the thumbnail ?". **The number** is the digits at the start of the video folder's name, then a hyphen; zeros in front are dropped (`06-third-cup-blessing` is `#6`) and the digits stay digits (`#6`, never `#৬`, because it is text on screen). A name without one (`coffeehouse`) or with 0 gets none, and that is no fault. **The look:** a pill at the top right (not the bottom right, where YouTube may put the video's length), in the page's `[text]` label font, text colour, background and padding. The new optional table `[thumbnail_number]` in `settings.toml` holds `size` (of the text), `from_right` and `from_top` (the space between the pill and the frame's edges), whole pixels of the finished frame; a page without it gets no number and sends its thumbnail as before. coffee-bd has `size = 140`, `from_right = 60`, `from_top = 60`. **Only on the thumbnail:** the painted picture and the video never change. The numbered picture is a new file, `output/<id>-thumbnail.png`: the first scene's picture filling the page's frame (1080 x 1920 for coffee-bd) with the pill on it, written again by each export. `reel clean` deletes only `work/`, so it stays. The owner's `input/thumbnail.png` still wins and is sent exactly as it is, with no number. **When:** after every check has passed and before anything is sent, so a refused export writes no picture; a font that is missing is one of the check's problems; a picture that cannot be made stops the export before any upload (exit 3). **The new port, "thumbnail maker"** (put this text on this picture and write the result), has a Pillow adapter that uses the pill and the frame-filling already there, and a fake; it is not part of the renderer port, because the export needs nothing else of it. No new library. **Facebook** gets the same file as YouTube, for every page, after `exports.json` is written: one `POST /<video id>/thumbnails` with `source` (the file) and `is_preferred=true`, as `multipart/form-data` built with Python's own parts, the token in the header; `send` has already waited until Facebook processed the video, so there is no second wait. No picture at all is now refused before any upload for Facebook too. A thumbnail that fails on either place keeps the arrival, exits 1, says why and names the picture and the place to set it by hand (YouTube Studio or Meta Business Suite); each place alone. **The permission:** Meta's page for thumbnails lists `pages_read_user_content`, `pages_manage_engagement` and `pages_show_list`; our login checks the last two but not the first. `reel connect --facebook` keeps checking its five, because the sixth is not proven to be needed; `docs/setup.md` tells the owner to tick it as well, and when Facebook refuses the thumbnail for a missing permission the message names it. An old login still exports. **Not proven (gate 22 tests it):** that Facebook takes a cover on a draft or scheduled reel, that it shows it, that its answer to the call is `{"success": true}`, and whether `pages_read_user_content` is really needed. Sources, read on 31 Dec with no login: Meta's Reels guide ("Add a custom cover photo for your reel") and the page of `POST /<video id>/thumbnails` (an image file up to 10 MB, best in the video's own shape); YouTube's `thumbnails.set` (JPEG or PNG). The plan is `docs/tasks.md` step 22.
155. (1 Jan 2027, step 23; changes 1, adds to 33 and 47) Local only. Every action is a command. A command may open a local page that shows results. The owner, 1 Jan, to the four proposals: "Yes to all". `uv run reel detail <id>` writes one page, `videos/<id>/detail.html`, and opens it in the browser. It is a saved page, not a server: it shows, and never builds, sends, spends or deletes anything; where an action is next, it shows the command with a Copy button. It has a fixed top area (which reel, draft or real voice, how far, what next) and six tabs: Overview, Storyboard, Script, Video, Review, Post. Not one per station, because about five of twelve would be nearly empty. At first there were seven (Overview with the storyboard, Script, Pictures, Voice, Video, Review, Post); after seeing the pages the owner asked, 1 Jan: "I think Storyboard should be on its on tab. Where Each scene as a card like scene. If picture is drawn then picture otherwise its prompts will be there. Then Script, then voice (if any) so voice and picture tab is no longer needed. in that way it will be organize by scene." So the Storyboard is its own tab, one card per scene: the picture, or its prompt when it is not painted yet; the line; the voice, when there is one; the scene's flags and fixes. The Pictures and Voice tabs went into the cards. It only reads the files the engine already keeps, and no second place stores a reel's state. **One new library, Jinja2** (it brings MarkupSafe): the page is a template file, and the same template can serve a local server later. Only the page's adapter imports it. A server, buttons and live progress are not part of this: the owner decides on them after using the page for a few reels. The plan and its details are in `docs/tasks.md` step 23; the new port is called "reel page".

156. (2 Jan 2027, step 25; changes 153, adds to 33, 103 and 150) `reel sync` and `reel list` show every reel by number, and `reel export next` sends the next one. The owner, 2 Jan: "What it does is just export one video at a time, and that is no sequence. What I want is that internal tracking." Then: "two command one for sync. It fetch fresh data from Youtube and facebook and a flag --sync that also do the same work. It saves into the cache." Then: "skip three enemies, fix both titles [...] export next only export one reel. there should be a flag if provided then next video only be shown". **Three commands.** `uv run reel sync` reads YouTube and Facebook, matches their videos to our reels and saves the result. `uv run reel list` shows the list from what was saved and needs no internet; `reel list --sync` syncs first. `uv run reel export next --youtube --facebook [--at "..."] [--show]` sends one reel, the next one; `--show` only says which reel it is and what would be sent. **Which videos are read.** YouTube: the page's playlist, named once in `[export]` as `youtube_playlist_id`, plus the ids already in `exports.json` (a draft is not in a playlist). Facebook: the Page's reels, plus those ids. Reading the list of a channel is now allowed (it changes 153); a video that is not ours is only named, never kept in a reel. **Matching.** A video whose id is in a reel's `exports.json` belongs to that reel. Any other is matched by its exact text: on YouTube the title with `youtube.title`, on Facebook the description with `facebook.text`, in the same Unicode form and without blank edges. Nothing is guessed: a video that fits no reel, or more than one, is named with what to fix and changes nothing. **A match is kept** in the reel's `exports.json` as a found record (`found_at`, no build): a lasting record that says the video was found on the channel, not sent by us. A sync never removes a record. From then on `reel insights`, `reel detail` and the check against sending twice know the reel; `reel export <id>` refuses a place where the reel was found, unless `--again`. **The cache** is one file, `videos/channels.json`, ignored by git: for each place the time of its last good sync, and for each video its id, text, link, published date, state and numbers. It can be deleted and `reel sync` makes it again. The day's numbers also go into `insights.json`, so the history goes on. **Each place alone:** one that fails keeps its old part of the cache, and the list says how old it is. Exit codes as in 153: 0, 2 a file or setting is wrong (nothing is asked then), 3 a place failed; `reel list --sync` still shows the list and ends with 3. **The list** holds the reels of a page with `[export]`, by number (the digits the folder's name starts with, 154): number, reel, status, published date, views, likes, comments, one line for each place, never a total, and a missing number shown as missing, never as 0. The status is the first that fits: published, scheduled (with its time), draft waiting on the place; else what the reel needs next (script, pictures, voice take, video, post text, by the rules of `reel detail`); else ready to publish. A deleted video does not count as published. **Several folders with one number:** when one is on a channel, the number is done; otherwise the one with a `post.toml` stands for it; with none or several, all are shown and the number is not next until one is chosen. Folders left out are named in one line; a reel without a number is shown only when it is on a channel, and is never next. **The next reel** is the lowest number with nothing published, scheduled or waiting as a draft on the asked places; a number without a folder is no reel, so #10 is skipped with no setting. When it is not ready, the list says what it needs and names the first ready one. **`reel export next`** syncs the asked places first (a reel uploaded by hand must not go out twice; when the sync fails, nothing is sent), then sends exactly one reel with every check of `reel export <id>`. It never jumps over a reel that is not ready: it stops, says why and names the first ready one, which the owner can send by its id. `--again` is refused with `next`, and `--show` with an id; `--show` makes no thumbnail and writes no record. No new library and no database: the list of a place's videos is one more call of the "insights" port, which only reads, and the project files port writes the cache. `reel status` stays as it is. **Seen on the first real sync (2 Jan 2027):** all 14 videos of the playlist matched their reels, and 6 of the 7 reels of the Facebook Page (a Facebook text comes back as posted). A reel sent to Facebook as a draft keeps its id after it is published (#6), but its date in the list is the moment of the upload, not the moment it went public: Facebook's `created_time` of #6 is a minute before our record of the sent draft. **Not proven (gate 25 tests it):** whether Facebook's list holds drafts and scheduled reels, its paging on a Page with many reels, and what the playlist shows for a private or scheduled video. The plan is `docs/tasks.md` step 25.
157. (2 Jan 2027; adds to 152) The agents and skills work in other coding tools too: agy (Antigravity), pi and Codex. The owner, 2 Jan: "I would love to make the agent for all coding agent like agy, pi", then "codex", then "Make sure claude works exactly as its now". So nothing in `.claude/` changed: it stays the one place for the text, and each other tool gets a small file per agent that says to read it. agy reads `.agents/agents/`, pi reads `.pi/agents/` (through its package `pi-subagents`), Codex reads `.codex/agents/`; all three read skills in `.agents/skills`, a link to `.claude/skills`. agy gives an agent only the tools its file lists, by agy's own names, and a wrong name can make it hang, so its files list them and pi has a folder of its own. The reviewer has no editing tools in Claude Code, agy and pi; in Codex "never edit" is only a written rule. Start the manager with `claude --agent manager` or `agy --agent manager`; in pi and Codex say: "Act as the manager in `.claude/agents/manager.md`". Tried on 2 Jan with one read-only question each: Claude Code, agy (its manager also started the reviewer) and pi (with a small local model; its helpers were found but not started). Codex is not installed here, so its files are not tried. A test fails when an agent is missing from one of the tools.
