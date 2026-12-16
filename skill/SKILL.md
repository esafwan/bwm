---
name: bwm
description: BuildWithMe. Lets a human learn by watching you build - streams your plan, diagrams, decisions and actions to a live browser page where they can pause, step and slow you down. Works with any agent that can run shell commands. Use when the user says "bwm", "buildwithme", "build with me", "watch me build", "teach me while you build", or "let me watch you code".
---

# BWM - BuildWithMe

The human is watching to **learn**. Narrate so a learner can follow: what you are about to do, why, and what the alternatives were.

`BWM` below means the directory containing this SKILL.md (for example `~/.agents/skills/bwm`, `~/.claude/skills/bwm` or `~/.codex/skills/bwm`).

## Setup (once per session)
1. Start the server in the background and give the user the URL (default http://127.0.0.1:8765/):
   `python3 BWM/server.py --port 8765 &`
2. Automatic action capture (optional, per agent):
   - **Claude Code**: `python3 BWM/install_hooks.py install` adds hooks to `.claude/settings.local.json`, so every tool call is streamed and gated automatically (`uninstall` / `status`). Hooks load at session start; ask the user to restart if tool events do not appear.
   - **Any other agent**: no install needed. Use the gate command below before each action.

## Narrate while working
`BWM/bwm-emit <kind> <title> [--body TEXT | --body-file F|-] [--level main|detail]`
kind: plan, mermaid, decision, step, scaffold, note, done. Silent no-op if the server is down.

- Before coding: emit a `plan` (markdown bullets) and a `mermaid` diagram (body = raw mermaid source, no fences).
- At every real choice: emit a `decision` with the alternatives considered and the rationale, written for a learner.
- At each phase: emit a `step`; when creating directories or project skeletons, emit `scaffold`. Use `--level detail` for minor chatter.
- At the end: emit `done` with a short summary of what was built and what to study next.

## Obey the human (the gate)
If your agent has no BWM hooks installed, run this before every file write, edit, shell command or subagent spawn:
`BWM/bwm-emit --gate <Action> <short summary>`   e.g. `bwm-emit --gate Write src/App.jsx`, `bwm-emit --gate Bash npm install`
- It blocks while the human has paused, lets one action through per Step, and applies the speed delay. Wait for it; never work around it.
- Exit code 3 means denied (reason on stdout): do not perform that action. Use `--gate Agent` before spawning any subagent; if denied, do the work inline.

Also check `BWM/bwm-emit --check-control` at each phase:
- `parallel_allowed: false`: do not spawn subagents.
- `mode: summary`: keep narration terse.

When finished, offer to stop the server (and run `install_hooks.py uninstall` if hooks were installed).
