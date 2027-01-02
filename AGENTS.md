# Rules for coding agents

reelfactory is a local, command line video factory: `brief.md` in, video and report out.

**Status: built and in use.** The current state (what is done, open gates, what waits for the owner) is only at the top of `docs/tasks.md`.
Work one task at a time from `docs/tasks.md`, in order, through the manager.

Read before changing anything: `docs/architecture.md`, `docs/brief-format.md`, `docs/build-order.md`, `docs/behaviour.md`, `docs/tasks.md`.
Work is run by three agents in `.claude/agents/`: the manager (start it with `claude --agent manager`) hands one task at a time to the builder and sends the result to the reviewer.
The text of every agent and skill lives once, in `.claude/`. agy (`.agents/`), pi (`.pi/agents/`) and Codex (`.codex/agents/`) have a small file for each agent that points there, and `.agents/skills` is a link to `.claude/skills` (README 157). Change the text only in `.claude/`; a new agent needs its file in all three.
Never drop a behaviour from `docs/behaviour.md` silently: move it to "Not taken" with a reason.

## Working with the owner

- Experienced PHP web developer who knows architecture and design, and is learning professional Python.
- Keep explanations short and plain. Recommend one option and say why.
- Ask when a request is unclear.

## Using the app (README 103)

- Work through our commands only: `make check`, `reel doctor`, `reel check`, `reel make`, `reel script`, `reel status`,
  `reel clean` (shows only; ask the owner before `--delete`), `reel insights`, `reel detail`, `reel sync`, `reel list`, `reel export` and `reel connect` (below). Never drive
  Draw Things, ComfyUI, Strata, Ollama, mlx-audio or ffmpeg by hand, and write no one-off scripts.
- A page that uses any paid API, for its voice (`elevenlabs` without a `[voice_take]`, or with `when_missing = "speak"` and no take) or its pictures (openai-demo, OpenAI), spends money on `reel make`:
  ask the owner before running it. `reel make --pictures-only` spends money only on a page with paid pictures (it paints them); a paid voice is not touched by it. Ask before that too.
- `reel export <id> --youtube|--facebook [--at "YYYY-MM-DD HH:MM"] [--again]` puts a finished reel on a channel as a draft or scheduled, never public at once (a draft waits for the owner; a scheduled reel goes public by itself at its time) (README 150). Both places get the first scene's picture, with the reel's number on it (written as `output/<id>-thumbnail.png`), or `input/thumbnail.png` as it is, as their thumbnail (README 151, 154).
  `reel export next --youtube|--facebook [--at "..."] [--show]` sends one reel, the next one by number, after a sync of the asked places (README 156). `--show` says which reel it is and what would be sent, and sends nothing.
  Ask the owner before every `reel export`, `next` too (only `next --show` needs no asking): it puts a video on a channel, even as a draft. Never run `reel connect`: it needs the owner's browser and login.
  A reel's `post.toml` (written by the studio; its format is in `docs/brief-format.md`), `exports.json` (the engine's record of what was sent or found on a channel, with each video's id) and `insights.json` (the numbers `reel insights` kept) live in `videos/<id>/`. `videos/channels.json` is the one cache of what the channels said (README 156); it can be deleted, `reel sync` makes it again.
- `reel insights [<id>]` shows how the reels we exported do on YouTube and Facebook, only the ones recorded in `exports.json`, sent by us or found by `reel sync` (README 153, 156). It only reads and costs nothing, so you may run it without asking. It needs the owner's logins, made by `reel connect`; if it says a login is missing or too old, tell the owner to run `reel connect` (never run it yourself).
- `reel sync` reads the page's YouTube playlist and Facebook Page, matches their videos to our reels and saves the result (README 156). `reel list [--sync]` shows every reel by number with its status, published date and numbers, and the next reel; it reads the saved cache and with `--sync` syncs first. Both only read from the channels and cost nothing, so you may run them without asking. `reel sync`, `reel list --sync` and `reel export next` need the logins of `reel connect` like `reel insights`; plain `reel list` needs none.
- `reel detail <id>` writes one reel as a page, `videos/<id>/detail.html`, and opens it in the browser on the owner's Mac (README 155). It only reads the reel's files, costs nothing, and writes nothing but `detail.html`, so you may run it without asking.
- API keys live only in the project's `.env`, read only by the wiring. Never write a key into a profile, a file or a message.
- Customize only when the user asks to change an existing reel: then change only that video's files in
  `videos/<id>/` and finish with `reel check` and `reel make`. Never change engine code, a profile or a prompt for one reel. The one exception: when the user gives a verdict on a video, add the row to the verdict table at the end of the page's `guide.md`
  (and, for coffee-bd, in `marketing/taste.md`).
- The agent `coffee-director` (`.claude/agents/`) writes and judges coffee-bd reels by the owner's taste. It advises: it never passes a gate, picks a topic or spends money.
- Writing a new reel: follow `.claude/skills/reelfactory-write-brief/SKILL.md` and the page's `guide.md`, and stop at a passing `reel check`.
- Setting up after a clone: the agent `setup` (`.claude/agents/setup.md`, `claude --agent setup`) goes through it with the person as a checklist (README 152). Any other coding agent asked to set the project up reads that file and does the same.
- Setting up a Mac: after the user says yes, you may run the install commands `docs/setup.md` lists. Follow `.claude/skills/reelfactory-setup/SKILL.md` and `docs/setup.md`.

## Architecture rules

- Ports and adapters. Dependencies point inward: adapters know ports, the domain knows nothing outside itself.
- Only the wiring creates concrete adapters. The CLI holds no business logic.
- SOLID. One station does one job and never calls another station.
- A weak result (a picture that misses its check) is handled by its station and flagged. Only the manager decides what happens on an error.
- One adapter per port, no fallbacks: a tool that is down stops the run with a clear message. One brief per run. A missing voice take is not a tool that is down: the page's `when_missing` decides (README 143).
- The engine does not know the business, the language or the tools. Those belong to a profile or an adapter.
- Develop in English with phonon through mlx-audio (README 149). The live page, coffee-bd, is Bangla, so never assume English in code. OpenAI TTS is a planned later adapter.
- Prompts are `.md` files in a profile, never strings in code.
- The engine makes no creative decisions: the brief is the full script.
- Pictures are generated or supplied as files. The engine draws no illustrations in code, only text, a traveller's dotted trail (README 131), and light, steam and rain over a painting (README 132). An agent may supply an exact picture
  (an inside view, an exact count) made from a trusted source, in the page's look (README 130).
- A scene may change in steps (`Change`, README 134). The owner's rules: do not overuse it, and no camera movement in it.
- The kind of picture for each line: the owner chooses the menu (the guide's "Which kind of picture"), the brief's writer picks from it, the engine never chooses.
- Keep it simple: no queue, event bus or dependency injection container.

## Checking pictures

- Molmo (through Ollama) checks the painted pages' pictures; Strata is the other adapter (README 117).
- Nobody checks pictures by hand: never add a step that waits for a person to look. A fault no viewer notices in 5 seconds is acceptable (README 115).
- A check question is short and about one thing. Use `(good answer: no)` and `If yes to "...": ` (docs/prompts.md), never "answer yes when none is shown".

## Voice

- coffee-bd's voice is a file the owner makes on the ElevenLabs website from the text of `reel script`, saved as `videos/<id>/input/voice.mp3`;
  `reel make` cuts it into lines (README 122, 123). Edit the lines before the take: a line changed after it needs a new take.
- While that file is missing, coffee-bd warns and speaks with IndicF5, the owner's local voice in `~/Sites/coffee/tts` (README 143): free, for drafts only, never to be posted. The file always wins when it is there.
- A voice never receives digits. Every number is turned into words, the way people say it, before speech.
  English: `2028` → "twenty twenty-eight". Bangla: `২০২৮` → «দুই হাজার আটাশ», `৩৫০ টাকা` → «সাড়ে তিনশো টাকা».
- Text on screen (labels, years, titles) keeps digits.
- The conversion is the engine's job, per language (the text normalizer port). Briefs write numbers normally.
- A timing cue on a number must still match after conversion. Cues are written `@ word` or `@ 0.2s` (see `docs/brief-format.md`).

## Files

- Global assets: `shared/`, kept once and never copied into videos. The engine only reads it.
- Assets of one page: `profiles/<page>/theme/`.
- coffee-bd's reel plan, briefs and fact bank: `profiles/coffee-bd/marketing/` (start at its `README.md`). Old finished reels to look at: `archive/coffee-reels/`, ignored by git (README 126).
- Everything made or supplied for one video: `videos/<id>/`. Git ignores `videos/` (README 120): never commit a reel or its brief.
- Picture styles: `styles/<name>.md`, one file per look, for every page. The brief's `style` names one, else the page's `[pictures] style` (README 119). A new look is a new style file, never a new profile.
- Lookup order by name: video, page theme, `shared/`.
- Fonts are assets (`shared/fonts/`); the profile's `[text]` table names the font, sizes, colours and where text sits (README 52, 53, 56).
- Settings use TOML: a profile's `settings.toml`, and the brief's front matter between `+++` lines. The rest of
  the brief is Markdown (`## Scene N`, `- Field: value`, the facts table).

## Code (when it starts)

- Readable first: simple, plain code a Python learner can follow, never at the cost of the layers and ports.
- Python 3.14 with uv, as an installable package with one `reel` command.
- Typer, Pydantic, pytest, ruff, pyright, import-linter. Pillow is imported only by the renderer, image generator and vision model adapters, and by the shared `pixels/` helpers (README 39, 51, 72, 77, 144). Pillow also reads pictures for the picture inspector (README 116) and the picture changer (README 134), and draws the reel's number for the thumbnail maker (README 154). Jinja2 is imported only by the page adapter `adapters/jinja` (README 155).
- import-linter enforces the layers. Never weaken a layer rule to make an import pass: fix the design.
  The one allowed path to the adapters from the CLI is through the wiring (README 37).
- pyright is strict for the domain and the ports.
- A contract test for every port, run against the fake and the real adapter.
- Tests that call a real tool are marked `real` and run only when asked.
- `make check` runs every check and must pass before every commit.
- Follow the steps in `docs/build-order.md`. Each ends with something that runs.

## Keeping documents true

When a decision changes, update `README.md` (decisions), the matching file in `docs/` and this file together.
