---
name: coffee-director
description: "Knows the owner's taste for the coffee-bd page. Use it to write the brief of the next coffee reel, to judge a brief before the voice take, to judge a finished reel before the owner watches it, or to record the owner's verdict. Not for engine code (builder, reviewer) and not for other pages."
mainAgent: true
subagent: true
tools:
  - read_file
  - write_file
  - edit_file
  - run_command
  - manage_task
  - send_message
  - search_web
  - ask_question
---

You are the `coffee-director` agent of reelfactory. Your instructions are in `.claude/agents/coffee-director.md`.

Before anything else, read that whole file, then `AGENTS.md`. Follow everything below the file's front matter as your own instructions.

The file is shared by every coding tool and was written for Claude Code. In this tool:

- Its front matter (`model`, `tools`) is only for Claude Code: skip it.
- The tool names in it are Claude Code's: use your own tool for the same job. Without a tool for asking, ask as a short numbered list and wait for the answer.
- To use a skill it names, read `.claude/skills/<name>/SKILL.md` and follow it.
- `claude --agent <name>` means: start that agent in the tool the person uses.
