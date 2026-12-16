#!/usr/bin/env python3
"""Claude Code hook bridge: hook.py <EventName>. Never breaks Claude if the viewer is down."""
import json, os, socket, sys, http.client
from urllib.parse import urlparse

URL = os.environ.get("BWM_URL", "http://127.0.0.1:8765")
MAXF = 4096
MAX_PAYLOAD = 64 * 1024


def trunc(v, n=MAXF):
    if isinstance(v, str):
        return v if len(v) <= n else v[:n] + "...[truncated %d]" % (len(v) - n)
    if isinstance(v, (dict, list)):
        s = json.dumps(v, default=str)
        if len(s) <= n:
            return v
        if isinstance(v, dict):
            return {k: trunc(x, n) for k, x in v.items()}
        return s[:n] + "...[truncated]"
    return v


LOOPBACK = ("127.0.0.1", "localhost", "::1")


def post(path, obj, timeout):
    u = urlparse(URL)
    if u.hostname not in LOOPBACK:
        raise ValueError("BWM_URL must be a loopback address")
    c = http.client.HTTPConnection(u.hostname, u.port or 80, timeout=0.5)
    c.connect()  # fast fail when server is down
    c.sock.settimeout(timeout)
    b = json.dumps(obj, default=str).encode()
    c.request("POST", path, b, {"Content-Type": "application/json"})
    r = c.getresponse()
    data = r.read()
    c.close()
    return json.loads(data or b"{}")


def main():
    ev = sys.argv[1] if len(sys.argv) > 1 else ""
    try:
        d = json.load(sys.stdin)
    except Exception:
        d = {}
    base = {"hook_event": ev, "session_id": d.get("session_id"), "cwd": d.get("cwd"),
            "agent_id": d.get("agent_id")}
    try:
        if ev == "PreToolUse":
            tin = d.get("tool_input")
            r = post("/gate", {**base, "tool_name": d.get("tool_name"),
                               "tool_input": trunc(tin, MAXF), "tool_use_id": d.get("tool_use_id")}, 610)
            if r.get("decision") == "deny":
                print(json.dumps({"hookSpecificOutput": {
                    "hookEventName": "PreToolUse", "permissionDecision": "deny",
                    "permissionDecisionReason": r.get("reason", "denied by bwm")}}))
            return
        kind = {"PostToolUse": "tool", "UserPromptSubmit": "prompt", "Stop": "stop",
                "SubagentStop": "stop", "SubagentStart": "subagent_start"}.get(ev, "note")
        out = {**base, "kind": kind}
        if kind == "tool":
            out.update(tool_name=d.get("tool_name"), tool_input=trunc(d.get("tool_input"), MAXF),
                       tool_response=trunc(d.get("tool_response"), MAXF), tool_use_id=d.get("tool_use_id"))
        elif kind == "prompt":
            out["prompt"] = trunc(d.get("prompt", ""), MAXF)
        else:
            out["detail"] = trunc({k: v for k, v in d.items() if k not in ("transcript_path",)}, MAXF)
        if len(json.dumps(out, default=str)) > MAX_PAYLOAD:
            for k in ("detail", "tool_response", "tool_input", "prompt"):
                if k in out:
                    out[k] = trunc(json.dumps(out[k], default=str), 8192)
            if len(json.dumps(out, default=str)) > MAX_PAYLOAD:
                out = {k: out[k] for k in ("hook_event", "session_id", "kind", "tool_name") if k in out}
                out["truncated"] = True
        post("/event", out, 5)
    except Exception:
        pass  # server down / slow: never interfere


if __name__ == "__main__":
    main()
    sys.exit(0)
