# reelfactory

A local, command line video factory. A `brief.md` goes in, a vertical video and a report come out.
The same engine serves any business or story page: coffee, products or tales, in any language.

**Status:** building. Step 1 (walking skeleton) done on 8 Dec 2026 (gate 1 passed); step 2 (first real video) in progress.

| Document | What it answers |
|---|---|
| [docs/architecture.md](docs/architecture.md) | How the system is shaped, and why |
| [docs/brief-format.md](docs/brief-format.md) | What goes into a `brief.md` |
| [docs/build-order.md](docs/build-order.md) | What we build first, and how we know it works |
| [docs/behaviour.md](docs/behaviour.md) | What the old coffee project does that must survive the rewrite |
| [docs/tasks.md](docs/tasks.md) | The work list, task by task, with status and open points |

## Decisions so far (7 Dec 2026)

1. Local and command line only. Posting the video stays manual.
2. Two modules: **Studio** (chat with any coding agent) and **Engine** (the factory). `brief.md` is the only contract.
3. The brief is the **full script**. The engine produces it and makes no creative decisions.
4. Ports and adapters (hexagonal), following SOLID.
5. Pictures are generated or supplied as files. The engine draws no illustrations in code.
6. A fresh repo. The old coffee scripts keep producing until this engine matches them.
7. Python with uv, Typer for the CLI, Pydantic for the data.
8. One video, one folder for its own files. Global assets are in `shared/` in the project.
9. Development uses English, spoken by Ollama phonon. Before going live, a Bangla voice adapter is added. OpenAI TTS is planned as a later adapter.
10. Checks are tools, not promises: import-linter enforces the layers, pyright checks types, and `make check`
    runs every check before each commit. The `pyproject.toml` of `teachvid` is the starting point.
11. Pictures are made in rounds over all scenes (paint all, then check all, then repaint the failures),
    so only one big model is loaded at a time.
12. A weak result and an error are different. A station handles a weak result itself (a picture that misses:
    backup, then closest, flagged). Only the manager handles errors.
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
29. (8 Dec 2026) The profile chooses the adapter for the nine tool ports: image generator, vision model, text
    normalizer, speech synthesizer, aligner, motion generator, renderer, video finisher, notifier. Project files,
    job store and clock have one adapter each, fixed in the wiring; tests replace them with fakes.
30. (8 Dec 2026) A profile's prompts and guide have fixed names: `prompts/picture-style.md`,
    `prompts/picture-check.md`, `prompts/review.md` and `guide.md`. A missing one is an error naming its path.
31. (8 Dec 2026) Readable code first: simple, plain code that a Python learner can follow, never at the cost of
    the layers and ports.
32. (8 Dec 2026) A tool that makes nothing, even after its own retries, says so as its answer, not as an error.
    The station skips that option or line and flags it. Only when a scene has nothing usable left does the station
    raise the "nothing usable" error, and the manager stops the run and notifies you.
33. (8 Dec 2026) The project files port may write one kind of file: a text file in the video's own folder (such as
    `report.md`). It refuses any other place, so `shared/` and the profiles stay read-only.
34. (8 Dec 2026) A check in the profile has `on`, an optional `min` and `max`, and, for the check of words the
    profile flags (B07), a list of `words`. The words are language content, so they live in the profile.
35. (8 Dec 2026) The job is saved after each station finishes. When a station stops with an error, what it made
    inside that run is not recorded and is made again on the next run. Simplest; revisit if it costs too much.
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
    default), the dissolve length, the text fade-out (0.28 s), how long the title shows, a short breath after the
    last word of a scene (`scene_tail_seconds`), the sound effect level, and the end card file and length. A
    `Camera` the profile does not name is a wrong brief. A `Sound: birds` plays the file `sounds/birds.wav`, found
    like any asset (video, theme, `shared/`). `reel check` finds a sound file that is nowhere or a sound name that
    leaves the project folders (a wrong brief), and an end card file that is nowhere (a wrong profile), as it does
    for images. A dissolve starts at its scene's start and blends from the previous scene's last frame over the
    dissolve length; labels show until their scene ends.
51. (8 Dec 2026) Pillow is installed with the package but imported only by the renderer adapter; a layer rule keeps
    it out of the domain, the ports and the application (this replaces the "adapter only" wording of 39). The
    renderer port also makes the preview sheet (a still at 30% and 85% of each scene, B57) and the look sheet
    (4×3 frames, B58), so the Render station never draws.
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
    draw (54). The renderer is light and loads no model, so `reel check` stays fast. It is the one tool `reel check`
    builds; a number the voice cannot say is still found only by `reel make` (42). The font warning (B05) is always
    on: it is not a taste check, because a missing character is never what the brief meant.
61. (11 Dec 2026) The Render station builds the timeline and runs the timing checks on every run, even when the
    video itself is up to date and nothing is drawn again, so their warnings always reach the report. A timing
    check takes the timeline and the brief; its name and limits live in the same one list of checks (55).
62. (11 Dec 2026) B05's proof changes, not the behaviour: the font files in `shared/fonts/` (the same files as
    coffee's) do have the en dash, so the old example from L75 cannot fail. The proof is now a Bangla label with
    Inter, which warns, and the same label with Hind Siliguri, which does not.
63. (11 Dec 2026) The finishing targets are the platform's, not the tool's, so they live in a `[finish]` table of the
    profile: loudness (−14 LUFS), true peak (−1.5 dBTP) and the largest file (80 MB, counted as 80 million bytes, the stricter reading) (B56). The finisher port receives
    them with the frame rate. How the tool reaches them (the H.264 quality, the audio bitrate) are the ffmpeg
    adapter's options.
64. (11 Dec 2026) The ffmpeg finisher encodes the frames and the mix (H.264, AAC), sets the loudness in two passes
    (measure, then correct), and makes the file smaller once when it is over the size limit. Then it measures the
    result (size, loudness, true peak) and raises a plain error naming what is off, so a video that misses the
    platform's targets is never handed over silently. ffmpeg and ffprobe are installed tools, called as programs;
    readiness checks both are there and names the fix (`brew install ffmpeg`). Tests that run ffmpeg are marked `real`.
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
