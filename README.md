# reelfactory

A local, command line video factory. A `brief.md` goes in, a vertical video and a report come out.
The same engine serves any business or story page: coffee, products or tales, in any language.

**Status:** planning. There is no code yet.

| Document | What it answers |
|---|---|
| [docs/architecture.md](docs/architecture.md) | How the system is shaped, and why |
| [docs/brief-format.md](docs/brief-format.md) | What goes into a `brief.md` |
| [docs/build-order.md](docs/build-order.md) | What we build first, and how we know it works |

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
