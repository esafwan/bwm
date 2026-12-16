# BWM HTTP API

Experimental: this format may change. The server (`plugin/skills/bwm/server.py`) listens on `127.0.0.1:8765` by default. It sends no CORS headers, and rejects POSTs from other origins or that are not JSON. There is no authentication.

## `POST /event`

Publish an event. Body is a JSON object; the server adds `id` (monotonic integer) and `ts` (unix seconds), stores it, appends it to the JSONL log and pushes it to all stream subscribers. Response: `{"ok": true, "id": N}`.

Narration events (from `bwm-emit`):

```json
{"kind": "decision", "title": "Drag and drop lib", "body": "markdown text", "level": "main"}
```

`kind` is one of `plan`, `mermaid`, `decision`, `step`, `scaffold`, `note`, `done`; `level` is `main` or `detail`. For `mermaid`, `body` is raw mermaid source.

Events from hooks (`hook.py`) use these kinds, with `hook_event`, `session_id`, `cwd`, `agent_id`:

| kind | extra fields |
| --- | --- |
| `tool` (PostToolUse) | `tool_name`, `tool_input`, `tool_response`, `tool_use_id` |
| `prompt` (UserPromptSubmit) | `prompt` |
| `stop` (Stop, SubagentStop, SubagentStart) | `detail` |

Server-generated kinds: `control` (`control` snapshot), `gate_wait` (`tool_name`, `tool_input`), `gate_release` (`tool_name`), `gate_deny` (`tool_name`, `reason`).

```bash
curl -s -X POST localhost:8765/event -H 'Content-Type: application/json' \
  -d '{"kind":"note","title":"hi","body":"hello"}'
```

## `GET /stream`

Server-Sent Events. On connect the full backlog is replayed, then new events follow as `data: <event json>\n\n`. A `: ping` comment is sent every 15 s of silence.

## `GET /control`, `POST /control`

`GET` returns the current state; `POST` merges a partial patch, broadcasts a `control` event and returns the new state.

| field | type | notes |
| --- | --- | --- |
| `paused` | bool | Hold PreToolUse calls at the gate. |
| `step_once` | bool | While paused, release one call; the server then clears it. |
| `delay_ms` | int | Clamped to 0..10000; applied after the gate, before each tool. |
| `parallel_allowed` | bool | When false, `Agent` and `Task` tools are denied. |
| `mode` | `"full"` or `"summary"` | Narration verbosity hint for the agent. |

Defaults: `{"paused": false, "step_once": false, "delay_ms": 0, "parallel_allowed": true, "mode": "full"}`.

```bash
curl -s -X POST localhost:8765/control -d '{"paused": true}'
curl -s -X POST localhost:8765/control -d '{"step_once": true}'
```

## `POST /gate`

Called by the PreToolUse hook with the tool event (`tool_name`, `tool_input`, ...). It is a long-poll: the response is withheld while `paused` is true and `step_once` is false (a `gate_wait` event is broadcast first, `gate_release` after). The wait is capped at 600 s, after which the call is allowed.

Response: `{"decision": "allow"}` or `{"decision": "deny", "reason": "..."}`.

The CLI reaches this endpoint with `bwm-emit --gate <Action> <summary>` (for example `bwm-emit --gate Write src/App.jsx`). It sends `tool_name=<Action>` and `tool_input.summary=<summary>`, then exits 0 on allow, 3 on deny, and 0 if the server is down.

`hook.py` converts a deny into Claude Code's `permissionDecision: "deny"` output. Denials happen for `Agent`/`Task` when `parallel_allowed` is false, checked both before and after any wait.

## `GET /`

Serves `viewer.html`.
