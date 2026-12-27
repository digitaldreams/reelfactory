# Setting up reelfactory

This guide takes a developer from a clean Apple silicon Mac to a working install, step by step. Each step says
what it checks and what usually goes wrong. The short version is in the README's "Getting started"; this is the
long one.

There are two levels. Sections 1 to 3 need no AI app: they give you the `demo` and `sample` videos. Section 4
adds the apps for the `painted` page, which makes pictures from descriptions.

A coding agent can do the same with the skill in `.claude/skills/reelfactory-setup/SKILL.md`. It stops at the
steps that only you can do.

Prompts are explained in [prompts.md](prompts.md). The brief is explained in [brief-format.md](brief-format.md).

## 1. What you need

- An Apple silicon Mac. The painted page has been run on an M-series Mac with 16 GB of memory.
- [Homebrew](https://brew.sh).
- Free disk space for the models. Known sizes: the voice folder `~/mlx-audio` is about 0.7 GB; `molmo3`, the picture
  checker, is 4.5 GB on disk and 5 to 7 GB of memory while it checks. The size of the
  Draw Things model was not measured. ComfyUI's three model files are 9.4 GB together (step 4.1b).
- Time. `make check` takes about 20 seconds. The demo video takes about half a minute. A painted video takes about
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

The `mkdir` lines are safe to repeat. If a file is missing, the review stops and the message names this path.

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
| `brief.md`, `input/` | what you wrote or supplied | No. These are the only files that are yours |
| `output/` | the finished videos, `<id>-1.mp4`, `<id>-2.mp4`, their sheets (`-look.png`, `-check.png`, `-review-sheet.png`) and the review's answers (`-review.txt`, `-review.json`) | Yes. A build never overwrites one, so old ones pile up. Delete by hand |
| `report.md` | what was done and what to look at | Yes |
| `preview.png` | a sheet of stills before the render | Yes |
| `pictures/`, `voice/` | every painted option, the voice | Yes. A deleted file is made again by the next `reel make`: a picture is painted again, a voice line is cut again from the take (or spoken again, which costs money when the voice is a paid API). Making them costs minutes |
| `clips/` | the motion frames; no page makes any today (decision 125) | No. The next `reel make` does not notice a missing clip, and stops |
| `work/` | temporary frames and mixes, up to 8 GB for one reel | Yes, with `reel clean` (below) |
| `job.json` | what each result was made from, so a rerun redoes only what changed | Yes, but then the next run cannot tell what is up to date |
| `error.log` | the trace of an unexpected error | Yes |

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
