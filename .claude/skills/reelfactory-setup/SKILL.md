---
name: reelfactory-setup
description: Set up or repair a reelfactory install and prove it works. Use on a new Mac, after a fresh clone, when `make check` or `uv sync` fails, when `reel doctor` reports a tool that is not ready (fribidi, ffmpeg, mlx-audio (the voice), Ollama (Molmo), Draw Things, ComfyUI, Strata, Claude Code), or before the first `painted` build.
---

# Setting up reelfactory

The full guide is `docs/setup.md`. Prompt files are explained in `docs/prompts.md`. Read the section you need
there. Do not copy it into your answers, and do not invent steps: if a step is not in `docs/setup.md`, say so.

For the whole way from a clone, with the person's choices and a checklist, the agent `setup` (`.claude/agents/setup.md`) uses this skill.

Work in the project folder. Run the steps in order. After each one, check what it says to check, and stop on
the first failure: read the message (the tools name their own fix) and fix that, not something else.

## The rule: everything goes through our commands

- Check, build and prove only with our commands: `make check`, `uv run reel doctor`, `uv run reel check`,
  `uv run reel make`, `uv run reel status`. Never talk to a tool directly (no `curl` to Draw Things, ComfyUI, Strata,
  Ollama, mlx-audio, no hand-run `ffmpeg`, no one-off Python scripts): if a command does not say what you need, say so.
- Customize only when the human asks to change an existing reel (README decision 103). Then change only that
  video's files in `videos/<id>/` (its `brief.md`, a supplied picture), and finish with `uv run reel check` and
  `uv run reel make` on it. Never change engine code, a profile or a prompt for one reel (the one exception is the verdict table in a page's `guide.md`, README decision 105).
- Besides those commands you may only look: `uname -m`, `sw_vers`, `sysctl -n hw.memsize`, `df -h .`, `which`, `ls`, `brew list`, `git status`, and `shasum` on a downloaded file.
- During setup only, after the human says yes, you may run the install commands `docs/setup.md` lists
  (`brew install`, the five mlx-audio lines of step 2 (about 0.7 GB), `brew services start ollama`, `ollama pull molmo3`, the reference video `cp`, and for
  ComfyUI the `git clone`, `git checkout`, `pip install -r` and, after a yes to the 9.4 GB download, the `curl` lines of 4.1b).
- You may not run `sudo`, `brew install`, or app installs without the human saying so. Never write into `shared/`.

## Step 1: find out what is already there

```sh
uname -m
which brew uv ffmpeg claude
ls /usr/local/lib/libfribidi.dylib
ls ~/mlx-audio/models/phonon-31m-en/model.safetensors
```

- `uname -m` must say `arm64`. If not, stop: the guide is for Apple silicon.
- Anything missing from `which` or the fribidi file is a gap for step 2. A missing `model.safetensors` is also a gap for step 2, and
  anything else wrong with the voice shows in step 4: `reel doctor` names the missing part with its fix. `ollama` is needed only for the painted page (Molmo).

## Step 2: install the tools (the human runs sudo)

If something is missing, give the human these exact words and wait for them to say it is done.

If `brew` is missing: "Please install Homebrew from https://brew.sh, then tell me."

For the tools, offer to run this yourself, and ask first:

```sh
brew install uv ffmpeg fribidi
```

Then the English voice (phonon through mlx-audio, README decision 149). Say first that it downloads about 0.7 GB, and run
these lines after a yes:

```sh
uv venv --python 3.12 ~/mlx-audio/.venv
uv pip install --python ~/mlx-audio/.venv/bin/python "mlx-audio[server,tts]==0.6.13"
~/mlx-audio/.venv/bin/hf download gradium/phonon-31m-en --exclude "*.gguf" --local-dir ~/mlx-audio/models/phonon-31m-en
mkdir -p ~/mlx-audio/models/phonon-31m-en/voices
curl -L --fail -o ~/mlx-audio/models/phonon-31m-en/voices/Hugh.safetensors https://huggingface.co/gradium/phonon-voices/resolve/main/voices/YyKcxPG7iIgS3jsK.safetensors
```

Keep the pinned version. Check the two files with `shasum -a 256` against the sums in `docs/setup.md` section 2.
Do not run `ollama rm phonon`: the owner's `teachvid` still uses it.

The order differs from `docs/setup.md` because the human runs the sudo line.

The fribidi link needs `sudo`. Tell the human: "Please run this in your terminal. It needs your password:
`sudo mkdir -p /usr/local/lib && sudo ln -s /opt/homebrew/lib/libfribidi.0.dylib /usr/local/lib/libfribidi.dylib`
Tell me when it is done." If the file already exists, skip it.

Check: `ls /usr/local/lib/libfribidi.dylib` finds the file. `reel doctor` in step 4 checks the rest.

## Step 3: install the project and run the checks

```sh
uv sync
make check
```

Check: `make check` ends with `passed` and no failure. It takes about a minute and a half. A failure in a fribidi or Bangla
test means step 2 is not finished. Never edit a check, a lint rule or a test to make it pass.

## Step 4: prove the demo works

```sh
uv run reel doctor videos/demo/brief.md
uv run reel check videos/demo/brief.md
uv run reel make videos/demo/brief.md
```

Check:

- `doctor` lists every tool as ready and exits 0. If one is not ready, its message has the fix; see the
  troubleshooting table in `docs/setup.md` section 7.
- `check` ends with "The brief is ready."
- `make` ends with a "Done" message and writes `videos/demo/output/demo-1.mp4` (or the next number). An exit code of
  0 or 1 is a built video. 2 or 3 is a failure: read the message and `videos/demo/error.log` if it exists.

Run `ls videos/demo/output` to see the file. Do not commit anything.

## Step 5: the painted page (only when the human wants it)

Skip this unless the human asked for pictures from descriptions. It needs the human for every part.

First check what `doctor` says:

```sh
uv run reel doctor videos/painted/brief.md
```

Tell the human, in these words, for each tool that is not ready:

- Painter. Read the page's `settings.toml` (`[adapters.image_generator] use`): `painted` uses Draw Things, `coffee-bd` uses ComfyUI.
- Draw Things: "Please install Draw Things from the Mac App Store. Open it, turn on its API server (protocol HTTP,
  port 7860), then download the model `flux_3_klein_i4x.ckpt` (and select it) inside
  the app. I cannot check the models from here."
- ComfyUI (`coffee-bd`; `docs/setup.md` 4.1b): only a human can install the app: "Please install Comfy Desktop from comfy.org and open it
  once, then tell me." It need not stay open. After that, ask "May I install the add-on ComfyUI-GGUF and its Python packages into
  ComfyUI's own Python?" and, after a yes, run the lines of 4.1b (`cd ~/ComfyUI-Installs/ComfyUI/ComfyUI`, `git clone`, `git checkout 6ea2651`,
  `.venv/bin/python -m pip install -r custom_nodes/ComfyUI-GGUF/requirements.txt`). The three model files (9.4 GB) are a download: ask
  first, and after a yes run the three `curl -L --fail -C - -o <folder>/<file> <address>` lines of 4.1b, then the one `shasum -a 256` line and compare the sums. Never start ComfyUI yourself: the engine does.
- Molmo, the picture checker: ask "May I run `brew install ollama`, `brew services start ollama` and `ollama pull molmo3`? It downloads 4.5 GB." and run them after a yes.
- Strata, only when the page's `settings.toml` says `use = "strata"`: "Please install the Strata app from
  github.com/Niko1221/Strata, open it and load the model `inkling-2-mini-sq-10`. Run only this one Strata, no
  second server from the terminal."
- Claude Code: "Please run `claude` once in your terminal and sign in. The art review sends two frame sheets to Claude
  and uses your Claude usage."
- Reference video: "Please copy your approved reference video to
  `profiles/painted/theme/reference/painted-reference.mp4`. The coffee project has it at
  `~/Sites/coffee/assets/reference/painted-reference.mp4`." You may run that `cp` yourself when the human says
  yes. The `coffee-bd` page needs the same file at `profiles/coffee-bd/theme/reference/coffee-reference.mp4`
  (docs/setup.md 4.4). Check with `ls -l profiles/painted/theme/reference/ profiles/coffee-bd/theme/reference/`.

Draw Things and Strata cannot be installed or have their models downloaded by you. The ComfyUI app cannot be installed by you either;
its add-on and model files can, as above, after a yes.

For the `coffee-bd` page the voice is a file the human makes on the ElevenLabs website, so it needs no key (docs/setup.md 4b).
While that file is missing, the local IndicF5 voice in `~/Sites/coffee/tts` speaks a draft (README 143).
Only when the page's settings choose `elevenlabs` again does the API speak; then `reel doctor` names a missing key as
`ELEVENLABS_API_KEY is not set`. Tell the human: "Please put `ELEVENLABS_API_KEY=your-key` on its own line in the
`.env` file in the project folder, then tell me." Never write the key yourself, never print it, and never ask the
human to paste it into the chat. Doctor only looks up the voices (no credits). Do not run `reel make` or the
`--paid` ElevenLabs tests unless the human asks: every spoken line spends credits.

Check: `reel doctor videos/painted/brief.md` exits 0 (for `coffee-bd`, `reel doctor` on one of its briefs). Doctor does see ComfyUI's
files (the program, the add-on and the three models) and names the first missing one with its path. It cannot see the Draw Things models, the Claude login,
or a second Strata server. If the human says memory is short, `docs/setup.md` section 4.2b has Strata's idle unload and
`release_wait_seconds` settings. Do not change `profiles/painted/settings.toml` unless the human agrees.

Do not run `reel make videos/painted/brief.md` unless the human asks. It takes about 15 minutes with Draw Things and longer with ComfyUI, uses the painter,
Molmo and the human's Claude usage.

## Step 6: the real tests (only when asked)

```sh
uv run pytest --real -m real --no-cov
```

They call real tools, and the Claude and painted ones take a long time or use Claude usage. To limit them, pick by
name, for example `-k "ffmpeg or mlx"`. `--real` alone spends nothing: the ElevenLabs tests are
marked `paid` and need `--real --paid` (2 one-word lines). Add `--paid` only when the human asks.

## How to prove success

Report these, and nothing you did not run:

1. `make check` passed (paste its last line).
2. `uv run reel doctor videos/demo/brief.md` exited 0.
3. `uv run reel make videos/demo/brief.md` made an `.mp4` in `videos/demo/output/` (give its path).
4. For the painted page: what `doctor` said, and which steps still wait for the human.

Say plainly what you could not check. Never say a Draw Things model, a Claude login or a Strata state is fine
unless the human told you so.
