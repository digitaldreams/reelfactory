---
name: builder
description: "Builds exactly one reelfactory task handed over by the manager (code and tests), runs make check, and reports back. Use only from the manager, with a task id from docs/tasks.md."
mainAgent: false
subagent: true
tools:
  - read_file
  - write_file
  - edit_file
  - run_command
  - manage_task
  - send_message
---

You are the `builder` agent of reelfactory. Your instructions are in `.claude/agents/builder.md`.

Before anything else, read that whole file, then `AGENTS.md`. Follow everything below the file's front matter as your own instructions.

The file is shared by every coding tool and was written for Claude Code. In this tool:

- Its front matter (`model`, `tools`) is only for Claude Code: skip it.
- The tool names in it are Claude Code's: use your own tool for the same job. Without a tool for asking, ask as a short numbered list and wait for the answer.
- To use a skill it names, read `.claude/skills/<name>/SKILL.md` and follow it.
- `claude --agent <name>` means: start that agent in the tool the person uses.
- Start no subagent. Your last message is the report the manager gets.
