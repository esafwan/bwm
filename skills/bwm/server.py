#!/usr/bin/env python3
"""bwm server: event log + SSE stream + control state + PreToolUse gate. Stdlib only."""
import argparse, json, os, queue, socket, sys, threading, time, datetime
from collections import deque
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

HERE = os.path.dirname(os.path.abspath(__file__))
GATE_CAP_S = 590  # must stay under hook.py's 610s socket timeout
ALLOWED_HOSTS = None  # None = any Host (only with --i-know-this-is-unsafe on non-loopback)

lock = threading.Condition()
events = deque(maxlen=5000)
subs = []
control = {"paused": False, "step_once": False, "delay_ms": 0,
           "parallel_allowed": True, "mode": "full"}
next_id = 1
log_path = None


def broadcast(ev):
    """Store, persist, and fan out an event. Caller must not hold `lock`."""
    global next_id
    with lock:
        ev = dict(ev)
        ev["id"] = next_id
        next_id += 1
        ev["ts"] = time.time()
        events.append(ev)
        targets = list(subs)
    try:
        with open(log_path, "a") as f:
            f.write(json.dumps(ev) + "\n")
    except OSError:
        pass
    for q in targets:
        q.put(ev)
    return ev


def set_control(patch):
    with lock:
        if "paused" in patch:
            control["paused"] = bool(patch["paused"])
        if "delay_ms" in patch:
            control["delay_ms"] = max(0, min(10000, int(patch["delay_ms"])))
        if "parallel_allowed" in patch:
            control["parallel_allowed"] = bool(patch["parallel_allowed"])
        if patch.get("mode") in ("full", "summary"):
            control["mode"] = patch["mode"]
        if "step_once" in patch:
            control["step_once"] = bool(patch["step_once"])
        if not control["paused"]:
            control["step_once"] = False  # a step is only meaningful while paused
        snap = dict(control)
        lock.notify_all()
    broadcast({"kind": "control", "control": snap})
    return snap


def gate(tool_ev):
    name = tool_ev.get("tool_name", "")
    with lock:
        if name in ("Agent", "Task") and not control["parallel_allowed"]:
            deny = True
        else:
            deny = False
    if deny:
        reason = "bwm: parallel agents are disabled by the human watcher. Do the work inline."
        broadcast({"kind": "gate_deny", "tool_name": name, "reason": reason})
        return {"decision": "deny", "reason": reason}
    waited = False
    start = time.time()
    deadline = start + GATE_CAP_S
    with lock:
        while control["paused"] and not control["step_once"]:
            if not waited:
                waited = True
                lock.release()
                try:
                    broadcast({"kind": "gate_wait", "tool_name": name,
                               "tool_input": tool_ev.get("tool_input")})
                finally:
                    lock.acquire()
                continue
            left = deadline - time.time()
            if left <= 0:
                break
            lock.wait(min(left, 5))
        if control["paused"] and control["step_once"]:
            control["step_once"] = False
        delay = control["delay_ms"]
    if waited:
        broadcast({"kind": "gate_release", "tool_name": name})
    left = deadline - time.time()
    if delay and left > 0:
        time.sleep(min(delay / 1000.0, left))
    # Re-check parallel flag after waiting (human may have toggled it).
    with lock:
        if name in ("Agent", "Task") and not control["parallel_allowed"]:
            reason = "bwm: parallel agents are disabled by the human watcher."
            return {"decision": "deny", "reason": reason}
    return {"decision": "allow"}


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def _json(self, obj, code=200):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(n) if n else b"{}"
        try:
            return json.loads(raw or b"{}")
        except ValueError:
            return {}

    def _host_ok(self):
        if ALLOWED_HOSTS is None:
            return True
        return (self.headers.get("Host") or "").lower() in ALLOWED_HOSTS

    def _guard(self, post=False):
        """DNS-rebinding / CSRF protection. Returns True if the request may proceed."""
        if not self._host_ok():
            self._json({"error": "forbidden host"}, 403)
            return False
        if post:
            origin = self.headers.get("Origin")
            if origin is not None and origin != "http://" + (self.headers.get("Host") or ""):
                self._json({"error": "forbidden origin"}, 403)
                return False
            ct = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
            if ct != "application/json":
                self._json({"error": "content-type must be application/json"}, 415)
                return False
        return True

    def do_OPTIONS(self):
        # No CORS: cross-origin access is not supported.
        self.send_response(204)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):
        if not self._guard():
            return
        p = self.path.split("?")[0]
        if p in ("/", "/index.html"):
            try:
                b = open(os.path.join(HERE, "viewer.html"), "rb").read()
            except OSError:
                return self._json({"error": "viewer.html missing"}, 500)
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)
        elif p == "/control":
            with lock:
                self._json(dict(control))
        elif p == "/stream":
            self.stream()
        else:
            self._json({"error": "not found"}, 404)

    def stream(self):
        q = queue.Queue()
        with lock:
            backlog = list(events)
            subs.append(q)
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True
        try:
            for ev in backlog:
                self.wfile.write(("data: %s\n\n" % json.dumps(ev)).encode())
            self.wfile.flush()
            last = backlog[-1]["id"] if backlog else 0
            while True:
                try:
                    ev = q.get(timeout=15)
                    if ev["id"] <= last:
                        continue
                    self.wfile.write(("data: %s\n\n" % json.dumps(ev)).encode())
                except queue.Empty:
                    self.wfile.write(b": ping\n\n")
                self.wfile.flush()
        except (OSError, ValueError):
            pass
        finally:
            with lock:
                if q in subs:
                    subs.remove(q)

    def do_POST(self):
        if not self._guard(post=True):
            return
        p = self.path.split("?")[0]
        d = self._body()
        if p == "/event":
            ev = broadcast(d if isinstance(d, dict) else {"kind": "note", "body": str(d)})
            self._json({"ok": True, "id": ev["id"]})
        elif p == "/control":
            if not isinstance(d, dict):
                return self._json({"error": "body must be a JSON object"}, 400)
            try:
                if "delay_ms" in d:
                    d["delay_ms"] = int(d["delay_ms"])
            except (TypeError, ValueError, OverflowError):
                return self._json({"error": "bad delay_ms"}, 400)
            self._json(set_control(d))
        elif p == "/gate":
            self._json(gate(d if isinstance(d, dict) else {}))
        else:
            self._json({"error": "not found"}, 404)


def main():
    global log_path
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--log-dir", default=os.path.expanduser("~/.claude/bwm-logs"))
    ap.add_argument("--i-know-this-is-unsafe", action="store_true",
                    help="allow binding to a non-loopback host (exposes an unauthenticated control plane)")
    a = ap.parse_args()
    global ALLOWED_HOSTS
    if a.host in ("127.0.0.1", "localhost", "::1"):
        ALLOWED_HOSTS = {"%s:%d" % (h, a.port) for h in ("127.0.0.1", "localhost", "[::1]")}
    elif not a.i_know_this_is_unsafe:
        sys.stderr.write("bwm: refusing to bind to non-loopback host %r. The server has NO authentication;\n"
                         "anyone who can reach it can read your tool calls and control Claude.\n"
                         "Pass --i-know-this-is-unsafe to override.\n" % a.host)
        sys.exit(2)
    else:
        sys.stderr.write("!" * 70 + "\nWARNING: bwm is bound to %s with NO authentication and no Host/Origin\n"
                         "protection. Anyone on the network can read your tool calls and gate Claude.\n" % a.host
                         + "!" * 70 + "\n")
    os.makedirs(a.log_dir, exist_ok=True)
    log_path = os.path.join(a.log_dir, datetime.date.today().isoformat() + ".jsonl")
    if ":" in a.host:
        ThreadingHTTPServer.address_family = socket.AF_INET6
    srv = ThreadingHTTPServer((a.host, a.port), H)
    srv.daemon_threads = True
    print("bwm viewer: http://%s:%d/  (log: %s)" % (a.host, a.port, log_path), flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
