#!/usr/bin/env python3
"""install_hooks.py install|uninstall|status : manage bwm hooks in ./.claude/settings.local.json"""
import json, os, shlex, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOOK = os.path.join(ROOT, "plugin", "skills", "bwm", "hook.py")
MARKS = ("bwm/", "build-watch/")  # current and legacy install locations
EVENTS = {"PreToolUse": ("*", 620), "PostToolUse": ("*", 10), "UserPromptSubmit": (None, 10),
          "Stop": (None, 10), "SubagentStop": (None, 10), "SubagentStart": (None, 10)}
path = os.path.join(os.getcwd(), ".claude", "settings.local.json")


def load():
    if os.path.exists(path):
        with open(path) as f:
            t = f.read().strip()
        return json.loads(t) if t else {}
    return {}


def ours(g):
    return any("hook.py" in c and any(m in c for m in MARKS) for c in (h.get("command", "") for h in g.get("hooks", [])))


def strip(cfg):
    n = 0
    hooks = cfg.get("hooks", {})
    for ev in list(hooks):
        keep = [g for g in hooks[ev] if not ours(g)]
        n += len(hooks[ev]) - len(keep)
        if keep:
            hooks[ev] = keep
        else:
            del hooks[ev]
    if "hooks" in cfg and not cfg["hooks"]:
        del cfg["hooks"]
    return n


def save(cfg):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        json.dump(cfg, f, indent=2)
        f.write("\n")


cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
cfg = load()
if cmd == "install":
    strip(cfg)
    for ev, (matcher, to) in EVENTS.items():
        g = {"hooks": [{"type": "command", "command": "python3 %s %s" % (shlex.quote(HOOK), ev), "timeout": to}]}
        if matcher:
            g["matcher"] = matcher
        cfg.setdefault("hooks", {}).setdefault(ev, []).append(g)
    save(cfg)
    print("installed bwm hooks into", path)
elif cmd == "uninstall":
    n = strip(cfg)
    if os.path.exists(path):
        save(cfg)
    print("removed %d bwm hook group(s) from %s" % (n, path))
elif cmd == "status":
    on = sorted(ev for ev, gs in cfg.get("hooks", {}).items() if any(ours(g) for g in gs))
    print("installed: " + ", ".join(on) if on else "not installed", "(%s)" % path)
else:
    sys.exit("usage: install_hooks.py install|uninstall|status")
