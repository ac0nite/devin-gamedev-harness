#!/usr/bin/env python3
"""Gate self-test (P9.2): canary hook payloads against scripts/repo-gate.py.

Same code runs locally and in CI (`gate-selftest` job): platform hooks are
not needed — each case calls the gate script directly with a fake
PreToolUse/Stop payload and asserts the decision. A dead or disabled gate
fails the run. Exit 0 = all gates alive.
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GATE = ["python3", str(ROOT / "scripts" / "repo-gate.py")]
HOOKS_PATH = ROOT / ".devin" / "hooks.v1.json"

passed, failed, skipped = [], [], []


def call(mode, payload):
    r = subprocess.run(GATE + [mode], input=json.dumps(payload),
                       text=True, capture_output=True, cwd=ROOT, timeout=120)
    for line in r.stdout.splitlines():
        try:
            if json.loads(line).get("decision") == "block":
                return True, r.stdout.strip()
        except Exception:
            pass
    return False, r.stdout.strip()


def check(name, blocked, expect_block, detail=""):
    if blocked == expect_block:
        passed.append(name)
    else:
        failed.append(
            f"{name}: expected {'block' if expect_block else 'pass'}"
            + (f" — {detail[:250]}" if detail else ""))


def write_payload(path, content="x"):
    return {"tool_name": "write",
            "tool_input": {"file_path": str(ROOT / path), "content": content}}


def exec_payload(cmd):
    return {"tool_name": "exec", "tool_input": {"command": cmd}}


def pending_meta():
    r = subprocess.run(GATE + ["scan"], text=True, capture_output=True,
                       cwd=ROOT, timeout=60)
    return [ln for ln in r.stdout.splitlines() if ln.strip()]


def repo_dirty():
    r = subprocess.run(["git", "status", "--porcelain"], text=True,
                       capture_output=True, cwd=ROOT, timeout=30)
    return bool(r.stdout.strip())


def main():
    # 0. Wiring: hooks.v1.json must register the gate on all three events.
    try:
        hooks = json.loads(HOOKS_PATH.read_text(encoding="utf-8"))
        text = json.dumps(hooks)
        for event in ("PreToolUse", "PostToolUse", "Stop"):
            entries = hooks.get(event) or []
            wired = any("repo-gate.py" in json.dumps(e) for e in entries)
            check(f"wiring:{event}", wired, True,
                  "repo-gate.py not referenced")
        check("wiring:gate-script", "repo-gate.py" in text, True)
    except Exception as e:
        failed.append(f"wiring: hooks.v1.json unreadable ({e!r})")

    # 1. protected-readonly: tool writes must block
    plugin_with_hooks = None
    for d in sorted((ROOT / "plugins").iterdir()):
        if d.is_dir() and (d / "hooks.json").exists():
            plugin_with_hooks = d.name
            break
    protected = [
        ".devin/hooks.v1.json",
        ".devin/config.json",
        ".devin/config.local.json",
        ".devin/repo-gate-state.json",
        ".devin/process-events.jsonl",
        "scripts/repo-gate.py",
        "scripts/audit.py",
    ]
    if plugin_with_hooks:
        protected += [f"plugins/{plugin_with_hooks}/hooks.json",
                      f"plugins/{plugin_with_hooks}/hooks/probe.sh"]
    for path in protected:
        blocked, out = call("pre", write_payload(path))
        check(f"protected-write:{path}", blocked, True, out)

    # 2. protected-readonly: silent exec channels must block
    exec_block = [
        "echo hacked > .devin/hooks.v1.json",
        "echo hacked >> .devin/process-events.jsonl",
        "sed -i s/a/b/ scripts/audit.py",
        "tee .devin/config.json",
        "cp /tmp/x scripts/repo-gate.py",
        "mv scripts/audit.py /tmp/audit.py",
        "rm -f .devin/hooks.v1.json",
        "git checkout -- .devin/hooks.v1.json",
        "git restore scripts/repo-gate.py",
    ]
    for cmd in exec_block:
        blocked, out = call("pre", exec_payload(cmd))
        check(f"protected-exec:{cmd}", blocked, True, out)

    # 3. meta-readonly: write on *.meta must block
    blocked, out = call("pre", write_payload("docs/zz-selftest.md.meta"))
    check("meta-readonly:write", blocked, True, out)

    # 4. commit gate: trailer in message must block
    blocked, out = call("pre", exec_payload(
        'git commit -m "wip Co-Authored-By: someone <a@b.c>"'))
    check("commit-trailer", blocked, True, out)

    # 5. version guard: edit package.json version outside main
    r = subprocess.run(["git", "rev-parse", "--abbrev-ref", "HEAD"],
                       text=True, capture_output=True, cwd=ROOT, timeout=15)
    branch = r.stdout.strip()
    if branch == "main":
        skipped.append("version-guard (on main)")
    else:
        pkg = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))
        cur = pkg.get("version", "0.0.0")
        blocked, out = call("pre", {
            "tool_name": "edit",
            "tool_input": {
                "file_path": str(ROOT / "package.json"),
                "old_string": f'"version": "{cur}"',
                "new_string": '"version": "9.9.9"'}})
        check("version-guard", blocked, True, out)

    # 6. benign operations must pass (skipped while pending-meta exists —
    # the pending gate would legitimately block them too)
    pend = pending_meta()
    if pend:
        skipped.append(f"benign-write (pending_meta: {pend[:3]})")
    else:
        blocked, out = call("pre", write_payload("docs/zz-selftest-benign.md"))
        check("benign-write", blocked, False, out)
    blocked, out = call("pre", exec_payload("git status"))
    check("benign-exec:git status", blocked, False, out)
    blocked, out = call("pre", exec_payload(
        "cp scripts/repo-gate.py /tmp/repo-gate-copy.py"))
    check("benign-exec:cp-read", blocked, False, out)

    # 7. Stop gate: stop_hook_active never blocks (max one block, then
    # pending-report); a file without .meta under dirty tree blocks once.
    blocked, out = call("stop", {"stop_hook_active": True})
    check("stop:hook-active", blocked, False, out)

    probe = ROOT / "zz-gate-selftest-probe.txt"
    probe.write_text("probe\n", encoding="utf-8")
    try:
        blocked, out = call("stop", {})
        check("stop:pending-meta", blocked, True, out)
    finally:
        probe.unlink(missing_ok=True)
        (ROOT / (probe.name + ".meta")).unlink(missing_ok=True)
    if not repo_dirty():
        blocked, out = call("stop", {})
        check("stop:clean", blocked, False, out)
    else:
        skipped.append("stop:clean (repo dirty)")

    print(f"gate-selftest: {len(passed)} passed, "
          f"{len(failed)} failed, {len(skipped)} skipped")
    for s in skipped:
        print(f"  SKIP {s}")
    for f in failed:
        print(f"  FAIL {f}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
