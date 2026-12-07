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
| Settings | language, video size, limits, which adapter fills each port, and that adapter's options |
| Prompts (`.md`) | picture style, picture checking, review |
| Studio guide (`.md`) | how to write for this page: voice, tone, house rules, lessons learned |
| Theme | fonts, colours, logo, end card, sound effects |
| Videos | one folder per video (see section 3) |

Every prompt is a Markdown file, so each person can change the taste. The engine adds the required
answer format to a prompt itself, so editing a prompt cannot break the pipeline.

## 3. Where files live

**A video's own files are in its folder. Global assets are in one shared folder in the project.**

| Place | Holds |
|---|---|
| `shared/` | global assets any page can use: fonts, sound effects, transitions, reusable pictures and clips |
| `profiles/<page>/theme/` | assets of one page only: logo, end card, colours |
| `videos/<id>/` | everything made or supplied for one video |

Inside `videos/<id>/`:

| Part | Written by |
|---|---|
| `brief.md` | studio |
| `input/`: images and clips you supply | you or the studio |
| `pictures/`: every generated option, and the chosen ones | engine |
| `voice/`: audio and word timings | engine |
| `clips/`: motion clips | engine |
| `work/`: temporary frames and mixes | engine, safe to delete |
| `output/`: final video and thumbnail | engine |
| `report.md`, job state, logs | engine |

Rules:

- An asset is looked up by name: first in the video, then in the page theme, then in `shared/`.
  So a page or a video can override a global asset.
- Global assets are referenced, not copied into videos.
- The engine only reads `shared/`. You decide what goes into it.
- The job state records which shared files were used, and a changed file counts as a changed input.
  Changing or deleting a shared file can therefore change how an old video rebuilds.
- Models and installed tools are not assets and stay outside.

## 4. Hexagonal layers

| Layer | Holds | Rule |
|---|---|---|
| Domain | Brief, Scene, Picture, Voice line, Timeline, Job, errors | no files, no network, no tool names |
| Ports | interfaces the engine needs | no implementation |
| Application | the stations, the pipeline, the manager | depends only on domain and ports |
| Adapters | the real tools | depend on ports, never on each other |
| Wiring | one place that reads the profile and builds the adapters | the only place that knows concrete classes |
| CLI | commands and output, like a controller | no business logic |

Dependencies point inward. import-linter checks this on every `make check`, so a wrong import fails the build.

## 5. Ports

| Port | One job | First adapter | Possible later |
|---|---|---|---|
| Image generator | description → picture | Draw Things | OpenAI images |
| Vision model | picture + questions → answers | Strata | Ollama, Claude |
| Text normalizer | written line → line as spoken (numbers in words) | English | Bangla |
| Speech synthesizer | line → audio | Ollama phonon (English) | OpenAI TTS (planned), Piper, ElevenLabs |
| Motion generator | still picture → clip | Wan | none |
| Renderer | timeline + media → frames | new small renderer | |
| Video finisher | frames + audio → video file | ffmpeg | |
| Job store | save and load job state | the video's folder, JSON files | |
| Notifier | tell the human | terminal, macOS notification | email |

There is no text model port: the studio does all the writing.

A voice model with heavy libraries runs as a separate program, so they do not become engine dependencies.

## 6. The factory line

| # | Station | Takes → gives |
|---|---|---|
| 1 | Intake | `brief.md` → brief object |
| 2 | Validate | brief + profile → errors and warnings |
| 3 | Pictures | descriptions or files → checked pictures |
| 4 | Voice | lines → audio and word timings |
| 5 | Motion | pictures → moving clips |
| 6 | Render | all media → video |
| 7 | Check | video → technical problems |
| 8 | Review | video → score and advice |
| 9 | Report | job → report for the human |

Rules:

- Each station does one job and never calls another. They share only the job.
- The pipeline does the handover: when one station finishes, it starts the next.
- A station is skipped when its inputs have not changed, so a rerun resumes and redoes only changed scenes.
- One job at a time. Local models cannot all stay in 16 GB, so each adapter releases its model when done.
- No queue, event bus or dependency injection container.

## 7. The manager

Stations report problems. Only the manager decides what happens next.

| Problem | Manager does |
|---|---|
| Temporary (server busy, time out) | waits and retries, a limited number of times |
| Picture does not pass | tries the backup description, then takes the closest picture and flags it |
| Nothing usable, or the brief is wrong | stops this job, notifies you, continues with the next |
| Unknown error | stops the job, keeps the log, notifies you |

The review only advises. To act on it, edit the brief in the studio and run again.

## 8. The renderer

It composes, and draws no illustrations:

- one full-screen picture per scene
- slow camera moves, and motion clips where there are any
- text: title, labels, year, stamp, end card
- transitions, voice and sound effects

Things image models do badly (maps, charts, logos, real products) are supplied as image files.

## 9. Language independence

Development uses English, and the live coffee page will use Bangla. The engine assumes neither: the profile provides the voice adapter, the fonts,
the sentence punctuation used for word timing, and the writing rules.
Validation warns when a font cannot draw a character in the text.

### Numbers are spoken as words

Voices read digits badly, so a line is rewritten for speech before it reaches any voice:

- `2021` as a year → "twenty twenty-one"
- `5%` → "five percent", `৳250` → "two hundred and fifty taka"
- ranges, decimals and units the same way
- a pronunciation list in the profile, for names and unusual words

In Bangla: `২০২৮` → «দুই হাজার আটাশ», `৩৫০ টাকা` → «সাড়ে তিনশো টাকা». Tested with the old
local Bangla voice: digits sounded bad, words sounded right.

A timing cue that points at a number must still match the spoken words after conversion.

Only the spoken text changes. Text on screen keeps its digits. The rules differ per language,
so each language has its own normalizer. The report shows every rewritten line.

## 10. SOLID in this design

- **Single responsibility:** one station, one job.
- **Open/closed:** a new provider is a new adapter and one registration.
- **Liskov:** every adapter of a port passes the same contract tests.
- **Interface segregation:** small ports, even when one tool could serve several.
- **Dependency inversion:** stations receive ports. Only the wiring creates adapters.

## 11. Commands

| Command | Does |
|---|---|
| `reel check <brief>` | validate only, in seconds |
| `reel make <brief>` | run the whole line |
| `reel status` | where each job is and what failed |
| `reel doctor` | are the tools the profile needs ready? |

## 12. Risks

| Risk | Answer |
|---|---|
| Different agents write briefs of different quality | a strong studio guide, and `reel check` run until the brief passes |
| The engine cannot rewrite a bad picture description | backup description, closest picture, flag in the report |
| The same character looks different between shots | supply image files where consistency matters |
| Less lively than drawn actions | cuts, camera, motion clips and text timing |
