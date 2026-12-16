#!/usr/bin/env python3
"""Replay a realistic BWM session (an agent building a Vite + React task board).

Usage: python3 demo/replay.py [--url http://127.0.0.1:8791] [--speed 1.0]

Payloads match what plugin/skills/bwm/hook.py and plugin/skills/bwm/bwm-emit post: PreToolUse goes to
/gate (blocks while paused), PostToolUse/UserPromptSubmit go to /event.
"""
import argparse, json, os, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.join(HERE, "taskboard")
CWD = "/home/dev/projects"
SID = "7c1e9a52-3b0d-4f6e-9a41-0d5c2f8b6e13"
SPEED = 1.0
URL = "http://127.0.0.1:8791"
_n = [0]


def post(path, obj, timeout=30):
    req = urllib.request.Request(URL + path, json.dumps(obj).encode(), {"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req, timeout=timeout).read() or b"{}")


def nap(s):
    time.sleep(s / SPEED)


def emit(kind, title, body="", level="main"):  # same body bwm-emit sends
    post("/event", {"kind": kind, "title": title, "body": body, "level": level})
    nap(0.5)


def tool(name, tinp, resp, pause=0.6):
    """PreToolUse (gate) then PostToolUse event, shaped like hook.py."""
    _n[0] += 1
    tid = "toolu_01%020d" % (_n[0] * 7919)
    base = {"session_id": SID, "cwd": CWD, "agent_id": None}
    g = post("/gate", {**base, "hook_event": "PreToolUse", "tool_name": name, "tool_input": tinp, "tool_use_id": tid})
    if g.get("decision") == "deny":
        return g
    nap(pause)
    post("/event", {**base, "hook_event": "PostToolUse", "kind": "tool", "tool_name": name,
                    "tool_input": tinp, "tool_response": resp, "tool_use_id": tid})
    return g


def rd(rel):
    return open(os.path.join(APP, rel)).read()


def bash(cmd, out, desc=None):
    i = {"command": cmd}
    if desc:
        i["description"] = desc
    return tool("Bash", i, {"stdout": out, "stderr": "", "interrupted": False, "isImage": False}, 0.8)


def main():
    global URL, SPEED
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=URL)
    ap.add_argument("--speed", type=float, default=1.0)
    a = ap.parse_args()
    URL, SPEED = a.url.rstrip("/"), a.speed
    P = "/home/dev/projects/taskboard/"

    post("/event", {"hook_event": "UserPromptSubmit", "session_id": SID, "cwd": CWD, "agent_id": None, "kind": "prompt",
                    "prompt": "Build me a small task board in React (Vite). Three columns (todo / doing / done), "
                              "add a task, move it between columns, delete it. Keep it simple, no backend."})
    nap(0.8)
    emit("plan", "Taskboard: Vite + React", """- Scaffold a **Vite** React app in `taskboard/`
- State lives in one `useTasks` hook (reducer: add, move, remove)
- Components: `App` > `TaskBoard` > `TaskColumn` > `TaskCard`
- Style with CSS modules (scoped, no extra dependency)
- Verify with `npm run build`, then summarise""")
    emit("mermaid", "Component structure", """graph LR
  main[main.jsx] --> App
  App --> useTasks[[useTasks hook]]
  App --> TaskBoard
  TaskBoard --> TaskColumn
  TaskColumn --> TaskCard
  TaskCard -. dispatch .-> useTasks
  TaskBoard -. styles .-> css[TaskBoard.module.css]""")
    emit("decision", "State: useReducer vs Zustand", """**Chosen: `useReducer` in a custom hook**

Alternatives considered:
- Zustand: tiny and ergonomic, but adds a dependency for 3 actions
- Redux Toolkit: far too heavy for one screen
- Plain `useState` array: fine now, but the move/remove logic would scatter across components

Rationale: the state is one list with three transitions. A reducer keeps the logic testable and easy to swap for Zustand later.""")
    emit("decision", "Styling: CSS modules vs Tailwind", """**Chosen: CSS modules**

Alternatives considered:
- Tailwind: faster for big UIs, but needs PostCSS config and a build step to explain
- styled-components: runtime cost, extra dependency

Rationale: Vite supports `*.module.css` out of the box, so zero config.""")
    emit("step", "1/4 Scaffold the project")
    bash("npm create vite@latest taskboard -- --template react", """> npx
> create-vite taskboard --template react

Scaffolding project in /home/dev/projects/taskboard...

Done. Now run:

  cd taskboard
  npm install
  npm run dev
""", "Scaffold Vite React app")
    bash("cd taskboard && npm install", """added 215 packages, and audited 216 packages in 14s

41 packages are looking for funding
  run `npm fund` for details

found 0 vulnerabilities
""", "Install dependencies")
    tool("Read", {"file_path": P + "src/App.jsx"}, "     1\timport { useState } from 'react'\n     2\timport reactLogo from './assets/react.svg'\n     3\timport './App.css'\n     ...")
    emit("step", "2/4 State hook and components")
    tool("Write", {"file_path": P + "src/state/useTasks.js", "content": rd("src/state/useTasks.js")},
         {"type": "create", "filePath": P + "src/state/useTasks.js"})
    tool("Write", {"file_path": P + "src/components/TaskBoard.jsx", "content": rd("src/components/TaskBoard.jsx")},
         {"type": "create", "filePath": P + "src/components/TaskBoard.jsx"})
    tool("Write", {"file_path": P + "src/components/TaskColumn.jsx", "content": rd("src/components/TaskColumn.jsx")},
         {"type": "create", "filePath": P + "src/components/TaskColumn.jsx"})
    tool("Write", {"file_path": P + "src/components/TaskCard.jsx", "content": rd("src/components/TaskCard.jsx")},
         {"type": "create", "filePath": P + "src/components/TaskCard.jsx"})
    tool("Write", {"file_path": P + "src/components/TaskBoard.module.css", "content": rd("src/components/TaskBoard.module.css")},
         {"type": "create", "filePath": P + "src/components/TaskBoard.module.css"})
    emit("step", "3/4 Wire up App")
    tool("Grep", {"pattern": "App.css|reactLogo", "path": P + "src"}, "src/App.jsx:2:import reactLogo from './assets/react.svg'\nsrc/App.jsx:3:import './App.css'")
    tool("Edit", {"file_path": P + "src/App.jsx", "old_string": """import { useState } from 'react'
import reactLogo from './assets/react.svg'
import './App.css'

function App() {
  const [count, setCount] = useState(0)
""", "new_string": """import { useState } from 'react'
import { useTasks } from './state/useTasks'
import TaskBoard from './components/TaskBoard'

export default function App() {
  const { tasks, dispatch } = useTasks([])
  const [title, setTitle] = useState('')
""", "replace_all": False}, {"filePath": P + "src/App.jsx", "success": True})
    # parallel agents are off in this demo: the gate denies this one
    emit("note", "Considering a subagent to write tests", "Splitting test-writing to an Agent would be faster.", "detail")
    post("/control", {"parallel_allowed": False})
    tool("Agent", {"description": "Write Vitest tests for useTasks", "subagent_type": "general-purpose",
                   "prompt": "Add Vitest and write unit tests for the reducer in src/state/useTasks.js"}, {})
    emit("note", "Subagent blocked, doing it inline", "The watcher disabled parallel agents; skipping tests-in-parallel and continuing inline.", "detail")
    emit("step", "4/4 Verify the build")
    bash("cd taskboard && npm run build", """> taskboard@0.0.0 build
> vite build

vite v5.4.2 building for production...
transforming...
✓ 31 modules transformed.
rendering chunks...
computing gzip size...
dist/index.html                   0.46 kB │ gzip:  0.30 kB
dist/assets/index-DiwrgTda.css    0.93 kB │ gzip:  0.52 kB
dist/assets/index-BmK3xM1q.js   143.74 kB │ gzip: 46.21 kB
✓ built in 1.12s
""", "Production build")
    emit("done", "Taskboard built", """- Vite + React app in `taskboard/`: add, move and delete tasks across three columns
- State in `src/state/useTasks.js` (`useReducer`), styled with CSS modules
- `npm run build` succeeds (143 kB JS, 46 kB gzip)
- Subagent for tests was blocked by the watcher; no tests written yet""")
    post("/event", {"hook_event": "Stop", "session_id": SID, "cwd": CWD, "agent_id": None, "kind": "stop",
                    "detail": {"session_id": SID, "hook_event_name": "Stop", "stop_hook_active": False}})
    post("/control", {"parallel_allowed": True})


if __name__ == "__main__":
    main()
