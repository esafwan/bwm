# BWM: BuildWithMe (alpha)

Learn by watching. A coding agent streams its plan, diagrams, decisions and tool calls to a page in your browser, where you can pause, step through, slow it down or block parallel subagents.

Try it: `/bwm:bwm build a Vite + React task board`, or say "build with me". The agent starts a local server and gives you the address (default http://127.0.0.1:8765/). Requires Python 3.9+.

## What it runs, reads and stores

- Hooks run on every prompt, tool call, stop and subagent start. They do nothing unless the BWM server is running.
- While it runs, your prompts, tool inputs and tool outputs (long fields truncated) are sent to that local server. They can contain secrets from your files.
- The server keeps them in memory and in `~/.claude/bwm-logs/`. Delete that folder to remove them.
- The hooks only send to loopback addresses. The server has no authentication, so do not expose its port.
- Before a tool call the hook may hold it (pause, delay, at most 10 minutes) or deny a subagent. It never approves a tool call.
- The viewer page loads Mermaid from `cdn.jsdelivr.net` in your browser. No session data is sent there.

Full documentation: https://github.com/esafwan/bwm

## Install

```
/plugin install bwm --marketplace esafwan/bwm
```
