---
name: bwm
description: Live browser view of an agent's build with human controls (pause, step, slow down, block subagents). Use when the user says "bwm", "buildwithme", "build with me", "watch me build", or "let me watch you code".
---

# BWM - BuildWithMe

Streams your plan, diagrams, decisions and every tool call to a browser page where the human can pause/step/slow you down.

## Setup (once per session)
1. Start the server in the background and tell the user the URL (default http://127.0.0.1:8765/):
   `python3 ~/.claude/skills/bwm/server.py --port 8765 &`
2. Install hooks in the current project: `python3 ~/.claude/skills/bwm/install_hooks.py install`
   (`uninstall` removes them, `status` shows state). Hooks load at session start; tell the user to restart/reload if the tool events do not appear.

## Narrate while working
`~/.claude/skills/bwm/bwm-emit <kind> <title> [--body-file F | --body TEXT] [--level main|detail]`
kind: plan, mermaid, decision, step, scaffold, note, done. Silent no-op if the server is down.

Required discipline:
- Before coding: emit a `plan` (markdown bullets) and a `mermaid` diagram (body = raw mermaid source, no fences).
- At every real choice: emit a `decision` with the alternatives considered and the rationale.
- At each phase: emit a `step`. Use `--level detail` for minor chatter.
- At the end: emit `done` with a summary.

## Obey the human
Before each emit run `~/.claude/skills/bwm/bwm-emit --check-control` and follow it:
- `parallel_allowed: false` means do NOT spawn subagents (the hook will deny Agent/Task anyway). Work inline.
- `paused`/`delay_ms` are enforced by the PreToolUse hook; tool calls simply block. Do not work around it.
- `mode: summary` means keep narration terse.

When finished, offer to run `install_hooks.py uninstall` and stop the server.
