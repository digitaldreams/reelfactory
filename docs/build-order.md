# Build order

Each step ends with something you can run. We do not start the next one until it does.
A step is done only when the behaviours it covers in [behaviour.md](behaviour.md) pass their proof.

| # | Step | Done when |
|---|---|---|
| 1 | **Walking skeleton:** domain, ports, pipeline, manager, fake adapters | `reel make` runs every station on a sample brief, and a forced failure notifies you |
| 2 | **First real video:** supplied images, real voice, numbers spoken as words, renderer, ffmpeg | a brief with your own images becomes a watchable video |
| 3 | **Generated pictures:** image generator and picture checker | a brief with descriptions only becomes a video |
| 4 | **Motion, check, review** | moving scenes work, and the report lists problems |
| 5 | **Studio:** writing guide, brief template, coffee profile | an agent writes a brief that passes `reel check` without hand edits |
| 6 | **Bangla, before going live:** Bangla voice adapter and number words, fonts, word timing | a Bangla video sounds and reads well enough to post |
| 7 | **Proof:** a second profile with another image provider | it works with no engine change outside the new adapter |
| 21 | **Insights** (README 153; the plan is `docs/tasks.md` step 21): the post text becomes a strict `post.toml`, `exports.json` keeps each video's id, and `reel insights` reads how the exported reels do on YouTube and Facebook | the tests show one row per place and video with pretend servers; the owner's gate 21 runs `uv run reel insights` against the real accounts |
| 22 | **The number on the thumbnail** (README 154; the plan is `docs/tasks.md` step 22): the thumbnail shows the reel's number, like `#6`, and Facebook gets the thumbnail too | the tests make the numbered picture and show the pretend Facebook the request; the owner's gate 22 exports one reel to Facebook as a draft and looks at the cover |
| 23 | **One reel as a page** (README 155; the plan is `docs/tasks.md` step 23): `reel detail <id>` writes a page with six tabs (Overview, Storyboard with a card per scene, Script, Video, Review, Post) into the reel's folder and opens it | the tests draw a page for a reel in every state; the owner's gate 23 opens five real reels and clicks through the tabs |
| 25 | **Every reel in a list** (README 156; the plan is `docs/tasks.md` step 25; it comes before step 24): `reel sync` reads the YouTube playlist and the Facebook Page and matches their videos to our reels, `reel list` shows every reel by number with its status, date and numbers and the next reel, and `reel export next` sends that one reel (`--show` only says which) | the tests use pretend servers and the fakes: matching, the cache, the list and exactly one reel sent; the owner's gate 25 runs `uv run reel sync`, `uv run reel list` and `uv run reel export next --youtube --facebook --show` against the real accounts |

Supplied images come before generated ones because painting is slow on the 16 GB Mac,
so the line should work before painting joins it.

Step 2 also renders one line of Bangla text, so font problems show up early and not at step 6.

## Borrowed from the old coffee project

Taken as proven behaviour and rewritten behind the ports:

- the phonon voice adapter, from `teachvid`
- picture checking questions and the "closest picture" rule
- word timing from pauses in the audio
- motion applied to a sharp still picture
- ffmpeg finishing (loudness and size)
- the lessons file, split into engine checks and profile rules

Not taken: the local Bangla voice (poor sound), the code drawings, the old looks, and the planner inside the engine.

## Engineering basics from step 1

Set up before the first feature. The `pyproject.toml` of `teachvid` is the starting point.

- uv, installable package (src layout, uv build backend), one `reel` command, `uv.lock` committed
- Python 3.14, Typer, Pydantic, pydantic-settings (no HTTP library: decision 47)
- dev tools in a dev group, never as dependencies; heavy voice libraries as optional extras or a separate program
- **layers enforced by import-linter:** the domain imports nothing from the project; the application imports only
  the domain and the ports; adapters never import each other; only the wiring imports adapters
- **pyright** as the type checker, strict for the domain and the ports
- **pytest**, with strict markers. Tests that call a real tool (Draw Things, ComfyUI, Strata, a voice) are marked `real`
  and run only when asked
- a contract test per port, run against the fake and the real adapter
- **coverage** with pytest-cov: a high bar for the domain and the application; adapters are covered by contract tests
- **ruff** for lint and format: teachvid's rules plus `RUF`, `N` and `PT`
- **one command runs every check** (`make check`: ruff, format, pyright, import-linter, pytest). The same command runs before every commit
