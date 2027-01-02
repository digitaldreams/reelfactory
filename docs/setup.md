# Setting up reelfactory

This guide takes a developer from a clean Apple silicon Mac to a working install, step by step. Each step says
what it checks and what usually goes wrong. The short version is in the README's "Getting started"; this is the
long one.

There are two levels. Sections 1 to 3 need no AI app: they give you the `demo` and `sample` videos. Section 4
adds the apps for the `painted` page, which makes pictures from descriptions.

**With a guide.** In the project folder, run `claude --agent setup`. The setup agent (`.claude/agents/setup.md`) asks what you want to make,
writes a checklist of only the steps you need (`setup-checklist.md`, ignored by git), does what it may after your yes, and tells you exactly
what only you can do. Run it again to go on where you stopped. In agy, run `agy --agent setup`. With another coding agent, say: "Read `.claude/agents/setup.md` and set this
project up with me." How it does each install step is in the skill `.claude/skills/reelfactory-setup/SKILL.md`.

Prompts are explained in [prompts.md](prompts.md). The brief is explained in [brief-format.md](brief-format.md).

## 1. What you need

- An Apple silicon Mac. The painted page has been run on an M-series Mac with 16 GB of memory.
- [Homebrew](https://brew.sh).
- Free disk space for the models. Known sizes: the voice folder `~/mlx-audio` is about 0.7 GB; `molmo3`, the picture
  checker, is 4.5 GB on disk and 5 to 7 GB of memory while it checks. The size of the
  Draw Things model was not measured. ComfyUI's three model files are 9.4 GB together (step 4.1b).
- Time. `make check` takes about a minute and a half. The demo video takes about half a minute. A painted video takes about
  15 minutes (on an M6 with 16 GB).

## 2. Install the tools

Run this once, in any terminal:

```sh
brew install uv ffmpeg fribidi
sudo mkdir -p /usr/local/lib && sudo ln -s /opt/homebrew/lib/libfribidi.0.dylib /usr/local/lib/libfribidi.dylib
```

What each does:

| Tool | Why |
|---|---|
| `uv` | installs Python 3.14 and the project's libraries. It can also be installed with `curl -LsSf https://astral.sh/uv/install.sh \| sh` |
| `mlx-audio` and `phonon` (the lines below) | the English voice. mlx-audio is a program the engine starts and stops itself; phonon is its default model |
| `ffmpeg` | puts the frames and the sound together and measures the result |
| `fribidi` and the link | lets the renderer shape text. See the trap below |

**Trap: the fribidi link.** Pillow looks for the fribidi library in `/usr/local/lib`, and Homebrew puts it in
`/opt/homebrew/lib`. The `ln` line bridges the two. It needs `sudo`, so you type it yourself. An environment
variable cannot replace it, because macOS strips it from `make` (decision 58). Without the link, `reel doctor`
and `reel make` stop before any work on every page that draws with the Pillow renderer (demo and painted), and print this fix. Do this step before `make check`: one
test needs it.

If `ln` says the file exists, the link is already there. Leave it.

Now the voice. It lives in one folder, `~/mlx-audio`, with its own Python (3.12) and the model. These lines download
about 0.7 GB (decision 149):

```sh
uv venv --python 3.12 ~/mlx-audio/.venv
uv pip install --python ~/mlx-audio/.venv/bin/python "mlx-audio[server,tts]==0.6.13"
~/mlx-audio/.venv/bin/hf download gradium/phonon-31m-en --exclude "*.gguf" --local-dir ~/mlx-audio/models/phonon-31m-en
mkdir -p ~/mlx-audio/models/phonon-31m-en/voices
curl -L --fail -o ~/mlx-audio/models/phonon-31m-en/voices/Hugh.safetensors https://huggingface.co/gradium/phonon-voices/resolve/main/voices/YyKcxPG7iIgS3jsK.safetensors
```

- The version is pinned (`==0.6.13`): mlx-audio had three releases in eight days. Do not change it without a reason.
- `--exclude` leaves out two files (120 MB) that mlx-audio does not read.
- Check the two files with `shasum -a 256 <file>`:

  | File | SHA-256 |
  |---|---|
  | `~/mlx-audio/models/phonon-31m-en/model.safetensors` | `8a04cf833cfe69b67c2ec968b2d31244655b9accc84ade9c0ebcc176f2074607` |
  | `~/mlx-audio/models/phonon-31m-en/voices/Hugh.safetensors` | `3169d74b47a54d1eb15e4c243f56393abe9fe90c7e1c308ecf96ee67618b152a` |

- The engine never downloads a model: it runs the program offline. A model that is not in `models/` stops the run with
  a message that points here.
- `ollama rm phonon` is not part of this. The owner's `teachvid` project still speaks with Ollama's phonon.
- Ollama is no longer needed for the voice. Only Molmo, the picture checker of the painted page, needs it (step 4.2).

### Another voice or another model

**Another phonon voice.** The catalogue is at huggingface.co/gradium/phonon-voices. Its table gives each voice a code
(Hugh is `YyKcxPG7iIgS3jsK`). Download `voices/<code>.safetensors` to
`~/mlx-audio/models/phonon-31m-en/voices/<Name>.safetensors`, as the `curl` line above does for Hugh, then set `voice = "<Name>"`
(or a voice per mood in `mood_voices`) in the page's `settings.toml`. phonon knows a voice by the file name, so the name is the
file's name (small letters work too).

**Another model.** Put it in its own folder in `~/mlx-audio/models/`, in mlx format, with `config.json` and `model.safetensors`.
Then set `model` (the folder's name) and `voice` in the page's `settings.toml`. This guide gives no download line for Ming or
Qwen3-TTS. Measured on this Mac (M6, 16 GB) with mlx-audio 0.6.13, 26 and 27 Dec:

| Model | One line | Highest memory | Sound | Moods |
|---|---|---|---|---|
| phonon 31M | 0.2 to 0.3 s; the first after a start 0.3 to 6 s | 1.4 GB | 24 kHz | a voice per mood |
| Ming 0.5B, 8-bit | 1 to 3 s | 2.4 GB | 44.1 kHz | a voice per mood |
| Qwen3-TTS 1.7B, 8-bit | 2 to 7 s | 10 to 11 GB | 24 kHz | an instruction per line, same speaker (not built) |

**Warning about Ming.** With a voice name it does not know, Ming speaks in some other voice and gives no error, so `reel doctor`
cannot catch it. After you choose a Ming voice, listen once. phonon and Qwen3-TTS do tell you: phonon answers with the list of
voices, and Qwen's voices are read from its `config.json`.

**Licences.** phonon 31M and Qwen3-TTS are Apache 2.0, Ming is MIT. Never use phonon 40M: its licence forbids commercial use.

## 3. Install the project and prove it works

In the project folder:

```sh
uv sync
make check
```

- `uv sync` creates `.venv` and installs the libraries. It also installs Python 3.14 if you have none.
- `make check` runs the style check, the type check, the layer check and the tests. It must end with
  `passed`. This checks the code, not your tools: the tests use fakes.

Now ask whether the tools are ready. The demo uses the real voice, the real renderer and ffmpeg:

```sh
uv run reel doctor videos/demo/brief.md
```

It lists every tool of the page as ready, or names the one that is not, with its fix. Exit code 0 means all ready.

Check the brief without starting any tool, then make the video:

```sh
uv run reel check videos/demo/brief.md
uv run reel make videos/demo/brief.md
```

The demo's pictures are files in `videos/demo/input/`, so it needs no AI app. When it ends you have, in
`videos/demo/`:

- `output/demo-1.mp4`, the finished video;
- `output/demo-1-look.png`, a sheet of frames to glance at;
- `report.md`, what was done and what to look at.

Run `reel make` again: with nothing changed it makes nothing new. After a change it builds `demo-2.mp4` and keeps
`demo-1.mp4`.

While it works, `reel make` says on standard error what it is doing, one short line at a time with this Mac's own time in front (decision 140). A build can take 20 to 45 minutes, so you can see it is not stuck:

```text
09:12:03  validate: started
09:12:03  validate: done
09:12:03  pictures: started
09:12:41  scene 2, option 1: painted (picture 1 of 11)
09:19:10  checking 11 pictures
09:26:52  scene 1, option 2: kept from an earlier run (picture 1 of 1)
09:41:07  waiting until 14:35 (retry 1 of 3): <the reason the tool gave>
```

A line like the last one means a usage limit or a busy server: the run waits and goes on by itself. A date shows in front of the time when it is not today. The finished video's message and the exit code are not changed.

`reel make` ends with an exit code. 0: built, nothing to look at. 1: built, the report lists things to look at.
2: the brief or profile is wrong, nothing built. 3: a tool or the run failed, no video.

The `sample` page uses fakes for the voice, the aligner, the renderer, the finisher and every picture tool. It needs
no tool at all:

```sh
uv run reel make videos/sample/brief.md
```

Its "video" is a placeholder. It proves the engine runs, nothing more.

To see a video's state at any time:

```sh
uv run reel status
```

To see one reel as a page (its scenes with their pictures and voice, the script, video, review and post), run `uv run reel detail <id>`. It writes `videos/<id>/detail.html` and opens it in the browser; it only reads the reel's files, costs nothing, and writes nothing but `detail.html`.

## 4. The painted page

The `painted` page makes pictures from descriptions. It needs two more apps, Ollama with the checker model, and one large file. Do each step,
then run `reel doctor` (step 4.5).

### 4.1 The painter: choose one

A page paints with Draw Things or with ComfyUI. The page's `settings.toml` says which, with two lines (decision 146):

```toml
[adapters.image_generator]
use = "comfyui"        # or "drawthings"

[adapters.picture_changer]
use = "comfyui"        # or "drawthings": chosen apart from the painter
```

- The `painted` page uses Draw Things: do 4.1a. It is the simpler install.
- The `coffee-bd` page uses ComfyUI: do 4.1b. It needs no Draw Things.
- ComfyUI paints a picture in about 131 s, Draw Things in about 76 s (896x1600, on the M6 with 16 GB). The owner liked the ComfyUI pictures better.
- Both stay in the engine. The other steps of this guide are the same for either.

### 4.1a Draw Things

1. Install Draw Things from the Mac App Store. It is free.
2. Open it and turn on its API server: protocol HTTP, port 7860.
3. In the app, download `flux_3_klein_i4x.ckpt` for the pictures, and select it.

**Trap: `reel doctor` cannot see the model.** It checks only that the server answers. A missing picture model
shows when the first picture is painted.

Draw Things must stay open for the whole build.

### 4.1b ComfyUI

The engine starts ComfyUI itself, on a port of its own and only for this Mac, and stops it when the pictures are done. Comfy Desktop
need not be open. It may be open, but on 16 GB close it for a long run, because it can hold memory of its own.

Tested with ComfyUI 0.48.0, torch 2.15.0 and the add-on at commit `6ea2651`.

1. Install Comfy Desktop (`/Applications/Comfy Desktop.app`) from comfy.org and open it once, so that it makes its folders. It puts ComfyUI in
   `~/ComfyUI-Installs/ComfyUI/ComfyUI` (with `main.py`, `.venv` and `custom_nodes/`) and its models in `~/ComfyUI-Shared/models`. These
   are the adapter's defaults. If yours are elsewhere, set the options `folder` and `models_folder`.
2. Install the add-on ComfyUI-GGUF, which reads the `.gguf` model, and its Python packages (`gguf`, `sentencepiece`, `protobuf`) into
   ComfyUI's own Python, with that Python:

   ```sh
   cd ~/ComfyUI-Installs/ComfyUI/ComfyUI
   git clone https://github.com/city96/ComfyUI-GGUF custom_nodes/ComfyUI-GGUF
   git -C custom_nodes/ComfyUI-GGUF checkout 6ea2651
   .venv/bin/python -m pip install -r custom_nodes/ComfyUI-GGUF/requirements.txt
   ```

3. Download the three model files into the folders below. None of them needs a login. `-C -` goes on where an
   interrupted download stopped, so run a line again if it stops:

   ```sh
   cd ~/ComfyUI-Shared/models
   curl -L --fail -C - -o diffusion_models/flux-3-image-klein-UD-Q4_K_XL.gguf https://huggingface.co/unsloth/flux-3-image-klein-GGUF/resolve/main/flux-3-image-klein-UD-Q4_K_XL.gguf
   curl -L --fail -C - -o text_encoders/qwen3vl_4b_fp8_scaled.safetensors https://huggingface.co/Comfy-Org/Qwen3-VL/resolve/main/text_encoders/qwen3vl_4b_fp8_scaled.safetensors
   curl -L --fail -C - -o vae/flux2-vae.safetensors https://huggingface.co/Comfy-Org/flux2-klein/resolve/main/split_files/vae/flux2-vae.safetensors
   shasum -a 256 diffusion_models/flux-3-image-klein-UD-Q4_K_XL.gguf text_encoders/qwen3vl_4b_fp8_scaled.safetensors vae/flux2-vae.safetensors
   ```

   The sums must be these:

   | Folder in `~/ComfyUI-Shared/models` | File | Size | From | SHA-256 |
   |---|---|---|---|---|
   | `diffusion_models/` | `flux-3-image-klein-UD-Q4_K_XL.gguf` | 3.9 GB | huggingface.co/unsloth/flux-3-image-klein-GGUF | `0a057e07550a5b2169e344d686171a7dd3c7d82c7d8d1d1605d8d881c16e9fa7` |
   | `text_encoders/` | `qwen3vl_4b_fp8_scaled.safetensors` | 5.2 GB | huggingface.co/Comfy-Org/Qwen3-VL | `54bd5144df0bbc25dd6ccadfcb826b521445a1b06ae5a42570bdd2974ca87094` |
   | `vae/` | `flux2-vae.safetensors` | 0.3 GB | huggingface.co/Comfy-Org/flux2-klein | `868fe7b343cc8f3a19dbcfcafbc3d5f888802be3f89bd81b65b3621a066ce8f3` |

4. Set `use = "comfyui"` for both ports, as in 4.1. `reel doctor` then checks ComfyUI's files: the program, the add-on and the three models.
   It names the first one that is missing, with its full path, and starts nothing.

Each round of pictures starts ComfyUI, which takes a moment, and loads the model. The engine stops ComfyUI before the checker
starts, because the two together may not fit in 16 GB (decision 145). A build that is killed from outside (`kill` or `kill -9`) can leave ComfyUI
running. Ctrl+C, closing the Terminal window, an error and a normal end stop it.

**Updates.** Comfy Desktop updates ComfyUI by itself when it is opened, and an update may break the add-on. If pictures fail after an update,
the way back is the two `use` lines set to `"drawthings"`, with `when_painter_changes = "keep"` left in.

**The model's licence.** The model has the same licence as the one in Draw Things. It allows selling the pictures below US$5 million
revenue a year. It asks for a review before publishing, and for saying that AI made them where the law requires it.

**Mistakes in pictures.** In a test of four pictures, a bee came out without wings. The picture checks and the owner's look at the first
reel will show if ComfyUI makes more of them.

**What "keep" does** (decision 147). Changing `use` or an option of `[adapters.image_generator]` or
`[adapters.picture_changer]` paints every finished picture again, unless the page has `[pictures] when_painter_changes = "keep"`.
Then finished pictures stay, at their old size too (the size is one of the painter's options), and only new or changed work uses the new
painter. **Trap:** records keep the name of the painter that made them, so once a page has changed its painter under "keep", the line must
stay. Taking it out, or setting "repaint", paints every picture of the earlier painter again. Going back to the earlier painter is only the
`use` line, with "keep" left in. To paint a scene again with the new painter, delete all its files, `pictures/scene-<n>-*` (a record knows only
its chosen option, so deleting one other file makes nothing again), or the whole `pictures/` folder, and run `reel make`.

### 4.2 Molmo (the picture checker)

Molmo runs in Ollama, which only this page needs:

```sh
brew install ollama
brew services start ollama
ollama pull molmo3
```

It loads for the checks and unloads itself, so there is nothing to open or close (decision 117).

### 4.2b Strata, only if you want it instead of Molmo

Set `use = "strata"` for the vision model in the page's `settings.toml` (the lines are there as a comment). Its model is about 10.5 GB on
disk and holds about 11 GB of memory, which is tight on a 16 GB Mac.

Strata is an open source model server that runs on the Mac (github.com/Niko1221/Strata).

1. Install the Strata app and open it.
2. In the app, load the model `inkling-2-mini-sq-10`.

`reel doctor` passes when Strata lists the model, loaded or not.

**Trap: run only one Strata.** A second server, started from the terminal with `strata launch`, holds another
11 GB of memory. That has crashed a build. If you started one, stop it:

```sh
/Applications/Strata.app/Contents/Resources/control/bin/strata launch --stop
```

**Memory.** Strata holds about 11 GB while its model is loaded. By default it keeps the model until the app
closes. On a 16 GB Mac, close other big apps. The build does not wait for Strata to let go. See decision 102.

If Strata or Draw Things fails for lack of memory, make Strata let go on its own:

1. In the Strata app, open Models, then Expert mode, then Expert settings. Set "Unload after idle seconds" to
   `120`. It is off by default.
2. In the page's `settings.toml`, set `release_wait_seconds = 180` in the Strata options.

The build then waits up to 3 minutes after the pictures are checked for Strata to unload. Strata loads the model
again on its next question, a few seconds slower. Do not look for this setting under "Settings", "Serving". It is
not there.

### 4.3 Claude Code (the art review)

The review sends two frame sheets, the new video's and the reference's, to Claude and scores the look.

1. Install Claude Code, so the `claude` command exists.
2. Run `claude` once and sign in.

Know two things. The sheets leave your Mac. The review uses your Claude usage. If you reach a usage limit, the
build waits for the reset time Claude names, within the limits of the profile's `[waiting]` table, and stops if
it would have to wait longer (decisions 36, 99).

**Trap: `reel doctor` only looks for the `claude` program.** It does not test the login, because a test review
would use up your usage. A missing login shows only when the review runs.

The review only advises. A video that scores "not ready" is still built, and the report says so.

### 4.4 The reference video

The review compares your video with one the owner approved. The file is large (81 MB), so it is not in git. Copy it
to this exact path:

```sh
mkdir -p profiles/painted/theme/reference
cp ~/Sites/coffee/assets/reference/painted-reference.mp4 profiles/painted/theme/reference/painted-reference.mp4
```

The `coffee-bd` page (the Bangla coffee page) has its own copy of the same file. Its painter is ComfyUI (step 4.1b); the
rest of its tools are the painted page's, so steps 4.2 and 4.3 cover them:

```sh
mkdir -p profiles/coffee-bd/theme/reference
cp ~/Sites/coffee/assets/reference/painted-reference.mp4 profiles/coffee-bd/theme/reference/coffee-reference.mp4
```

The `mkdir` lines are safe to repeat. If a file is missing, the review stops and the message names this path. That is after all the painting:
`reel check` and `reel doctor` do not look for it. No approved video yet? Any finished upright video whose look you like can stand there.

### 4.5 Check and build

```sh
uv run reel doctor videos/painted/brief.md
uv run reel make videos/painted/brief.md
```

For a page that paints with Draw Things (`painted`), open Draw Things before `make`. A page that paints with ComfyUI (`coffee-bd`) needs no
app open. Expect 15 minutes with Draw Things, and about 26 minutes of painting for 12 pictures with ComfyUI. The report lists
every picture that only nearly passed, with the question it missed, and every flag from the video check and the
review.

## 4b. The coffee-bd page: the Bangla voice (ElevenLabs)

The `coffee-bd` page speaks Bangla through ElevenLabs' web API (decisions 104, 107). The voice runs on
ElevenLabs' servers, so there is nothing to install, only a key.

**The page now uses one file per video** (decisions 122, 123), so `reel make` spends no ElevenLabs credits and needs no key:

1. When the brief passes `reel check`, run `uv run reel script videos/<id>/brief.md | pbcopy`. It prints nothing: the text is on the clipboard.
2. Paste it into the ElevenLabs website, pick the voice (Rahat) and Eleven v4, and generate once. This uses website credits.
3. Listen to it, then save the download as `videos/<id>/input/voice.mp3` and run `reel make`.

A fast take with short breaks is matched to the script's punctuation (decision 127). If the take still does not fit the lines, the run stops and names them: make a new take. A line changed after the take needs a new one too.
A file you delete in `voice/` is made again by the next `reel make` (cut from the take again), and a file swapped by hand is noticed too (decision 138). The free plan's sound may not be posted, from the website either.

**Paint first, take later** (decision 141). The pictures do not need the take, so paint them first and make the take when the effects have their places:

```sh
uv run reel make videos/<id>/brief.md --pictures-only
```

It paints the pictures and the changed pictures, saves the job and stops. It writes no voice, report or video, and it works without `input/voice.mp3`, without ffmpeg and without Claude: it asks only the painter, the picture checker, the renderer (for the text checks) and the notifier. Its last lines say where the pictures are, how many things there are to look at (`uv run reel status` shows the flags, `uv run reel check videos/<id>/brief.md` the warnings), and what comes next: the scenes whose effects need places (with the picture file to look at), the voice take if it is missing, and the `reel make` command. Then write the places into the brief, make the take, and run `uv run reel make videos/<id>/brief.md` once: it paints nothing again. Building twice, without `--pictures-only`, still works as before. On a page with paid pictures, `--pictures-only` spends money like `reel make` does.

**Several briefs in one night.** One brief is one run, so use a shell loop. `caffeinate -i` keeps the Mac awake while the loop runs. A brief that fails (a wrong brief, a stopped tool) does not stop the next one, because the loop does not look at the exit code; each run prints its own ending, so keep them in a file (in `videos/`, which git ignores):

```sh
caffeinate -i sh -c 'for brief in videos/coffee-41/brief.md videos/coffee-42/brief.md videos/coffee-43/brief.md; do
  echo "== $brief"; uv run reel make "$brief" --pictures-only; echo "exit code $?"
done' 2>&1 | tee videos/overnight.log
```

It can be started again safely: finished pictures are kept, so a brief that is done only says so and a stopped one carries on where it stopped.

**A draft without a take** (decision 143). While `input/voice.mp3` is missing, `reel make` prints a `WARNING` and speaks the lines with IndicF5, the local voice in `~/Sites/coffee/tts` (option `folder`). It is free and offline, and takes about half a minute to a minute a line. Save the real take later and run `reel make` again: it uses the file and paints nothing again. Do not post a draft: the voice's mood samples were cut from free-plan ElevenLabs sound. To stop the run instead, set `when_missing = "stop"` in `[voice_take]`. If `reel doctor` says the IndicF5 voice is not there, check `folder` and run `uv sync` in it.

**To let the ElevenLabs API speak instead,** switch its two tables on again in `profiles/coffee-bd/settings.toml`, remove the `indicf5` ones, and take the `[voice_take]` table out. The rest of this section is about that way:

1. Make an ElevenLabs account and create an API key. `coffee-bd` speaks with Liam for now, a built-in voice that the
   free plan's API accepts. Rahat, the owner's choice, needs a paid plan: then change `voice` in
   `profiles/coffee-bd/settings.toml` to `2jEx4hVYePE2ZcBrZfqj` (one line).
2. Put the key in the project's `.env` file, one line, with no quotes needed:

   ```
   ELEVENLABS_API_KEY=your-key-here
   ```

   `.env` is ignored by git and never printed or logged. Type the key yourself; an agent never writes it. An
   environment variable of the same name wins over the file.
3. Run `uv run reel doctor videos/<id>/brief.md`. It looks up the profile's voices, which costs no credits. It
   names a missing key, a key that is not accepted, and a voice that does not exist.

What to know:

- The models `eleven_v4` and `eleven_v3` speak Bangla; `eleven_multilingual_v2` refuses it. The coffee-bd profile uses
  `eleven_v4`. The free plan's API allows v4 with a built-in voice (checked 18 Dec 2026).
- The free plan's sound is non-commercial: a paid plan is needed before a reel is posted.
- The free plan's API refuses library voices, such as Rahat. `reel doctor` may say "ElevenLabs has no voice" for one
  (the voice id may be wrong, or, not verified, the voice may not be in the account's voices), or it may pass doctor
  and then `reel make` stops with "this voice needs a paid ElevenLabs plan", only after all the pictures are painted
  and checked, because the voice station runs after them. Liam (`TX3LPaxmHKxFdv7VOQHJ`) is built in, so he avoids this.
- ElevenLabs says all built-in voices, Liam and George among them, expire on 31 December 2026 and are replaced by
  "Infinity" voices in the Voice Library, which the free plan's API does not give. After that date the free plan may
  have no ready-made voice for this build.
- Every spoken line costs credits. `reel make` respeaks only the lines whose text or voice options changed.
- The tests never call ElevenLabs. The real tests that spend credits need `--real --paid` (section 5).

## 4c. The openai-demo page: pictures from OpenAI

The `openai-demo` page (`profiles/openai-demo`, brief `videos/openai-demo/brief.md`) is the proof that a new picture
provider needs no change in the engine (decision 113). It is a small cold brew coffee video of 3 scenes. Its pictures are
drawn by OpenAI's Image API (`gpt-image-2.6-flare`, 1088 x 1920, medium quality). Its voice is phonon, so set that up
first (section 2). It needs no Draw Things, Strata or Claude Code.

1. Make an OpenAI API account, add credit, and create an API key.
2. Put the key in the project's `.env` file, one line:

   ```
   OPENAI_API_KEY=your-key-here
   ```

   `.env` is ignored by git and never printed or logged. Type the key yourself; an agent never writes it. An
   environment variable of the same name wins over the file.
3. Run `uv run reel doctor videos/openai-demo/brief.md`. It looks up the model, which costs nothing. It names a missing
   key, a key that is not accepted, and a model your account cannot use.
4. Run `uv run reel check videos/openai-demo/brief.md` (free, nothing is called), then `uv run reel make videos/openai-demo/brief.md`.

What it costs (read on 19 Dec 2026 from OpenAI's [pricing page](https://developers.openai.com/api/docs/pricing.md#image-generation)
and [image guide](https://developers.openai.com/api/docs/guides/image-generation.md#calculating-costs)):

- `gpt-image-2.6-flare` costs $30 for 1 million image output tokens, and $5 for 1 million text input tokens.
- The price of one 1088 x 1920 picture at medium quality is **not confirmed**: OpenAI prints no token count for Flare at any
  size or quality (looked again on 19 Dec 2026): the image guide has only an interactive calculator. Your usage page in the OpenAI account shows what a picture cost. Every 10,000 tokens cost $0.30.
- A build asks for 3 pictures (`options = 1`, one for each scene). A scene's backup is asked only when OpenAI gives no
  picture for the first: the prompt is blocked, or the answer has no usable PNG. A check never asks for it, as the fake
  vision model passes every picture. So the price is 3 times, at most 6 times, the price of one picture, per run. A
  painted picture is kept at once with a small note beside it (README 114), so a rerun after a stop asks only for the
  missing pictures. What is paid again: a picture that timed out or came
  unusable. A saved picture is kept only while its description, the picture style and every option under
  `[adapters.image_generator]` stay the same: changing any option, even `timeout_seconds`, paints and pays for all of them again. To get a
  new painting of the same description, delete its picture file.

What to know:

- The profile has `retries = 0`: a picture that timed out may already be billed, so asking again is your choice, not
  the manager's. Saved pictures are not asked again while nothing they were made from changed (README 114), so a rerun by hand pays only for the
  picture that timed out or came unusable and for those not yet painted. A
  rate limit or server error is still tried again inside the adapter (`tries`), and a try that works is billed once.
- The vision model, motion generator and art reviewer are fakes here. The fake vision model passes every picture, so
  nobody checks them: look at every picture in `videos/openai-demo/pictures/` and the look sheet yourself.
- The page has its own small reference video (7 KB), tracked in git like the demo's.
- The tests never call OpenAI: they use a played server on this machine. The real tests that spend money are marked
  `real` and `paid`: `uv run pytest --real --paid -k openai --no-cov` makes two small pictures (the smallest size, low
  quality, one for each paid OpenAI test). Run it only when you decide to.

## 4d. Exporting to YouTube and Facebook (optional)

`reel export` puts a finished reel on YouTube, Facebook or both, as a draft or scheduled for a time (decision 150). It is never public at once. A draft stays private until you post it yourself in YouTube Studio or Meta Business Suite. A reel scheduled with `--at` goes public by itself at its time; before then you can change or delete it in YouTube Studio or Meta Business Suite. There are two one-time steps first: make the account's keys and log in with `reel connect`. `reel insights` (step 21, decision 153) shows how the exported reels do; it needs the same logins, with a few more permissions (below). You do this yourself, in your own browser. An agent never runs `reel connect` and asks you before every `reel export`.

**What is not checked by us.** The menus of Google Cloud Console and of Meta's developer dashboard change often, and nobody on this project has clicked through them for this guide. The steps below name what you must reach and what to copy, not the exact menu names. Where a name is given, read it as "at the time of writing, not checked by us". Where the guide says "not proven", gate 20 or gate 21 (the owner's own tries with real accounts) tests it.

The page needs an `[export]` part in its `settings.toml`. coffee-bd has one; an id that is still empty is pasted in below.

### YouTube

1. Sign in to Google Cloud Console with the Google account that runs the YouTube channel.
2. Make a **new project**. If Google offers "Personal" mode for it, choose that: Google says it needs no verification and its logins do not end after 7 days (not proven here: gate 20 looks again after 8 days). Google says the choice is permanent (quoted from Google in "The login that ends every 7 days" below). If Personal mode is not offered, use an External project. While an External project is in "Testing", a login ends after 7 days, and you must run `reel connect --youtube` again then; add your own Google account as a test user (Audience, then Test users), or Google blocks the login. On 28 Dec 2026 Personal mode was not offered to the owner, so coffee-bd uses External in Testing. What to do about the 7 days is in "The login that ends every 7 days" below.
3. Switch on two APIs for the project: the **YouTube Data API v3** and the **YouTube Analytics API** (at the time of writing: APIs and services, then Library; search each by name and press Enable). The second one gives `reel insights` the average watch time, the shares and the new followers. Without it `reel insights` says the YouTube Analytics API is not switched on.
4. Set up the **OAuth consent screen**: a name for the app and your email. Add the three scopes `https://www.googleapis.com/auth/youtube.upload`, `https://www.googleapis.com/auth/youtube.readonly` and `https://www.googleapis.com/auth/yt-analytics.readonly` (the second reads the channel's name and id and the video counts, the third reads the reports). If you made the consent screen for step 20, open it again and add the third one.
5. Make an **OAuth client** of the type **Desktop app** (at the time of writing: Credentials, then Create credentials). Copy its client id and client secret at once: Google shows the whole secret only when the client is made.
6. Type them into the project's `.env`, one line each (an agent never writes them):

   ```
   YOUTUBE_CLIENT_ID=your-client-id
   YOUTUBE_CLIENT_SECRET=your-client-secret
   ```

7. Run `uv run reel connect --youtube`. Your browser opens Google's page. Choose the account and allow all three things it asks: tick every box on Google's page. If one is left unticked the command stops, saves nothing and says which permission is missing (`Google did not grant every permission (missing: ...)`): run `reel connect --youtube` again and tick all three. Google may warn that the app is not verified; it is your own app (not checked by us what the warning says). Then close the tab. The terminal waits up to 5 minutes. When it works it prints:

   ```text
   Logged in to the YouTube channel '<name>' (id <id>). Paste the id into the page's settings.toml as youtube_channel_id.
   ```

8. Paste the id into `profiles/coffee-bd/settings.toml`, in `[export]`: `youtube_channel_id = "<id>"`.
9. Verify the channel once at youtube.com/verify. YouTube takes our thumbnails only from a verified channel; without it the video still arrives, and the message says the thumbnail was not set.
10. For `reel sync` (step 25, decision 156), also paste the playlist id into `[export]`: `youtube_playlist_id = "<id>"`. Open the playlist that holds your reels on YouTube; the id is the part of its link after `list=` (a link like `youtube.com/playlist?list=PLxxxx...` gives `PLxxxx...`). Playlist ids are usually longer than 13 characters: copy all of it. Without it `reel sync` names what to add and reads no YouTube list.

The command saved `YOUTUBE_REFRESH_TOKEN` into `.env`, kept every other line, and made the file readable by you only. Only the engine's wiring reads or writes `.env`. No message ever shows a key.

**An older login.** A login made before step 21 has only two permissions. It still exports. `reel insights` then says ``the YouTube login is from before `reel insights` ``, and you run `reel connect --youtube` again, with the Analytics API on and all three boxes ticked.

### The login that ends every 7 days (YouTube)

Read this when `reel insights` or `reel export` says `the YouTube login has ended` about once a week. What follows comes from Google's own pages, read on 30 Dec 2026. The menu names are, as above, not checked by us.

**Why it ends.** Google says (https://developers.google.com/identity/protocols/oauth2, "Refresh token expiration"): "A Google Cloud Platform project with an OAuth consent screen configured for an external user type and a publishing status of "Testing" is issued a refresh token expiring in 7 days, unless the only OAuth scopes requested are a subset of name, email address, and user profile". Our scopes are not in that exception. The consent-screen page says the same for test users: "Authorizations by a test user will expire seven days from the time of consent." (https://support.google.com/cloud/answer/15549945). On 28 Dec Personal mode was not offered to the owner (gate 20), so the owner's project is External (Personal mode was not offered on 28 Dec, gate 20), in Testing, and its login ends every 7 days; a login that ends after 7 days confirms it. Two other limits, from https://developers.google.com/identity/protocols/oauth2: a login also ends when it was not used for six months, and one Google account may hold at most 100 logins per OAuth client.

**The official way out for one person: a Personal mode project.** Google: "If you are the only user of your app, you can create your project and OAuth client in Personal mode." Such apps "are restricted exclusively to the creator's Google Account, do not require verification, and do not display the "unverified app" warning screen" (https://support.google.com/cloud/answer/13464323), and "are not subject to the OAuth user cap or 7-day test user token expiration" (https://support.google.com/cloud/answer/15549945). Google says Personal mode is a one-time choice when the project is made: "once configured in Personal mode, a project cannot be shared with other users or converted to an External or Internal app." Google offers it only when a project is made, so the project you have cannot be switched. It means a new project:

1. Open the setup address https://console.cloud.google.com/auth/overview/personal while signed in with the Google account that runs the channel, and make a **new project** in Personal mode. If Google still does not offer Personal mode, stay with the old project and run `reel connect --youtube` each week.
2. In the new project switch on the **YouTube Data API v3** and the **YouTube Analytics API**, and set up the consent screen with the three scopes, exactly as in the steps above (3 and 4).
3. Make a new **OAuth client** of the type **Desktop app** (step 5) and put its two values into `.env`, in place of the old two: `YOUTUBE_CLIENT_ID` and `YOUTUBE_CLIENT_SECRET`. The old client's login does not work with them.
4. Run `uv run reel connect --youtube` again (step 7). It prints the channel id: it is the same channel, so the `youtube_channel_id` in `[export]` stays as it is.

Another Google account cannot use a Personal mode project: Google answers `client_user_mismatch`.

**Publishing the External app without verification is not recommended.** In the Cloud Console the project can be moved from Testing to "In production" with the Publish app button. Google says the project "may be subject to verification" then, that "Apps that request access to scopes categorized as sensitive or restricted must complete Google's OAuth app verification before being granted access" (https://support.google.com/cloud/answer/13463073), that an unverified app shows an "Unverified apps" warning and holds a user cap of 100 new users that "cannot be reset or changed" (https://support.google.com/cloud/answer/15549945). The 7-day rule is written only for Testing, but no page says in so many words that a published, unverified app keeps its login longer. The YouTube scopes are not on Google's list of restricted scopes (https://support.google.com/cloud/answer/13464325); whether they count as sensitive is not stated there, and the Cloud Console shows the category of each scope. So this way risks a verification, and Google does not promise what we want from it.

**The "Internal" user type** needs a Google Workspace or Cloud Identity organisation and only lets its members in (https://support.google.com/cloud/answer/15549945). It is not for a personal channel.

**Not proven (the owner tests it, at gate 21 or after):** that a Personal mode login still works after 8 days (also open from step 20); whether a published, unverified External app keeps its login past 7 days; and whether the YouTube scopes count as sensitive. Recommended: if the login ends after 7 days, make the Personal mode project above, and check it after 8 days.

### Facebook

1. You need a Facebook Page that you manage.
2. Make an app at developers.facebook.com, of the kind that lets you log in with Facebook and manage Pages (at the time of writing, not checked by us: My Apps, then Create app). Meta says an app used only by people with a role on it needs no App Review or business verification. Not proven: what an app in Development mode may show to the public. Probably it must be switched to Live mode, and Meta then asks for a public privacy policy page. Gate 20 finds out.
3. Open the app's basic settings (at the time of writing: App settings, then Basic). Copy the **App ID** and the **App secret** (the secret is hidden until you show it). Type them into `.env`:

   ```
   FACEBOOK_APP_ID=your-app-id
   FACEBOOK_APP_SECRET=your-app-secret
   ```

4. Open Meta's **Graph API Explorer** (developers.facebook.com/tools/explorer). Choose your app. Ask for a user token with these six permissions: `pages_show_list`, `pages_read_engagement`, `pages_manage_posts`, `read_insights`, `pages_read_user_content` and `pages_manage_engagement` (the first three are for `reel export`, `read_insights` and `pages_manage_engagement` for `reel insights` and `reel sync`; add each under Permissions in the Explorer, then press Generate Access Token). `pages_read_user_content` is there because Meta's [permissions page](https://developers.facebook.com/docs/permissions) says `pages_manage_engagement` depends on it, and Meta's page for a reel's cover picture (the thumbnail) lists it too. `reel connect` checks the other five and not this one. **The login box says "Invalid Scopes"** and names a permission: most likely your app does not have it yet. Add it to the app in the app dashboard (Use cases, open the use case, Add) and generate the token again; do not leave it out (the owner's login worked this way on 2 Jan 2027). Generate the token, say yes to the login box (and choose your Page there), and copy the token. It is short-lived, so go on at once.
5. Run `uv run reel connect --facebook`. It asks `Paste the user token from Graph API Explorer (it is not shown): `. Paste it and press Enter; nothing appears on the screen. The command swaps it for a long one, checks five of the six permissions (not `pages_read_user_content`) and finds your Pages. With one Page it takes it. With several it asks `Number of the Page to use: ` after a list. Then it prints:

   ```text
   Logged in to the Facebook Page '<name>' (id <id>). Paste the id into the page's settings.toml as facebook_page_id.
   ```

6. Paste the id into `[export]` as `facebook_page_id = "<id>"`.

The command saved `FACEBOOK_PAGE_TOKEN` into `.env` the same careful way. A Page token made like this has no expiry date, but it can be cancelled: then run `reel connect --facebook` again. A permission not used for 90 days must be granted again (Meta's rule, not tested by us).

**An older login.** A Page token made before step 21 has only the first three permissions. It still exports. `reel insights` then says ``the Facebook login is from before `reel insights` ``, and `reel sync` needs `read_insights` too. Do steps 4 and 5 again with all six permissions before the first `reel sync`. If one of the five it checks is left out, `reel connect --facebook` stops, saves nothing and names it: `the token lacks the permission ...`.

### Exporting a reel

The reel must be finished (`reel make`), with a `videos/<id>/post.toml` written by the studio (its format is in `docs/brief-format.md`). On a page with a `[voice_take]` (coffee-bd) it must also have been made from the recorded voice take: a reel spoken by the draft voice is refused, because it must never be posted.

```sh
uv run reel export <id> --youtube --facebook                      # a draft in both places
uv run reel export <id> --youtube --at "2027-01-05 19:00"         # scheduled, this Mac's time
```

`<id>` is the folder's name under `videos/`. It sends the build the last run made (`output/<id>-<n>.mp4`).

- **Draft.** YouTube gets a private video, which you see in YouTube Studio. Facebook gets a draft reel. Not proven: where a Facebook draft is shown in Meta Business Suite.
- **Scheduled.** `--at` takes `YYYY-MM-DD HH:MM` in this Mac's time. It must be at least 15 minutes ahead and, for Facebook, at most 29 days (the platforms' rules). YouTube keeps the video private until that time and then publishes it.
- **The thumbnail (both places).** It is the picture of the first scene, filling the page's frame, with the reel's number on it, like `#6`: the digits at the start of the video folder's name (`06-third-cup-blessing` is `#6`; a folder without such digits gets no number). It is saved as `videos/<id>/output/<id>-thumbnail.png`, made again at each export, and the painted picture and the video are never changed. The page's `[thumbnail_number]` in `settings.toml` sets the size of the number and its space from the right and top edges (a page without it sends the plain picture). To use another picture, save it as `videos/<id>/input/thumbnail.png` (upright, 9:16): it is sent exactly as it is, with no number. YouTube takes the thumbnail only after it has processed the video, so the command waits for that, usually a short time and at most 10 minutes; Facebook gets it as the reel's cover as soon as the video is processed. If you stop the command while it waits, the video is already there and recorded: set the thumbnail by hand in YouTube Studio or Meta Business Suite. Not proven (gate 22): that Facebook takes a cover on a draft or scheduled reel and shows it.
- **The language (YouTube).** The voice, title and description are marked with the page's `language` from `settings.toml` (`bn` for coffee-bd).
- **The browser.** At the end each link opens in a tab of your default browser.
- **Checked first.** Everything is checked before anything is sent, and every problem is named at once (the exit code is 2 and nothing was sent). It also asks each place who is logged in and refuses a login for another channel or Page.
- **Each place alone.** With both flags, one failing does not stop the other. The exit code is 0 when all arrived, 1 when all arrived but a thumbnail was not set, 3 when one did not arrive.
- **The end message.** One line per place with its link, for example `youtube: a draft: https://studio.youtube.com/video/<id>/edit` or `facebook: scheduled for 2027-01-05 19:00: https://www.facebook.com/reel/<id>`. Then the "Before posting" reminders of `post.toml` and the first comment, which you paste and pin by hand (the engine does not post comments).
- **`exports.json`** in the video's folder records each success: place, build, time, draft or the time, the video's own id on the place (`video_id`, which `reel insights` asks about) and the link. The same build is not sent to the same place twice: add `--again` to do it anyway, for example to send a draft again after you deleted it. An `exports.json` that cannot be read stops the export, also with `--again`: fix or remove the file after looking at it.

Not proven (gate 20): Facebook asks for stereo sound and ours is mono; how YouTube counts the characters of a Bangla title (we count code points, as Python does); that the AI label fields `is_ai_generated` (Facebook) and `containsSyntheticMedia` (YouTube) show up as their documents say; and that Facebook's status answers behave as we read them (a finished upload leaves `not_started` in `publishing_phase`; `processing_phase` ends in `complete` or `completed`, or names an error). Look at each draft and its AI label by hand the first time.

### Seeing how the reels do

```sh
uv run reel insights          # every reel you exported
uv run reel insights <id>     # one reel (the folder's name under videos/)
```

It runs in the project folder, only reads, and costs nothing: no video is sent and no money is spent. It asks only about the videos recorded in `exports.json`, sent by `reel export` or found by `reel sync`, so a video made by something else never shows up. It needs the logins of `reel connect`, with the new permissions (4d above). With nothing exported yet it says `Nothing was exported yet: there is nothing to read.` and exits 0.

An example (made-up numbers):

```text
reel                    place     state   views  avg watch (s)  of reel  likes  comments  shares  new followers
13-cherry-to-bean       youtube   public  1204   18.4           61%      35     4         9       6
14-dark-roast-caffeine  youtube   draft   0      -              -        0      0         -       -
06-third-cup-blessing   facebook  public  2310   27.9           108%     52     7         11      14
```

- **One row per place.** The same reel sent to both places gets two rows and there is no total, because YouTube and Facebook count views differently. A reel sent twice (`--again`) has a row for each of its videos.
- **`-` means the place does not give that number.** It never means 0. The cause is a number the place does not send, or a reel YouTube's report does not have yet. What a draft shows is not proven (gate 21): a real zero shows as `0`.
- **"of reel"** is the average watch time divided by the length of the reel's recorded build. It can pass 100%, because a viewer who watches again counts again. It is `-` when the build file is gone.
- **State:** `draft`, `scheduled`, `public` or `deleted` (a video you removed in YouTube Studio or Meta Business Suite).
- **The newest days are missing from YouTube's report for a while.** YouTube ends the report at the last day for which every number is ready, so the average watch time, the shares and the new followers of a very new reel may show `-`. The views, likes and comments come from the current counts.
- **`insights.json`** in the video's folder keeps what was read: one entry per place, video and day. A second run on the same day replaces that day's entry. If YouTube says a video is deleted, its kept YouTube numbers are removed (YouTube's rules allow keeping them only while the video is checked); a failed run removes nothing. An `insights.json` that cannot be read stops the command: look at it and fix it, it is never written over.
- **Each place alone.** If one place fails, the other one's rows are still shown, and the failure is told after them. The exit code is 0 when everything was read (also when nothing was exported), 2 when something you asked for is wrong (nothing is asked then), and 3 when a place failed.
- **An older login.** A login from before step 21 still exports, but `reel insights` says the login is from before `reel insights`: run `reel connect --youtube` or `reel connect --facebook` again.

Not proven (gate 21): what each place answers for a draft; that every Facebook number still answers (Meta changed its numbers in 2026); and how YouTube's two refusals look (a login without the permission, and the Analytics API not switched on).

### Seeing every reel, and sending the next one (step 25)

```sh
uv run reel sync                                   # read YouTube and Facebook, match, save the cache
uv run reel list                                   # every reel by number, its status, date and numbers, and the next reel
uv run reel list --sync                            # the same, after a sync
uv run reel export next --youtube --facebook --show   # which reel is next and what would be sent; nothing is sent
uv run reel export next --youtube --facebook [--at "2027-01-05 19:00"]   # send that one reel
```

`reel sync` and `reel list` only read and cost nothing. `reel sync`, `reel list --sync` and `reel export next` need the logins of `reel connect` like `reel insights`, and the playlist id above; plain `reel list` needs no login. `reel sync` matches each video on the channel to a reel: by the id in `exports.json`, else by its exact title (YouTube) or text (Facebook) from `post.toml`. A video that fits no reel or two is named, and nothing changes. What it finds is kept in `exports.json` (a found record) and in the cache `videos/channels.json`, which you may delete: `reel sync` makes it again. `reel list` needs no internet; it says how old each place's part is. `reel export next` syncs first, sends one reel only, and stops when the next reel is not ready, naming the first ready one. The details are in README decision 156.

**Seen on the first real sync (2 Jan 2027):** all 14 videos of the playlist matched their reels, and 6 of the 7 reels of the Facebook Page (a Facebook text comes back as posted). A reel sent to Facebook as a draft keeps its id after it is published (#6), but its date in the list is the moment of the upload, not the moment it went public: Facebook's `created_time` of #6 is a minute before our record of the sent draft.

Not proven (gate 25): whether Facebook's list holds drafts and scheduled reels, its paging on a Page with many reels, and what the playlist shows for a private or scheduled video.

Nothing here goes public before the paid ElevenLabs plan, so before then schedule only a test, far ahead (up to 28 days for Facebook), and delete it in YouTube Studio and Meta Business Suite before its time: a scheduled reel goes public by itself.

## 5. Running the real tests

`make check` skips every test that calls a real tool. Run them on purpose:

```sh
uv run pytest --real -m real --no-cov
```

This (and `make test-real`) spends nothing: the tests that spend ElevenLabs credits or OpenAI money are marked `paid` and are
skipped unless you also pass `--paid`. Run `uv run pytest --real --paid -k elevenlabs --no-cov` only when you
decide to; it speaks 2 one-word lines.

Each tool needs to be in place for its tests: the voice folder of step 2 (the tests start the program themselves), ffmpeg, Draw Things (for the painted page) or the ComfyUI install of step 4.1b (its tests start the program themselves) and the checker (Molmo in Ollama) for the painted ones,
and `claude` for the review (that test uses your usage). The paid tests need their key in `.env` (`ELEVENLABS_API_KEY` or `OPENAI_API_KEY`). A test of a tool that is down fails.

To run the tests of some tools only, pick them by name (this also takes their contract tests in `tests/contracts/`):

```sh
uv run pytest --real -m real --no-cov -k "ffmpeg or mlx"
```

Each painter has its own real tests, so run those of the painter you use: `-k drawthings` needs Draw Things open, `-k comfyui` needs the
install of step 4.1b and no app open (the tests start the program themselves).

The two end to end tests, `tests/test_demo_real.py` and `tests/test_painted_real.py`, make a whole video in a
temporary folder. The painted one takes about as long as a real build.

## 6. Where files are written

Everything made for a video goes in its own folder, `videos/<id>/`. The engine reads `shared/` and the page's
`theme/` and never writes there.

| Path in `videos/<id>/` | What | Safe to delete? |
|---|---|---|
| `brief.md`, `input/` | what you wrote or supplied (the voice take, pictures, your own `thumbnail.png`) | No. These are the only files that are yours |
| `output/` | the finished videos, `<id>-1.mp4`, `<id>-2.mp4`, `<id>-thumbnail.png` (the thumbnail with the reel's number, made again by each export), their sheets (`-look.png`, `-check.png`, `-review-sheet.png`) and the review's answers (`-review.txt`, `-review.json`) | Yes. A build never overwrites one, so old ones pile up. Delete by hand |
| `post.toml` | the text that goes with the reel on YouTube and Facebook (decisions 150, 153; format in `docs/brief-format.md`) | No. The studio writes it; `reel export` reads it |
| `exports.json` | where each build was sent, or where `reel sync` found the reel, with the video's id and the link | Only after you looked: without it `reel export` sends the same build again, and `reel insights` knows no reel |
| `insights.json` | the numbers `reel insights` read, one entry per place, video and day (decision 153) | Only after you looked: it is the only record of the numbers of earlier days |
| `detail.html` | the reel as one page, made by `uv run reel detail <id>` (decision 155) | Yes: `reel detail` writes it again |
| `report.md` | what was done and what to look at | Yes |
| `preview.png` | a sheet of stills before the render | Yes |
| `pictures/`, `voice/` | every painted option, the voice | Yes. A deleted file is made again by the next `reel make`: a picture is painted again, a voice line is cut again from the take (or spoken again, which costs money when the voice is a paid API). Making them costs minutes |
| `clips/` | the motion frames; no page makes any today (decision 125) | No. The next `reel make` does not notice a missing clip, and stops |
| `work/` | temporary frames and mixes, up to 8 GB for one reel | Yes, with `reel clean` (below) |
| `job.json` | what each result was made from, so a rerun redoes only what changed | Yes, but then the next run cannot tell what is up to date |
| `error.log` | the trace of an unexpected error | Yes |

One more file sits beside the video folders, not in one: `videos/channels.json`, the cache of what YouTube and Facebook said at the last `reel sync` (decision 156). It is safe to delete: `reel sync` makes it again.

To free the space of finished videos:

```sh
uv run reel clean            # only shows what can go, and why the rest is kept
uv run reel clean --delete   # deletes the work/ folders it showed
```

It touches only `work/`, and only when `job.json` says the video is finished, its mp4 is there, and its last run was
before today and at least 12 hours ago.

To start a video over, delete everything except `brief.md` and `input/`.

The reference video is ignored by git on purpose, so a fresh clone does not have it. Copy it in again (step 4.4).

To make your own video, copy only the brief and its pictures. Copying the rest of `videos/demo` would make the
next `reel make` resume the finished build:

```sh
mkdir -p videos/mine && cp -R videos/demo/brief.md videos/demo/input videos/mine/
```

Then edit `brief.md` and set its `id`.

## 7. Troubleshooting

Run `uv run reel doctor <brief>` first. It names the tool and the fix for most of these.

Messages of `reel connect`, `reel export` and `reel insights` are quoted from their start. `...` stands for a part that changes, and most real messages end with a hint in brackets that says what to do.

| Symptom | Cause | Fix |
|---|---|---|
| `reel doctor` says Pillow cannot shape text, mentions fribidi | The fribidi link is missing | Step 2: `brew install fribidi`, then the `sudo ln` line |
| The Bangla test fails in `make check` | The same | The same |
| `ffmpeg is not installed` | ffmpeg is not on the PATH | `brew install ffmpeg` |
| `Ollama is not running` | The service is stopped (only Molmo needs it) | `brew services start ollama` |
| The voice says its Python is missing: `<folder>/.venv/bin/python` | The mlx-audio install of step 2 was not done, or `folder` points elsewhere | Run the `uv venv` and `uv pip install` lines of step 2, or fix `folder` |
| The voice says `the model's weights is missing` (or `the model's config.json is missing`) | The model is not in `<folder>/models/<model>/` | Run the `hf download` line of step 2, or fix `model` (the name of a folder in `models/`) |
| The voice says `config.json cannot be read` | The model's `config.json` is damaged or not JSON | Run the `hf download` line of step 2 again, or fix `model` |
| The voice says `has no voice named '...'; its voices are: ...` | `voice` or `mood_voices` names a voice the model does not have | Pick one from the list, or add the voice (step 2, "Another voice") |
| The voice says the model has no voice files | `models/phonon-31m-en/voices/` is empty | Run the `curl` line of step 2 |
| `Failed to load model` | The folder in `model` is not a model mlx-audio can read | Check the folder has `config.json` and `model.safetensors` in mlx format |
| `mlx-audio refused the line (voice ..., model ...)` | The voice, the model or the text is not accepted | Read the words after it: they come from the server's answer or its log. Fix `voice` or `model` |
| `mlx-audio stopped twice while speaking a line` | The voice program crashed twice (a temporary error: the manager decides) | Read the reason in the message, then run `reel make` again. If it keeps happening, run the first two lines of step 2 again |
| `mlx-audio cannot be started from ...`, `mlx-audio ended before it answered`, or `mlx-audio did not answer in 60 seconds` | The Python in `.venv` or a library no longer works, or the start is slow | Read the log lines in the message. Run the first two lines of step 2 again |
| `ELEVENLABS_API_KEY is not set` | The key is not in `.env` | Step 4b: put `ELEVENLABS_API_KEY=...` in the project's `.env` |
| `ElevenLabs does not accept the key` | The key in `.env` is wrong or revoked | Make a new key and put it in `.env` |
| `this voice needs a paid ElevenLabs plan` | The free plan's API refuses library voices | On a free plan use a built-in voice (coffee-bd uses Liam); Rahat needs a paid plan, then set `voice` to `2jEx4hVYePE2ZcBrZfqj` in `settings.toml` |
| `ElevenLabs has no voice '...'` | The profile names a voice id the account cannot find | Fix `voice` or `mood_voices` in the profile's `settings.toml` |
| `Not enough free disk space, nothing was drawn` | The frames of one reel take 7.6 to 8.8 GB and the disk has less free | Run `uv run reel clean` to see what can be freed, then `uv run reel clean --delete` (it frees the `work/` folders of finished videos whose last run was before today). The free space in the message leaves out what macOS can purge, so the Finder may show more. Run `reel make` again: the pictures and the voice are kept, so it is quick |
| `OPENAI_API_KEY is not set` | The key is not in `.env` | Step 4c: put `OPENAI_API_KEY=...` in the project's `.env` |
| `OpenAI does not accept the key` | The key in `.env` is wrong or revoked | Make a new key and put it in `.env` |
| `ELEVENLABS_API_KEY has a character a key never has` | A space, a line break or a curly quote was pasted with the key | Type the key again in `.env` |
| `OPENAI_API_KEY has a character a key never has` | A space, a line break or a curly quote was pasted with the key | Type the key again in `.env` |
| `OpenAI refused the request: ...` and `the OpenAI credit or spend limit is used up` | The account has no credit left, or a spend limit is reached | Add credit or raise the limit in the OpenAI billing settings |
| `OpenAI refused access (status 403)` | The key's project or organisation, or the region, is not allowed | Check them in the OpenAI settings |
| `OpenAI has no model '...'` | The account cannot use the model in `model` | Pick an image model your account can use and put it in `settings.toml` |
| `OpenAI cannot be reached at ...` | No internet, or the `url` option is wrong | Check the internet connection and the `url` |
| `OpenAI is busy (status ...)` | A rate limit or server error that lasted through every try | The run stops (retries is 0 on openai-demo: that picture may be billed). Wait, then run again; the saved pictures are kept and only the missing ones are paid |
| `OpenAI did not answer in ... seconds` or `dropped the connection` | A slow answer. The picture may already be billed | The run stops. Check your usage in OpenAI before you run again; a rerun pays again for that one picture, not for the saved ones |
| The report says `option 1 could not be painted` (the run still ends, exit 1) | OpenAI blocked that description, or sent no usable PNG; the backup was used | Change that scene's `Picture` to something OpenAI accepts, then run again |
| `the image generator made nothing in any of the 2 options tried` (the run stops, exit 3, no report) | OpenAI blocked or gave nothing for the main description and the backup | Change that scene's `Picture` and `Backup`. The other scenes' pictures are kept, so a rerun pays only for the pictures not yet saved |
| `option 'width' ...` or `option 'quality' ...` | The size or quality is not one OpenAI takes | Fix the image generator options: sides multiples of 16, at most 3840, ratio at most 3:1, 655,360 to 8,294,400 pixels |
| `ComfyUI is not ready: ... is missing: <path>` | Comfy Desktop, the add-on or a model file is not in place, or the `folder` or `models_folder` option points elsewhere | Step 4.1b: install what the message names, or fix the option |
| `ComfyUI ended before it answered`, with the last lines of its log | ComfyUI or its Python no longer starts, for example after an app update | Read the log lines in the message. Reinstall or repair Comfy Desktop, or go back to Draw Things (both `use` lines, "keep" left in) until it starts |
| `ComfyUI refused the workflow: ...` | An option is wrong (the model, the sampler or the scheduler), or, when the words name `UnetLoaderGGUF` ("Node ... not found"), the add-on ComfyUI-GGUF did not load | A wrong option: check the options in the profile. The add-on: run the `pip install -r` line of step 4.1b again. If an app update broke it, go back to Draw Things (both `use` lines, "keep" left in). Tested with ComfyUI 0.48.0 and the add-on at `6ea2651` |
| `Draw Things does not answer at http://127.0.0.1:7860` | The app is closed or its API server is off | Open it and turn on the API server: HTTP, port 7860 |
| The first picture fails with Draw Things, `reel doctor` was green | The picture model is not downloaded or selected | In Draw Things, download and select `flux_3_klein_i4x.ckpt` |
| The picture size is refused | Draw Things needs sides in multiples of 64, from 128 to 8192; ComfyUI in multiples of 16, from 256 to 4096 | Set `width` and `height` of the image generator in the profile to such a size (default 896 by 1600) |
| `the model 'molmo3' is not installed in Ollama` | The checker was not downloaded | `ollama pull molmo3` |
| `Strata does not answer` | The app is closed | Open Strata and load `inkling-2-mini-sq-10` |
| `Strata does not list the model` | The model is not in the app | In Strata, get `inkling-2-mini-sq-10` and load it |
| Strata, Draw Things or ComfyUI crashes or runs out of memory | Memory: Strata keeps 11 GB | Close other big apps. For a run with ComfyUI, close Comfy Desktop and Draw Things. Check that only one Strata runs (step 4.2b). Then set the idle unload and `release_wait_seconds` as in step 4.2b, or use Molmo |
| Many good pictures fail one question | The question is vague or asks for what a painting cannot show | Rewrite it in `prompts/picture-check.md` or the brief's `Must show` ([prompts.md](prompts.md)) |
| The report says "no answer" from the checker | The checker gave no readable reply | Look at Ollama (or Strata). The pictures are kept and flagged, not failed |
| `claude is not installed` | Claude Code is missing | Install it, run `claude` once and sign in |
| The build waits for a long time at the review | Your Claude usage limit is reached | Wait. The manager waits until the reset time the message names |
| The review stops and names `profiles/painted/theme/reference/painted-reference.mp4` | The reference video is not copied in | Step 4.4 |
| The report says "no review" | Claude's answer could not be read twice | The build is fine: the review only advises. Both raw answers are kept in `output/<id>-<n>-review.txt` |
| `reel make` makes nothing new | Nothing changed since the last build | Change the brief or a prompt, or delete `output/` files |
| The video is rebuilt from an old build | You copied a whole video folder | Copy only `brief.md` and `input/` |
| `reel make` stops and names loudness, true peak or size | The finished video misses the platform target in `[finish]` | Read the message: it names what is off and by how much. Exit code 3 |
| `Cannot log in: ... not set. Put ... in the project's .env (see docs/setup.md).` | `reel connect` did not find the app's keys | Section 4d: put `YOUTUBE_CLIENT_ID` and `YOUTUBE_CLIENT_SECRET`, or `FACEBOOK_APP_ID` and `FACEBOOK_APP_SECRET`, in `.env` |
| `Say where to log in: add --youtube or --facebook.` or `Log in to one place at a time.` | `reel connect` needs exactly one of the two flags | Add one flag |
| `The login failed: ...` with `the login was refused in the browser` | You pressed cancel or no in Google's page | Run `reel connect --youtube` again and allow all three (tick every box) |
| Google's page says `Access blocked: ... has not completed the Google verification process` | The account you chose is not a test user of the app | In Google Cloud Console, open Google Auth Platform, Audience, Test users, add that email, then run `reel connect --youtube` again |
| `the answer did not match this login (wrong state), so it was refused` | The answer was not for this run of the command | Close the old tabs, run `reel connect --youtube` again |
| `the browser could not be opened` or `no answer came from the browser in time` | No browser could be started, or nobody answered in 5 minutes | Run `reel connect --youtube` again on the Mac's own desktop and finish within 5 minutes |
| `Google gave no refresh token` | Rare: the app asks for one every time, so Google normally sends it. It may send none when the app already holds a login | Remove the app in your Google account's third-party access, then run `reel connect --youtube` again |
| `Google refused ... login (...)` (at `reel connect` it reads `Google refused the login (...)`, at `reel export` `Google refused the YouTube login (...)`) | The client id or secret in `.env` is wrong, or the client is not of the type Desktop app | Check `YOUTUBE_CLIENT_ID` and `YOUTUBE_CLIENT_SECRET` and the client's type, then run `reel connect --youtube` again |
| `this Google account has no YouTube channel` | The account you chose has no channel | Make the channel, or choose the account that has it, then run `reel connect --youtube` again |
| `Facebook refused ...: the token was refused or has expired` | Meta did not accept the token: it is too old, wrong or cancelled | Copy a new token in Graph API Explorer and run `reel connect --facebook` again |
| `the token lacks the permission ...` | A permission was not ticked in Graph API Explorer (the message names each one missing) | Tick all six: `pages_show_list`, `pages_read_engagement`, `pages_manage_posts`, `read_insights`, `pages_read_user_content` and `pages_manage_engagement`, copy a new token, run `reel connect --facebook` again |
| `Google did not grant every permission (missing: ...)` | A box on Google's page was left unticked, so the command saved nothing | Run `reel connect --youtube` again and tick all three boxes |
| `Facebook refused ...: a permission is missing (...)` | A permission or a role on the app is missing | Tick every permission in Graph API Explorer, copy a new token, run `reel connect --facebook` again |
| `this Facebook account manages no Page` | The account has no Page, or the login box did not offer it | Make a Page or get access to one, then run `reel connect --facebook` again and choose the Page in Meta's login box |
| `That is not one of the numbers, so nothing was saved.` or `Stopped at the question. Nothing was saved.` | A wrong answer to the question about several Pages, or Ctrl-C | Run `reel connect --facebook` again |
| `The login worked, but ... could not be written` | `.env` cannot be written | Fix its rights or the disk, then run `reel connect` again |
| `Nothing was sent:` and then lines starting with `- ` | `reel export` refused before any upload (exit code 2); every problem is listed | Fix each line; the next lines of this table explain the usual ones |
| `` ... has no finished video: run `reel make` first `` or `` the video file ... is gone from ...: run `reel make` `` | The video was never built, or its file was deleted | Run `reel make` |
| `<id>/post.toml is missing: write the text of the post` | The video has no `post.toml` | The studio writes `videos/<id>/post.toml` (format: `docs/brief-format.md`) |
| `<id>/post.toml is missing: post.md is the old form and is not read any more, write the text in post.toml` | The video has only the old `post.md`, which is no longer read | The studio writes `post.toml` from it |
| `post.toml: ... is not a known name` or `... is not valid TOML` (from `reel check` or `reel export`) | A misspelt name, a wrong type or broken TOML in `post.toml`; the line says what to change | Fix that line; `docs/brief-format.md` lists every name |
| `--at "..." must be written YYYY-MM-DD HH:MM, in this Mac's time` | `--at` has another form | Write it like `--at "2027-01-05 19:00"` |
| `--at ... is in the past` or `--at ... is sooner than ... minutes from now` | The time is too soon: it must be 15 minutes or more ahead | Choose a later time |
| `--at ... is more than ... days ahead, too far for Facebook` | Facebook takes a time at most 29 days ahead | Choose an earlier time, or send to YouTube only |
| `the page '...' has no [export] part in its settings.toml, so it cannot export: add one` | The page's settings have no `[export]` | Add it (coffee-bd has it already) |
| `` the page '...' names no ... id in [export]: run `reel connect ...` first and paste the id it prints `` | The id in `[export]` is empty | Section 4d: run `reel connect`, paste the id |
| `no YouTube login` or `no Facebook login` (after `youtube:` or `facebook:` in the list) | `reel connect` was never run for that place | Run `reel connect --youtube` or `--facebook` |
| `the YouTube login has ended` | Google's login ended (7 days in Testing mode) or you removed the app's access | Run `reel connect --youtube` again |
| `` the ... login belongs to ... (...), but the page names ...: run `reel connect ...` with the right account, or fix the id in [export] `` | The logged-in channel or Page is not the one in `[export]` | Log in with the right account, or fix the id |
| `... was already sent to ... (...): add --again to send it a second time` | This build is already in `exports.json` for that place | Add `--again` if you really want a second copy |
| `.../exports.json cannot be read as the list of sends: fix it` | The record is damaged | Look at `videos/<id>/exports.json`, fix or remove it, then export again |
| `` ... spoken by the draft voice, which must never be posted: save the voice take and run `reel make` again `` | A scene of this build was spoken by the draft voice | Save `input/voice.mp3` and run `reel make`, then export |
| `` the video is not made from the recorded voice (...): run `reel make` again `` | The take was cut after the last build, or a voice file changed | Run `reel make` again, then export |
| `YouTube's daily upload limit is reached` | YouTube's limit of uploads a day (100) is used | Try again tomorrow |
| `Facebook refused the upload (...)` | Facebook says no, in its own words in the brackets (for example its limit of 30 Reels a day, or a video that is not 9:16 or not 3 to 90 seconds) | Read Facebook's words and change what they name |
| `YouTube refused the upload (...)` | YouTube says no, in its own words | Check the text in `post.toml` and the settings |
| `` YouTube could not be reached during the upload; look in YouTube Studio before running `reel export` again `` | The connection broke too often during the upload | Look in YouTube Studio first: a video may already be there. If it is, do not export again. If nothing is there, run `reel export` again |
| `there is no picture for the thumbnail: ...` | The first scene's picture was deleted | Save a picture as `videos/<id>/input/thumbnail.png`, or run `reel make` to paint it again |
| `youtube: the thumbnail was not set: YouTube refused the thumbnail (...)` | The channel is not verified, or YouTube's daily limit of thumbnails is reached. The video did arrive | Set the named picture by hand in YouTube Studio. Verify the channel at youtube.com/verify for the next time |
| `youtube: the thumbnail was not set: YouTube was still processing the video after 10 minutes` | YouTube was slow. The video did arrive | Set the named picture by hand in YouTube Studio |
| `facebook: the thumbnail was not set: Facebook refused the thumbnail: a permission is missing (...); for the thumbnail Meta lists the permission pages_read_user_content` | The Page token lacks `pages_read_user_content`. The video did arrive | Set the named picture as the cover by hand in Meta Business Suite. For the next time, tick `pages_read_user_content` as well in Graph API Explorer, copy a new token and run `reel connect --facebook` again |
| `facebook: the thumbnail was not set: Facebook refused the thumbnail (...)` or `Facebook could not be reached` | Facebook did not take the cover (for example it is too big: Meta says at most 10 MB), or the connection was lost. The video did arrive and is not sent again | Set the named picture as the cover by hand in Meta Business Suite |
| `the font '...' for the number on the thumbnail is not in any of: ...` | The page's `[text]` font is gone | Put the font where the page's `settings.toml` names it |
| `Nothing was sent: the thumbnail ... cannot be made: ...` (exit 3) | The numbered picture could not be made: the picture cannot be read, or the number does not fit in the frame | Run `reel make` to paint the picture again, or make `size` in `[thumbnail_number]` smaller |
| `Facebook could not be reached during the upload` | The connection broke too often during the upload; nothing was finished, so Facebook has no video from it | Run `reel export` again |
| `the upload stopped and its address expired` | YouTube's upload address ended before it was done | Run `reel export` again |
| `the finish of the upload got no answer`, `Facebook is still processing the video` or `Facebook could not process the video (...)` (each ends with `look in Meta Business Suite before trying again`) | The video is probably on Facebook already, but its end could not be confirmed | Look in Meta Business Suite first. Run `reel export` again only if nothing is there; the record has no line for it, so no `--again` is needed |
| `it arrived, but the record could not be written: ...` | The place has the video, but `exports.json` could not be written | Look at `exports.json`; do not send the same build again |
| `Nothing was asked. Fix these first:` and then lines starting with `- ` | `reel insights` found something wrong in its files before asking any place (exit code 2): an id that is not a video folder, an `exports.json` or `insights.json` that cannot be read (`.../exports.json cannot be read: fix it`), a reel with no job, or a page with no id in `[export]` | Fix each line. Look at the damaged file first: neither can be made again |
| `Nothing was exported yet: there is nothing to read.` or `<id> was not exported yet: there is nothing to read.` | No `exports.json` records a send (exit code 0) | Export a reel first (`reel export`) |
| ``youtube: not read: no YouTube login (run `reel connect --youtube`)`` or `facebook: not read: no Facebook login (...)` | `reel connect` was never run for that place (exit code 3; the other place is still shown) | Run `reel connect --youtube` or `--facebook` |
| ``youtube: not read: the YouTube login is from before `reel insights` (run `reel connect --youtube` again)`` | The login has no `yt-analytics.readonly` permission | Switch on the Analytics API, tick all three boxes, run `reel connect --youtube` again |
| ``facebook: not read: the Facebook login is from before `reel insights` [...] (run `reel connect --facebook` again)`` | The Page token lacks `read_insights` or `pages_manage_engagement` | Make a new token with all six permissions (4d, Facebook step 4), run `reel connect --facebook` again |
| `youtube: not read: the YouTube Analytics API is not switched on in your Google Cloud project (switch on the YouTube Analytics API in your Google Cloud project, then run again)` (the same for the YouTube Data API) | The API is not enabled in the project of your OAuth client | Switch it on (4d YouTube step 3), then run again |
| `youtube: not read: YouTube refused to give the numbers (...)` or `facebook: not read: Facebook refused ...` | The place says no, in its own words in the brackets | Read its words; check YouTube Studio or Meta Business Suite, or connect again |
| `youtube: not read: YouTube is busy (status ...)`, `facebook: not read: Facebook is busy (code ...)` or `... could not be reached (lost connection or time out)` | A busy server, or no internet | Run `reel insights` again later |
| `youtube: not read: YouTube's answer was not understood (try again)` (the same for Facebook) | The place answered in a form we do not read | Try again; tell the owner if it stays (gate 21) |
| `Facebook's answer was not understood (run `reel connect --facebook` again)` | A good answer from Facebook that is not JSON (the shared Graph reader) | Run `reel connect --facebook` again; tell the owner if it stays |
| `Insights stopped: ...` | An error stopped the run, usually before any place was asked, such as the video inspector failing to measure a build (exit code 3) | Read the words after it |
| `Google could not be reached (lost connection or time out)`, `Facebook could not be reached (lost connection or time out)`, `YouTube is busy (status ...)` or `Facebook is busy (status ...)` | No internet, or a busy server. At the first login check, or before any upload, it is "Nothing was sent: ..." with exit code 3 | Check the internet and run again |
