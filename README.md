# BWM — BuildWithMe

**Learn by watching.** Sit beside a coding agent the way you would beside a senior engineer: see how it plans, sketches the architecture, weighs alternatives, scaffolds and writes code, live in your browser, at a pace you can follow.

![status: experimental](https://img.shields.io/badge/status-experimental%20%2F%20alpha-orange)
![python](https://img.shields.io/badge/python-3.9%2B%20stdlib-blue)
![license](https://img.shields.io/badge/license-MIT-green)

> **Experimental / alpha.** APIs and the event format may change without notice. The server is meant for **localhost only** and has **no authentication**: do not expose the port to a network.

![BWM viewing an agent build a React task board](docs/screenshots/full.png)

*Learning how a React (Vite) task board gets built: the plan, the component diagram, the decisions and their reasons, then every command and file, on one timeline.*

| Summary mode | Paused |
| --- | --- |
| ![Summary mode](docs/screenshots/summary.png) | ![Paused at the gate](docs/screenshots/paused.png) |
| Only narration: plan, decisions, steps. | The next tool call is held until you resume or step. |

### From a real session

Captured from an actual Claude Code session with the plugin installed, building a small Vite + React counter app (not a replay):

| Full | Summary | Paused at the gate |
| --- | --- | --- |
| ![Live full](docs/screenshots/live-full.png) | ![Live summary](docs/screenshots/live-summary.png) | ![Live paused](docs/screenshots/live-paused.png) |

## Learn by watching

BWM is built for people who want to *understand* how software gets built, not just receive the result. Beginners learning a stack, developers picking up a new framework, or anyone curious how an agent reasons about a task.

What you learn from a session:

- **How to break a problem down**: the plan comes first, as bullets and a diagram, before a single file is written.
- **Why, not just what**: every real choice (state library, styling, folder layout) appears as a decision card with the alternatives and the rationale.
- **How a project is scaffolded**: which commands run, which directories and files appear, in what order.
- **What the code looks like as it is written**: each file and edit is shown as it lands.

And you set the pace of the lesson:

- **Slow it down** with the delay slider, or **pause** to read and think.
- **Step** through one action at a time, like stepping through a debugger.
- **Turn off parallel agents** so the work happens in one readable, linear thread.
- Switch to **Summary** for the big picture, or **Full** for every command and read.

Try it: ask for something small in a stack you want to learn ("bwm: build a Vite + React task board"), set the delay to a few seconds, and read along.

## Works with any agent

BWM is a standard Agent Skill (a `SKILL.md` folder) plus a small CLI, so it works with any coding agent that loads skills or can run shell commands: Claude Code, Codex CLI, Cursor, Gemini CLI, OpenCode and others.

| | Narration (plan, diagrams, decisions) | Pause / step / speed / parallel switch | Automatic capture of every tool call |
| --- | --- | --- | --- |
| Any agent | `bwm-emit` | `bwm-emit --gate` before each action | via an agent adapter |
| Claude Code | `bwm-emit` | hooks (automatic) | plugin hooks, or `install_hooks.py` without the plugin |

Claude Code is the first agent with a hooks adapter; adapters for other agents' hook systems are on the roadmap. Without an adapter the agent gates itself with `bwm-emit --gate`, which blocks while you are paused exactly like the hooks do.

## Why BWM

Existing hook dashboards show raw tool calls: `Bash`, `Edit`, `Read`, over and over. You see *what* ran, not *why*.

BWM adds a narration layer. The agent publishes its **plan**, a **mermaid diagram** of the architecture, each **decision** with the alternatives it weighed, and phase **steps**, next to the live tool-call feed. And it is two-way: you can **pause**, **step** one tool call at a time, **slow it down**, or **block parallel subagents** while you follow along.

## How it works

```mermaid
flowchart LR
  CC[Any coding agent] -- "bwm-emit --gate (any agent)" --> S
  CC -- "hooks adapter (Claude Code)" --> H[hook.py]
  H -- "POST /event (PostToolUse, prompts, stops)" --> S[(server.py<br/>event log + SSE)]
  H -- "POST /gate (PreToolUse, long-poll)" --> S
  S -- "allow / deny" --> H
  CC -- "bwm-emit plan / mermaid / decision ..." --> S
  S -- "GET /stream (SSE)" --> V[Browser viewer]
  V -- "POST /control" --> S
```

- `hook.py` is registered for PreToolUse, PostToolUse, UserPromptSubmit, Stop, SubagentStart and SubagentStop. Post-hooks forward events to the server.
- **PreToolUse is a gate.** The hook long-polls `POST /gate`; the server holds the response while you are paused, applies the per-tool delay, and denies `Agent`/`Task` when parallel agents are off.
- `bwm-emit` is how the agent narrates. The skill instructs it to emit a plan, diagram, decisions, steps and a final summary.
- The server fans events out to the browser over Server-Sent Events and appends them to `~/.claude/bwm-logs/YYYY-MM-DD.jsonl`.

## Install

### Claude Code: as a plugin (recommended)

```
/plugin marketplace add esafwan/bwm
/plugin install bwm@bwm
```

Or in one step on Claude Code 2.1.275 or later: `/plugin install bwm --marketplace esafwan/bwm`.

The plugin bundles the skill, the hooks (active in every session, a no-op unless the BWM server is running) and two commands on PATH: `bwm-server` and `bwm-emit`. No per-project hook install, no restart dance. Try it: `/bwm:bwm build a Vite + React task board`, or just say "build with me".

### Any agent: as a skill folder

```bash
git clone https://github.com/esafwan/bwm.git
cd bwm
./install.sh        # links skills/bwm into ~/.agents/skills and any of ~/.claude, ~/.codex, ~/.cursor, ~/.gemini skills dirs
./install.sh ~/my-agent/skills   # or name the skills directories yourself
```

The repository is all three at once: a Claude Code marketplace (`.claude-plugin/marketplace.json`), the plugin itself (`.claude-plugin/plugin.json`, `hooks/`, `bin/`) and a portable Agent Skill (`skills/bwm/SKILL.md`). Use one install per agent: on Claude Code, do not combine the plugin with `install_hooks.py`, or each tool call is reported twice.

**Requirements:** Python 3.9+ (standard library only), a coding agent that can run shell commands, a modern browser. The viewer loads mermaid from a CDN, so diagrams need internet access in the browser (otherwise they fall back to raw source).

## Usage

### Walkthrough: a React frontend

```bash
cd my-react-app
claude     # or codex, gemini, cursor-agent, ...
```

Then prompt:

```
bwm: build a Vite + React task board with drag and drop
```

What happens:

1. The skill triggers on "bwm" / "buildwithme" / "build with me". The agent starts the server (`python3 <skills-dir>/bwm/server.py --port 8765 &`). On Claude Code with the plugin the hooks are already active (without the plugin it installs them into this project); other agents gate themselves with `bwm-emit --gate`.
2. Open **http://127.0.0.1:8765/**. Hooks load at session start, so if tool events do not appear, restart the Claude Code session in that project (other agents need no restart).
3. The agent emits a plan and a mermaid component diagram, then scaffolds the app. Each choice (for example drag-and-drop library, state management) shows up as a decision card with alternatives and rationale.
4. Every tool call streams in live. Use the sidebar to pause before the next edit, step through, add a per-tool delay, or switch to summary.
5. At the end the agent emits a `done` summary and offers to uninstall the hooks and stop the server.

### Manual commands

Plugin form (Claude Code): `bwm-server` and `bwm-emit` are on PATH.

```bash
# Server (default 127.0.0.1:8765; log dir ~/.claude/bwm-logs)
bwm-server --port 8765 [--host 127.0.0.1] [--log-dir DIR]

# Narration: bwm-emit <kind> <title> [--body TEXT | --body-file F|-] [--level main|detail]
bwm-emit plan "Task board" --body $'- Vite + React\n- Columns: todo/doing/done\n- Drag and drop'
bwm-emit mermaid "Components" --body 'graph TD; App-->Board; Board-->Column; Column-->Card'
bwm-emit decision "Drag and drop lib" --body 'Chose dnd-kit over react-beautiful-dnd (unmaintained).'
bwm-emit step "Scaffold" --level detail
bwm-emit scaffold "npm create vite" --body 'react-ts template'
bwm-emit note "Heads up" --body 'Tests are skipped for now.'
bwm-emit done "Task board built" --body-file summary.md

# Gate: bwm-emit --gate <Action> <summary>. Blocks while paused; exit 0 allow, 3 deny, 0 if the server is down.
bwm-emit --gate Write src/App.jsx

# Read current human controls (the agent runs this before narrating)
bwm-emit --check-control
```

Skill folder form: replace `<skills-dir>` with your skills directory (for example `~/.agents/skills`).

```bash
python3 <skills-dir>/bwm/server.py --port 8765 [--host 127.0.0.1] [--log-dir DIR]

E=<skills-dir>/bwm/bwm-emit
$E plan "Task board" --body $'- Vite + React\n- Columns: todo/doing/done\n- Drag and drop'
$E --gate Write src/App.jsx
$E --check-control
```

Hooks are not needed with the plugin. For Claude Code without the plugin only, install them per project (writes ./.claude/settings.local.json):

```bash
python3 <skills-dir>/bwm/install_hooks.py install
python3 <skills-dir>/bwm/install_hooks.py status
python3 <skills-dir>/bwm/install_hooks.py uninstall
```

Kinds: `plan`, `mermaid` (raw source, no fences), `decision`, `step`, `scaffold`, `note`, `done`. `bwm-emit` is a silent no-op when the server is down; `--check-control` then prints defaults with `"server": "down"`.

Set `BWM_URL` (default `http://127.0.0.1:8765`) if you run the server on another port.

## Controls

| Control | Effect |
| --- | --- |
| Pause | Holds the next tool call at the PreToolUse gate until you resume. |
| Step | While paused, releases exactly one tool call, then pauses again. |
| Delay per tool | 0 to 10000 ms wait before each tool call runs. |
| Allow parallel agents | When off, `Agent`/`Task` calls are denied and the agent works inline. |
| Full / Summary | Summary tells the agent to keep narration terse. |
| Auto-scroll | Follow the newest event. |

The sidebar also shows counters and the files touched.

## API

`/event`, `/stream`, `/control` and `/gate` are documented in [docs/API.md](docs/API.md).

## Safety

- **Never breaks your agent.** If the server is down, `hook.py` and `bwm-emit` fail fast (0.5 s connect) and do nothing.
- **The gate times out.** A pause is held at most 10 minutes, then the tool call is allowed.
- With the plugin, hooks come from the plugin and nothing is written to the project. Without it, `install_hooks.py` writes only to the project's `.claude/settings.local.json`, and only entries pointing at BWM are touched.
- **No auth, localhost only.** The server refuses requests whose Host or Origin is not its own loopback address and accepts only JSON POSTs, which blocks drive-by web pages and DNS rebinding. Binding beyond loopback needs `--i-know-this-is-unsafe`. Windows is not supported yet. The server binds `127.0.0.1` by default and sends permissive CORS headers. Anyone who can reach the port can read events (which include tool inputs and outputs) and control the agent. Do not expose it.
- Tool inputs and outputs are truncated to about 4 KB per field but may still contain secrets from your files; events are stored in `~/.claude/bwm-logs/`.

**Uninstall:**

- **Plugin:** run `/plugin uninstall bwm@bwm` in Claude Code.
- **Skill folder:** remove the symlink in each skills directory `install.sh` linked, for example `rm ~/.agents/skills/bwm`. Without the plugin, also remove the per-project hooks with `cd my-react-app && python3 <skills-dir>/bwm/install_hooks.py uninstall`.

Stop the server with Ctrl-C or by killing the process.

## Limitations and roadmap

- Hooks adapters for Codex CLI, Gemini CLI, Cursor and others (today they use `bwm-emit --gate`).
- Parallel agents are only blocked or allowed, there is no concurrency cap yet.
- No two-way Q&A: you can steer pace, not send messages to the agent from the viewer.
- No authentication or TLS.
- Single session: events from several sessions share one timeline; no multi-session view.
- The event log is held in memory while the server runs.

## License

MIT, see [LICENSE](LICENSE).
