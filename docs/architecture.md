# Architecture

## 1. Two modules, one contract

| | Studio | Engine |
|---|---|---|
| Role | author | producer |
| How you use it | chat with Claude, Codex, Pi or another agent | run a command |
| Does | research, marketing, scripts | makes the video from the script |
| Made of | instructions, writing guide, templates | Python |
| Output | `brief.md` | video and report |

The engine reads only the brief and the profile. It never reads research or marketing notes.

## 2. Engine and profile

**The engine is how a video is made. The profile is whose video it is.**
A new business or story page is a new profile folder, with no code change.

A profile holds:

| Part | Content |
|---|---|
| Settings (`settings.toml`) | language, video size and frame rate, camera moves (zoom and slide, named in the profile, decision 128), text and sound timing and levels, the end card (decision 50), the text style: font, sizes, colours, where the text sits and its outline and background (decisions 52, 56), which checks are on and their limits (and the flagged words), how many options a picture description gets, and whether finished pictures stay when the painter changes (`[pictures]`, decisions 80, 147), the words that keep people out of moving scenes (`[motion]`, decision 90), the art review's reference video, parts, bar and frame spacing (`[review]`, decisions 100, 101), how long the manager waits on a temporary error, which adapter fills each tool port (one per port), that adapter's options |
| Prompts (`.md`) | `prompts/picture-style.md`, `prompts/picture-check.md` (the judging prompt plus the check and fact questions, decision 79), `prompts/picture-rank.md` (decision 76), `prompts/picture-change.md` (what the picture changer is asked, decision 134), `prompts/video-check.md` (scene, hook and whole-video questions for Check, decision 94), `prompts/review.md` |
| Studio guide (`guide.md`) | how to write for this page: voice, tone, house rules, lessons learned |
| Theme | fonts, colours, logo, end card, sound effects, the picture library, the art review's reference video (`theme/reference/`, decision 100) |
| Videos | one folder per video (see section 3) |

A picture style is not part of a page: it is one file, `styles/<name>.md`, that any page can use (decision 119). The
brief names it, or the page's `[pictures] style` does. The profile loader puts it into the profile, so the stations
never know where the look came from. How to write one: [prompts.md](prompts.md).

Every prompt is a Markdown file, so each person can change the taste. The engine adds the required
answer format to the picture check, picture ranking and video check prompts itself, so editing them cannot break the pipeline. The
review prompt (`prompts/review.md`) holds its own answer shape; a broken answer is asked once more (decisions 100, 101).
How to write each prompt: [prompts.md](prompts.md).

## 3. Where files live

**A video's own files are in its folder. Global assets are in one shared folder in the project.**

| Place | Holds |
|---|---|
| `shared/` | global assets any page can use: fonts, sound effects, transitions, reusable pictures and clips |
| `styles/` | one `.md` file per picture style, for every page (decision 119) |
| `profiles/<page>/theme/` | assets of one page only: logo, end card, colours |
| `profiles/<page>/theme/pictures/` | the page's picture library, with a list of descriptions the studio reads to reuse pictures; any `Image` found outside the video's folder counts as reused (decision 83) |
| `videos/<id>/` | everything made or supplied for one video |

Inside `videos/<id>/`:

| Part | Written by |
|---|---|
| `brief.md` | studio |
| `input/`: images and clips you supply, and the voice take (decision 123) | you or the studio |
| `pictures/`: every generated option, and the chosen ones | engine |
| `voice/`: the audio of each line (its spoken text and word timings are kept in the job state) | engine |
| `clips/`: motion clips, one folder of frames per scene (decision 87) | engine |
| `work/`: temporary frames and mixes | engine, safe to delete (`reel clean`) |
| `output/`: final video and its look sheet (decision 59); each build is a new numbered file, never overwritten (decision 38). Also `<id>-thumbnail.png`, the thumbnail with the reel's number, written again by each `reel export` (decision 154) | engine |
| `post.toml`: the text that goes with the reel on each place; strict TOML, described in `docs/brief-format.md` (decisions 150, 153) | studio |
| `exports.json`: each video of the reel on a place, with its own id (`video_id`) and its link; a record is one of two kinds: sent by us (the build, the time of sending, draft or scheduled time) or found by `reel sync` (the time it was found, no build); a sync never removes one (decisions 150, 153, 156) | engine |
| `videos/channels.json` (beside the video folders, not in one): the cache of what each place said at its last good sync, for each video its id, text, link, published date, state and numbers; git ignores it, safe to delete, `reel sync` makes it again (decision 156) | engine |
| `insights.json`: the numbers `reel insights` or `reel sync` read, one entry per place, video and day (decision 153) | engine |
| `detail.html`: the reel as one saved page, written again by each `reel detail` (decision 155); safe to delete | engine |
| `preview.png` (decision 59), `report.md`, job state (`job.json`: the brief copy, each result and what it was made from, warnings, when the run started), logs | engine |

Rules:

- An asset is looked up by name: first in the video, then in the page theme, then in `shared/`.
  So a page or a video can override a global asset.
- Global assets are referenced, not copied into videos.
- A picture joins the page's library only when you choose it, never automatically.
- The engine only reads `shared/`. You decide what goes into it.
- The job state records which shared files were used, and a changed file counts as a changed input.
  Changing or deleting a shared file can therefore change how an old video rebuilds.
- Models and installed tools are not assets and stay outside.

## 4. Hexagonal layers

| Layer | Holds | Rule |
|---|---|---|
| Domain | Brief, Scene, Picture, Spoken line, Timeline, Job, errors | no files, no network, no tool names |
| Ports | interfaces the engine needs | no implementation |
| Application | the stations, the pipeline, the manager | depends only on domain and ports |
| Adapters | the real tools | depend on ports, never on each other |
| Pixels | small picture helpers (blank-edge trim, changed part) that more than one adapter needs | imports nothing else from the project; only adapters use it (decision 144) |
| Programs | the start, wait, log and stop of a program that an adapter runs itself (ComfyUI, mlx-audio) | imports nothing from the project; only adapters use it (decision 148) |
| Wiring | one place that reads the profile and builds the adapters | the only place that knows concrete classes |
| CLI | commands and output, like a controller | no business logic |

Dependencies point inward. import-linter checks this on every `make check`, so a wrong import fails the build.
The CLI calls the wiring, and that is its only way to the adapters: the rules allow that one path and no other (decision 37).
Only `adapters/jinja` imports Jinja2 (and its MarkupSafe), as only the picture adapters import Pillow (decision 155).

## 5. Ports

| Port | One job | First adapter | Possible later |
|---|---|---|---|
| Image generator | description → picture at the profile's size, blank edges trimmed (decisions 71, 72, 73) | Draw Things; ComfyUI, a program the engine starts and stops itself (decision 146); OpenAI images over its web API (decision 113; its key comes from `.env`, handed in by the wiring) | |
| Picture changer | picture + one change in words → the same picture with only that changed (decision 134). A page may leave it out | Draw Things; ComfyUI, with its own program, apart from the painter's (decision 146) | |
| Vision model | picture + questions (checks or facts, with the description) → answers; ranks pictures; sends a 768-px JPEG; ready when the tool lists the model (decisions 75, 76, 77, 85) | Molmo through Ollama, which cannot rank (decision 117); Strata | Claude |
| Text normalizer | written line → line as spoken (numbers in words), in pieces so a cue still finds its words (decision 41) | English, Bangla (decision 106) | |
| Speech synthesizer | line → audio; moods chosen in the profile (decision 46) | mlx-audio, a program the engine starts and stops itself, with phonon as its default model (decision 149); ElevenLabs over its web API (Bangla, decisions 104, 107; its key comes from `.env`, handed in by the wiring); IndicF5, the owner's local `say.py` (Bangla drafts, decision 143) | OpenAI TTS (planned), Piper |
| Take cutter | one supplied voice take → its length and pauses, and pieces cut out of it (decision 123) | ffmpeg, fixed in the wiring (the fake beside the fake finisher); used only on a page with `[voice_take]` | |
| Aligner | audio + spoken line → word timings | pauses in the audio | |
| Motion generator | a shot in words → clip (a folder of frames that loops), or nothing made (decisions 86, 87) | none: Wan was removed (decision 125), only the fake is left | a better video tool |
| Renderer | timeline + media → frames and mixed audio (the mix in plain Python, decision 57); preview, look and contact sheets (decisions 50, 51, 93); which characters a font cannot draw (decision 54); which words are wider than a line (decision 96) | new small renderer, drawing with Pillow (decision 39) | |
| Video finisher | frames + audio → video file at the profile's `[finish]` targets (decisions 63, 64, 68, 69) | ffmpeg | |
| Art reviewer | the video's sheet + the reference sheet + the review prompt → the raw answer text, or nothing (decision 99) | Claude headless (`claude -p`) | Strata |
| Picture inspector | painted picture → its colours as a small grid, so plain code finds bare paper at the edges (decision 116) and sees how much a change altered (decision 134) | Pillow, fixed in the wiring (the fake beside the fake image generator); not a tool | |
| Video inspector | finished video → its length, small grey frames, the sound as samples, a frame at a moment saved as a picture (decision 91) | ffmpeg, fixed in the wiring (the fake beside the fake finisher) | |
| Job store | save and load job state | the video's folder, JSON files | |
| Notifier | tell the human | terminal | macOS notification, email |
| Project files | read the brief and the profile, find an asset by name, fingerprint a file, write a text file in the video's folder, read and write the one cache file `videos/channels.json` with two calls that know only that file (decision 156), list the video folders, say whether a file exists in the video's folder (decision 65), read the text of a file in the video's folder or nothing (decision 114), the size of a video's `work/` folder and deleting it (decision 121), the free space of the disk (decision 139) | the local disk | |
| Channel | who is logged in; send one video as a draft or at a time, and give back its link (decision 150); give that video its thumbnail (decisions 151, 154: YouTube and Facebook both take one). Used by `reel export`, not by a station | YouTube and Facebook, each over its web API (its keys come from `.env`, handed in by the wiring); a fake | Instagram, TikTok |
| Insights | who is logged in; the numbers and state of a list of sent or found videos at one place, nothing for a number the place does not give (the table shows it as `-`) (decision 153). Also the list of one playlist or Page, each entry with its id, text and link, and the published date with the numbers (decision 156). Only reads and costs nothing; separate from Channel because it never sends. Used by `reel insights`, `reel sync` and `reel export next`, not by a station | YouTube (Data API and Analytics API) and Facebook (Graph API), each over its web API (its keys come from `.env`, handed in by the wiring); a fake | Instagram, TikTok |
| Thumbnail maker | put the reel's number on the first scene's picture and write the result (decision 154). Used by `reel export` between its check and its send, not by a station; separate from Renderer because the export needs nothing else of it | Pillow (the label pill and the frame-filling the renderer uses); a fake | |
| Reel page | the value of one reel (its steps, a card per scene and its six tabs, already collected from its files) → the text of one page (decision 155). Used by `reel detail`, not by a station | Jinja2 template files (`adapters/jinja`); a fake | |
| Clock | tell the time, wait until a time | the system clock | |
| Progress | say one short line about what the run is doing now (decision 140) | the terminal: standard error, with this Mac's own time in front; not a tool, fixed in the wiring | |

There is no text model port: the studio does all the writing.

Every tool can be released (`release`, safe to call twice) and used again afterwards; it then loads again. The pipeline releases each tool after its station, and the Pictures and Changes stations also release their painter between the painting and the checks of a round (decision 145).

A voice model with heavy libraries runs as a separate program, so they do not become engine dependencies.
Adapters reach a local server with Python's built-in web client (decision 47). Asking a tool whether it is ready never loads its model (decision 48). The renderer is ready only when Pillow can shape text, so Bangla is never drawn broken (decision 58).

## 6. The factory line

| # | Station | Takes → gives |
|---|---|---|
| 1 | Intake | `brief.md` → brief object |
| 2 | Validate | brief + profile → errors and warnings (the font and label width warnings ask the renderer, decisions 54, 96) |
| 3 | Pictures | descriptions or files → checked pictures |
| 4 | Changes | a scene's first picture + its `Change` lines → its next held pictures, checked; not there on a page without a picture changer (decision 134) |
| 5 | Voice | lines → audio and word timings; on a page with `[voice_take]`, one supplied take is cut into the lines instead (decisions 123, 127); when it is missing, the page's `when_missing` says stop or speak (decision 143) |
| 6 | Motion | the words of a moving scene → a filmed clip; nothing to do until there is a motion tool (decision 125) |
| 7 | Render | all media → video; the timing checks run on its timeline (decision 55) |
| 8 | Check | video → faults by time and scene, a contact sheet, vision answers; flags only, never stops the build (decisions 91 to 95) |
| 9 | Review | video → score and advice |
| 10 | Report | job → report for the human |

Rules:

- Each station does one job and never calls another. They share only the job.
- Intake copies the brief into the job when the run starts. Every station reads that copy, never `brief.md`,
  so editing the brief during a run changes only the next run.
- The pipeline does the handover: when one station finishes, it starts the next. It says when each starts and when it is done, so every station has a name (decision 140).
- The job records, per scene and per station, what each result was made from: the scene's fields, the
  profile settings and prompts used, the adapter and its options, and the files read. A rerun redoes only
  the results whose inputs changed, and what depends on them. A scene no longer in the brief is ignored.
- The job is saved after each station. A station that stops with an error keeps nothing it made in that run, so a rerun makes it again (decision 35). The one exception is a painted picture: the Pictures and Changes stations keep each one at once, with a small note beside it, and a rerun paints only the missing ones (decision 114).
- One brief per run. Local models cannot all stay in 16 GB, so each tool is released when its station is done (the pipeline does it, also when the station raised). A station that paints and checks also releases its painter before each round of checks (decision 145).
- Pictures are made in rounds over all scenes: paint one option for every scene still without a pass,
  then check them all; repeat up to the profile's option count, then the same with the backup description
  (decisions 80, 81). The hook (scene 1) gets every option and its passes are ranked (B12). Only one big
  model is working at a time.
- Pictures and Changes say each picture (painted, kept or not made, with its count in the round) and when a round of checking starts. A station says nothing else for itself (decision 140).
- A run may stop after the first three stations: `reel make --pictures-only` keeps Validate, Pictures and Changes, so the pictures are painted before the voice take exists (decision 141). The wiring chooses the stations and the tools to ask; no station and no port changes, and the pipeline does not know the option.
- No queue, event bus or dependency injection container.

## 7. Results and errors

Stations meet two kinds of problems.

- **A weak result:** something was made but is not good enough, such as a picture that misses its check.
  The station deals with it itself: a near pass, else the backup description, then the closest picture,
  flagged for the report.
  A tool that makes nothing, even after its own retries, is a weak result too: the tool says so as its answer,
  and the station skips that option or line and flags it. Only when a scene has nothing usable left does the
  station raise the "nothing usable" error.
- **An error:** a tool is broken or down, or the brief or the profile is wrong. Only the manager decides what happens.

| Error | Manager does |
|---|---|
| Temporary (server busy, time out, a lost connection, usage limit) | waits and retries a limited number of times; waits until the time the error names (the numbers are in the profile); before each wait it says why, until when (this Mac's time) and which retry it is (decision 140) |
| A tool is not running or not ready | checked before any work: prints every tool that is not ready, each with how to fix it, and exits |
| The brief or the profile is wrong (including a number the voice cannot say, decision 42), or nothing usable came out | prints the error, notifies you, and exits (a wrong profile is only printed: the notifier comes from the profile) |
| Not enough free disk space (decision 139) | checked by Render before it draws anything: prints how much the frames can need and how much the disk has free (and the size of this video's own `work/` folder, which is counted as room), says the pictures and the voice are kept and names `uv run reel clean --delete`, notifies you, and exits with 3; not retried, no `error.log` |
| Unknown error | keeps the log (`error.log` in the video's folder), notifies you, and exits; when the log cannot be written (a full disk), the first error and its traceback are in the message instead; the log starts with a line holding the time (decision 140) |

When the run finishes, the manager tells you how it ended with the ending it is given: for the whole line, that the video is built and where the report is; for a pictures-only run (decision 141), that the pictures are painted, how many things are to look at and what comes next. Waiting, errors, the log and notifying are the same for both.

Each port has exactly one adapter. The profile chooses it for the tool ports; project files, job store and clock
have one fixed adapter, set in the wiring. There are no fallback adapters:
if a tool is down, the run stops with a clear message.

The review only advises. To act on it, edit the brief in the studio and run again.

## 8. The renderer

It composes, and draws no illustrations:

- one full-screen picture per scene, or two or three held ones that cut on their words while the camera holds still (decision 134)
- slow camera moves that zoom and slide, named in the profile (decision 128), and motion clips where there are any
- a traveller: a small supplied picture that moves from stop to stop, with a dotted trail behind it, drawn by the engine (decision 131)
- effects on a painting: light that spreads from its lamps, steam, rain, and a supplied picture that lands; the painting is never bent (decision 132)
- text: title, labels, year, stamp, end card
- transitions, voice and sound effects

Things image models do badly (maps, charts, logos, real products) are supplied as image files.

## 9. Language independence

Development uses English, and the live coffee page uses Bangla. The engine assumes neither: the profile provides the voice adapter, the fonts,
the sentence punctuation used for word timing, and the writing rules.
Validation warns when a font cannot draw a character in the text (decision 54). Fonts are assets in `shared/fonts/` (decision 53).

### Numbers are spoken as words

Voices read digits badly, so a line is rewritten for speech before it reaches any voice:

- `2021` as a year → "twenty twenty-one"
- `5%` → "five percent", `৳250` → "two hundred and fifty taka"
- ranges, decimals and units the same way
- a pronunciation list in the profile, for names and unusual words (decision 44)

In Bangla: `২০২৮` → «দুই হাজার আটাশ», `৩৫০ টাকা` → «সাড়ে তিনশো টাকা». Tested with the old
local Bangla voice: digits sounded bad, words sounded right.

A timing cue that points at a number must still match the spoken words after conversion.
The engine splits a line into words at spaces, which holds for English and Bangla; a language written without
spaces would need its own word splitting.

Only the spoken text changes. Text on screen keeps its digits. The rules differ per language,
so each language has its own normalizer, built on our own rules and a table of examples, with no number library (decision 40). The report shows every rewritten line.

## 10. SOLID in this design

- **Single responsibility:** one station, one job.
- **Open/closed:** a new provider is a new adapter and one registration.
- **Liskov:** every adapter of a port passes the same contract tests.
- **Interface segregation:** small ports, even when one tool could serve several.
- **Dependency inversion:** stations receive ports. Only the wiring creates adapters.

## 11. Commands

| Command | Does |
|---|---|
| `reel check <brief>` | validate only, in seconds (also checks a `post.toml` that is there); exits 0 ready, 1 ready with things to look at, 2 wrong |
| `reel make <brief>` | ask every tool whether it is ready, then run the whole line for one brief, saying on standard error what it does (decision 140); exits 0 built clean, 1 built with things to look at, 2 brief or profile wrong, 3 stopped by an error |
| `reel make <brief> --pictures-only` | ask only the tools of Validate, Pictures and Changes and the notifier, paint the pictures and the changed pictures, save the job and stop: no voice, report, preview or video, so it works before the voice take exists; the last lines say where the pictures are, what wants a look and what comes next (effects that need places, the take, `reel make`); exits 0 or 1 by this run's warnings and the flags of the stations that ran, 2 brief or profile wrong, 3 stopped by an error (decision 141) |
| `reel script <brief>` | print the reel's whole spoken text, to paste into a voice website; speaks nothing, writes nothing; exits 0, or 2 brief or profile wrong (decision 122) |
| `reel status [project folder]` | where each video's job is (stations done) and what was flagged; the folder defaults to the current one; exits 0 |
| `reel clean [project folder]` | show how much `work/` space finished videos whose last run was before today can free; with `--delete`, delete it; exits 0 (decision 121) |
| `reel export <id> --youtube\|--facebook [--at "YYYY-MM-DD HH:MM"] [--again]` | put the finished video on YouTube, Facebook or both, as a draft, or scheduled at a time in this Mac's time (never public at once); it checks everything first and refuses with every problem named; each place runs alone; writes `exports.json`; gives each video its thumbnail (the first scene's picture with the reel's number on it, decision 154) and YouTube its language, and opens each link in the browser (decision 151); exits 0 all arrived, 1 all arrived but a thumbnail was not set, 2 refused with nothing sent, 3 a place failed, or an error while asking who is logged in (nothing sent) (decision 150) |
| `reel insights [<id>]` | show how the reels we exported or found do: one row per place and video (state, views, average watch time and its share of the reel, likes, comments, shares, new followers), `-` for a number a place does not give; asks only about the ids in `exports.json`; keeps the numbers in `insights.json`; each place runs alone; only reads and costs nothing; runs in the project folder as `reel status` does; exits 0 all read (also when nothing was exported), 2 something asked for is wrong (nothing is asked), 3 a place failed or an error stopped the run (decision 153) |
| `reel sync` | read the page's YouTube playlist and Facebook Page and the ids in `exports.json`, match each video to a reel (by id, then by exact text), write found records into `exports.json`, keep the numbers in `insights.json` and save the cache `videos/channels.json`; each place runs alone and a failed one keeps its old part; costs nothing; exits 0 all read, 2 a file or setting is wrong (nothing is asked), 3 a place failed (decision 156) |
| `reel list [--sync]` | show every reel of the page by number (status, published date, views, likes, comments, a line for each place) from our files and the cache, the folders left out and the next reel; needs no internet; with `--sync` it syncs first and still shows the list when a place failed; exits 0, 2 or 3 as `reel sync` (decision 156) |
| `reel export next --youtube\|--facebook [--at "..."] [--show]` | sync the asked places, then send the next reel (the lowest number on none of them) by the path of `reel export <id>`; one reel only, never jumping over one that is not ready; `--show` only says what would be sent; `--again` is refused (decision 156) |
| `reel detail <id>` | write `videos/<id>/detail.html`, the reel as one page (a top area and six tabs: Overview, Storyboard with a card per scene, Script, Video, Review, Post), and open it in the browser; it only reads the reel's files, asks no tool or place, and writes nothing but `detail.html`, runs in the project folder (decision 155); exits 0 written (also when the browser did not open: the path is printed), 2 no such reel, 3 an error such as a broken `job.json` |
| `reel connect --youtube\|--facebook` | log in to a place and save the login in the project's `.env`; prints the id to paste into the page's `[export]`; asks for and checks the permissions (YouTube three, Facebook five: decision 153); exits 0 connected, 2 missing keys, no flag or both flags, stopped at a question, no token pasted, a wrong Page number, or a `.env` that cannot be read, 3 the login failed (also when a permission was not granted) or the `.env` cannot be written after a good login (decisions 150, 153) |
| `reel doctor <brief>` | are the tools the profile needs ready? exits 0 all ready, 2 brief or profile wrong, 3 a tool not ready |

## 12. Risks

| Risk | Answer |
|---|---|
| Different agents write briefs of different quality | a strong studio guide, and `reel check` run until the brief passes |
| The engine cannot rewrite a bad picture description | backup description, closest picture, flag in the report |
| The same character looks different between shots | supply image files where consistency matters |
| Less lively than drawn actions | cuts, camera, motion clips and text timing |
