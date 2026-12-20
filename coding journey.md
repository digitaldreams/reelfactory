# Coding journey — reelfactory

The journey from the plan to the code: what is being built, on which layer, and how the flow runs
from the CLI down to the domain and the adapters.

## Step-by-step journey

```mermaid
flowchart LR
    Docs["docs/\narchitecture, behaviour, brief-format, build-order, tasks"] --> Steps
    Steps["Build order\n1 skeleton (done) -> 2 first video (in progress) -> 3 generated pictures -> 4 motion/check/review -> 5 studio -> 6 Bangla -> 7 proof"] --> Tasks
    Tasks["Tasks\nT2.1a spoken pieces + number -> T2.1b English normalizer -> T2.2 phonon voice -> T2.3 aligner -> T2.4a timeline -> T2.4b renderer -> T2.4c preview sheets -> T2.5 warnings/timing -> T2.6 ffmpeg finisher -> T2.7 real video"] --> Layers
    Layers["Layered design\ndomain <- application <- ports <- adapters <- wiring <- cli"] --> Run
    Run["Run flow\nCLI (Typer) -> wiring -> manager -> pipeline -> stations -> outcome"] --> Output
    Output["Video + report"]
```

## Layer journey (hexagonal / ports-and-adapters)

```mermaid
flowchart TB
    CLI["cli/\nTyper app \`reel\`\nmain(): check / make / doctor / status"] --> Wiring
    Wiring["wiring/\nadapter selection + run setup\nbuild_tools, check_tools_ready, run_managed"]
    Wiring --> Adapters
    Adapters["adapters/\none per tool port\nfakes, english, pauses, ollama, terminal, local_disk, system"]
    Wiring --> Application
    Application["application/\nmanager, pipeline, stations, timeline"]
    Application --> Ports
    Ports["ports/\n13 ports:\ntool, clock, job_store, project_files, aligner, image_generator,\nmotion_generator, notifier, renderer, speech_synthesizer,\ntext_normalizer, video_finisher, vision_model"]
    Adapters -.-> Ports
    Application --> Domain
    Domain["domain/\nJob, brief, profile, validation, errors, exit codes"]
    Domain --> Profiles
    Profiles["profiles/\nsettings.toml, prompts, theme, pictures"]
    Application --> Outcome
    Outcome["RunOutcome: message + exit code"]
    Outcome --> CLI
```

## Where the code flow goes (one `reel make` run)

```mermaid
sequenceDiagram
    participant CLI as cli/__init__.py (reel make)
    participant Wiring as wiring/__init__.py
    participant Manager as application/manager.py
    participant Pipeline as application/pipeline.py
    participant Stations as application/station + validate/voice/pictures/motion/render/report/review/status
    participant Ports as ports/
    participant Adapters as adapters/ (real or fake)

    CLI->>Wiring: make_video(brief_text, profile, video_folder)
    Wiring->>Wiring: run_setup (locate brief, build_tools, check_tools_ready)
    Wiring->>Manager: run_managed(run_once, waiting, clock, notifier, files, video_folder)
    Manager->>Pipeline: run_pipeline(brief_text, video_folder, job_store, stations, clock)
    Pipeline->>Stations: intake → load saved job → run each station in order
    Stations->>Ports: aligner / speech_synthesizer / text_normalizer / image_generator / renderer / video_finisher / vision_model / clock / job_store
    Ports->>Adapters: real tool or fake (real tests marked `real`)
    Pipeline->>Manager: StationRecord / remaining stations
    Manager->>Manager: on TemporaryError → wait via clock.wait_until, else give up
    Manager->>Wiring: RunOutcome(message, exit_code)
    Wiring->>CLI: echo message, exit with code
```

## The stations of the pipeline

```mermaid
flowchart LR
    Intake[intake] --> LoadJob[load saved job] --> Voice[voice] --> Pictures[pictures] --> Motion[motion] --> Render[render] --> Report[report] --> Review[review] --> Status[status]
    Intake -.-> B92[B92: brief read before any tool]
    LoadJob -.-> B90[B90: saved job reuse]
    LoadJob -.-> B91[B91: only the scenes in this brief]
    Motion -.-> B97[B97: release tools after each station]
    Voice -.-> T2.1a/T2.1b[spoken pieces, number conversion]
    Pictures -.-> T2.2/T2.3[phonon voice, aligner]
    Render -.-> T2.4a/T2.4b[timeline, renderer]
```

## Step-by-step progress

| Step | Status | Ends with |
| --- | --- | --- |
| 1 Walking skeleton | done — owner gate 1 passed | `reel check` runs over a profile |
| 2 First real video | **in progress** (T2.4a under review) | a video and a report |
| 3 Generated pictures | todo | pictures made and checked |
| 4 Motion, check, review | todo | motion, checks and review proven |
| 5 Studio | todo | `reel studio` |
| 6 Bangla | todo | before going live |
| 7 Proof | todo | a video that proves everything |

## Key decisions so far

- **Two modules** (Studio / Engine), hexagonal layers, one contract.
- **Profiles hold the settings** (language, video size/frame rate, camera moves, timing, levels, text style, checks, adapters); the engine never decides.
- **Numbers become words only in speech** (`2028` → "twenty twenty-eight"); the renderer keeps digits in text.
- **Timeline (decision 50)**: built by the engine from brief + profile + word timings; renderer never decides.
- **Every behaviour** has a home and a proof; a weak result is handled by its station and flagged.

## Where to look in the code

- `cli/__init__.py` — commands, `main()`, `_print_and_exit`
- `wiring/__init__.py` — `check_brief` / `make_video` / `check_tools` / `show_status`, `run_managed`
- `wiring/adapters.py` — adapter tables per tool port, `build_tools`, `check_choices`
- `application/pipeline.py` — runs stations in order, keeps job on disk
- `application/manager.py` — retry on `TemporaryError`, outcome building
- `application/station.py` — `StationRunner` protocol
- `application/timeline.py` — decision 50 timeline builder
- `application/outcome.py` — `RunOutcome`
- `domain/` — `job.py`, `brief.py`, `profile.py`, `validation.py`, `errors.py`, `exit_codes.py`, `project_layout.py`
- `ports/` — 13 ports; `adapters/` — fakes + real ones (english, pauses, ollama, terminal, local_disk, system)
- `docs/` — architecture, behaviour, brief-format, build-order, tasks
- `profiles/`, `shared/` — assets and settings
