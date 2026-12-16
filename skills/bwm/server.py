#!/usr/bin/env python3
"""bwm server: event log + SSE stream + control state + PreToolUse gate. Stdlib only."""
import argparse, json, os, queue, threading, time, datetime
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

HERE = os.path.dirname(os.path.abspath(__file__))
GATE_CAP_S = 600

lock = threading.Condition()
events = []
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
        if "step_once" in patch:
            control["step_once"] = bool(patch["step_once"])
        if "delay_ms" in patch:
            control["delay_ms"] = max(0, min(10000, int(patch["delay_ms"])))
        if "parallel_allowed" in patch:
            control["parallel_allowed"] = bool(patch["parallel_allowed"])
        if patch.get("mode") in ("full", "summary"):
            control["mode"] = patch["mode"]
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
    deadline = time.time() + GATE_CAP_S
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
    if delay:
        time.sleep(delay / 1000.0)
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
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(b)

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(n) if n else b"{}"
        try:
            return json.loads(raw or b"{}")
        except ValueError:
            return {}

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Methods", "GET,POST,OPTIONS")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):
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
        p = self.path.split("?")[0]
        d = self._body()
        if p == "/event":
            ev = broadcast(d if isinstance(d, dict) else {"kind": "note", "body": str(d)})
            self._json({"ok": True, "id": ev["id"]})
        elif p == "/control":
            self._json(set_control(d))
        elif p == "/gate":
            self._json(gate(d))
        else:
            self._json({"error": "not found"}, 404)


def main():
    global log_path
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--log-dir", default=os.path.expanduser("~/.claude/bwm-logs"))
    a = ap.parse_args()
    os.makedirs(a.log_dir, exist_ok=True)
    log_path = os.path.join(a.log_dir, datetime.date.today().isoformat() + ".jsonl")
    srv = ThreadingHTTPServer((a.host, a.port), H)
    srv.daemon_threads = True
    print("bwm viewer: http://%s:%d/  (log: %s)" % (a.host, a.port, log_path), flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
