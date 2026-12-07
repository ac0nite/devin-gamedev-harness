#!/usr/bin/env python3
"""Repo self-enforcement gate (P9): repo invariants from root AGENTS.md.

Modes:
  pre   — PreToolUse handler:
          * git commit detection (real subcommand parsing, not substring):
            runs `python3 scripts/audit.py validate`, rejects tool trailers
            in the commit message, blocks package.json "version" changes
            committed outside main;
          * pending-meta block: while a non-exempt repo file lacks .meta,
            non-process mutations are blocked (fix: `repo-gate.py make-meta`);
          * package.json "version" guard on edit/write/apply_patch outside main;
          * protected-readonly: write/edit/apply_patch/notebook_edit and
            silent exec channels (redirect, sed -i, tee, cp/mv/rm,
            git checkout/restore) on the protected surface are blocked —
            those files are the enforcement mechanism itself. Legitimate
            edits go through non-session channels (user editor) + PR review;
          * meta-readonly: manual .meta edits are blocked the same way.
  post  — PostToolUse handler: generates .meta for files touched by
          write/edit/apply_patch and sweeps the tree after mutating exec
          commands. Hook processes write .meta themselves; the
          Write(**/*.meta) deny does not apply to them.
  stop  — Stop handler: with uncommitted changes runs the pending-meta
          scan and `audit.py validate`; errors block once — a repeated
          stop (stop_hook_active) passes and only requires a pending
          report in the final answer.
  make-meta [paths] — CLI used by agent/hooks to (re)generate .meta.
  scan  — print repo files that lack .meta.
  lint-log <git-log-args> — check commit messages for forbidden trailers
          (level-5 CI duplicate of the PreToolUse commit gate).

Block reasons are actionable (REQ-05); critical handlers map internal
errors to decision:block (fail-closed, REQ-08). Decisions are logged to
.devin/process-events.jsonl — the gate's own writes go through its own
process, not tool calls, so they never hit protected-readonly.
"""

import fnmatch
import json
import os
import re
import shlex
import subprocess
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(os.environ.get("DEVIN_PROJECT_DIR") or os.getcwd()).resolve()
DEVIN_DIR = ROOT / ".devin"
STATE_PATH = DEVIN_DIR / "repo-gate-state.json"
EVENTS_PATH = DEVIN_DIR / "process-events.jsonl"
PKG_PATH = ROOT / "package.json"

AUDIT_CMD = ["python3", "scripts/audit.py", "validate"]
AUDIT_HINT = "python3 scripts/audit.py validate"
MAKEMETA_CMD = "python3 scripts/repo-gate.py make-meta"
AUDIT_TIMEOUT = 60
GIT_TIMEOUT = 10

TRAILER_RE = re.compile(
    r"Generated with|Co-Authored-By|Signed-off-by|devin\.ai", re.IGNORECASE)
VERSION_RE = re.compile(r'"version"\s*:\s*"([^"]+)"')

EXEC_WRITE_RE = re.compile(
    r"(?:^|[;&|])\s*(?:rm|mv|cp|mkdir|touch|tee|chmod|sed\s+-i|perl\s+-[^\s]*i|"
    r"git\s+(?:add|commit|apply|checkout|restore|mv|rm))\b"
    r"|(?:^|[^>])>>?(?!\s*(?:&|/dev/null))",
    re.IGNORECASE,
)
# Silent .meta modification channels (deletion via rm/mv stays allowed — it is
# loudly visible to the pending-meta scan and audit).
META_WRITE_CMD_RE = re.compile(
    r"(?:^|[;&|])\s*(?:sed\s+-i\S*|perl\s+-[^\s]*i\S*|tee|cp|mv)\s+[^;&|]*\.meta\b",
    re.IGNORECASE,
)
REDIRECT_TARGET_RE = re.compile(r"(?:^|[^>])>>?\s*([^\s;&|><]+)")
MUTATING_CMD_RE = re.compile(
    r"(?:^|[;&|])\s*(?:rm|mv|cp|mkdir|touch|tee|chmod|sed\s+-i\S*|"
    r"perl\s+-[^\s]*i\S*|git\s+(?:add|commit|apply|checkout|restore|mv|rm))\b([^;&|]*)",
    re.IGNORECASE,
)
PATCH_TARGET_RE = re.compile(
    r"^\*\*\*\s*(?:Add|Update|Delete)\s+File:\s*(\S.*?)\s*$"
    r"|^\*\*\*\s+Move\s+to:\s*(\S.*?)\s*$"
    r"|^diff --git\s+a/(\S+)\s+b/(\S+)"
    r"|^(?:---|\+\+\+)\s+[ab]/(\S+)",
    re.MULTILINE,
)

# Protected surface (P9.2): files whose modification or deletion disables or
# rewrites the gates themselves. Blocked on tool paths and on silent exec
# channels; the gate's own writes go through its own process, not tool calls.
PROTECTED_GLOBS = (
    ".devin/hooks.v1.json",
    ".devin/config*.json",
    ".devin/repo-gate-state.json",
    ".devin/process-events.jsonl",
    "scripts/repo-gate.py",
    "scripts/audit.py",
    "plugins/*/hooks.json",
    "plugins/*/hooks/*",
    ".github/workflows/*",
    ".github/CODEOWNERS",
    "CODEOWNERS",
)
PROTECTED_PATHS = (
    ".devin/hooks.v1.json",
    ".devin/config.json",
    ".devin/config.local.json",
    ".devin/repo-gate-state.json",
    ".devin/process-events.jsonl",
    "scripts/repo-gate.py",
    "scripts/audit.py",
)
# Silent-edit commands whose targets are checked against the protected
# surface. `git apply`/`patch`/`python -c` stay residual channels — the real
# boundary is level 5 (CI + CODEOWNERS), documented in the registry.
SILENT_WRITE_CMD_RE = re.compile(
    r"(?:^|[;&|])\s*(sed\s+-i\S*|perl\s+-[^\s]*i\S*|tee|cp|mv|rm|"
    r"git\s+(?:checkout|restore))\b([^;&|]*)",
    re.IGNORECASE,
)

WRITE_TOOLS = {"edit", "write", "apply_patch", "notebook_edit"}
EXEC_TOOLS = {"exec", "write_to_process"}

GIT_VALUE_FLAGS = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path"}
GIT_PREFIX_FLAGS = ("--git-dir=", "--work-tree=", "--namespace=", "--exec-path=")
GIT_NOARG_FLAGS = {
    "-p", "--paginate", "-P", "--no-pager", "--no-replace-objects",
    "--literal-pathspecs", "--glob-pathspecs", "--noglob-pathspecs",
    "--icase-pathspecs", "--no-optional-locks", "--html-path",
    "--man-path", "--info-path", "--no-lazy-fetch", "--no-advice", "--bare",
}
COMMIT_VALUE_LONG = {"--message", "--file", "--reuse-message",
                     "--reedit-message", "--template", "--cleanup",
                     "--date", "--author", "--fixup", "--squash"}


def read_payload():
    try:
        return json.load(sys.stdin)
    except Exception:
        return {}


def emit(obj):
    print(json.dumps(obj, ensure_ascii=False))


def block(reason):
    emit({"decision": "block", "reason": reason})


def utc_now():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def log_event(kind, **fields):
    rec = {"ts": utc_now(), "gate": "repo-gate", "event": kind}
    rec.update(fields)
    try:
        DEVIN_DIR.mkdir(parents=True, exist_ok=True)
        with EVENTS_PATH.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except Exception:
        pass


def load_state():
    try:
        return json.loads(STATE_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_state(state):
    try:
        DEVIN_DIR.mkdir(parents=True, exist_ok=True)
        tmp = STATE_PATH.with_suffix(".tmp")
        tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n",
                       encoding="utf-8")
        tmp.replace(STATE_PATH)
    except Exception:
        pass


def git(args, timeout=GIT_TIMEOUT):
    try:
        return subprocess.run(["git"] + args, cwd=ROOT, text=True,
                              capture_output=True, timeout=timeout)
    except Exception:
        return None


def git_out(args, timeout=GIT_TIMEOUT):
    r = git(args, timeout)
    return r.stdout.strip() if r and r.returncode == 0 else ""


def current_branch():
    return git_out(["rev-parse", "--abbrev-ref", "HEAD"]) or "HEAD"


def rel_of(path):
    """Repo-relative posix path for an absolute/relative path, or None if outside."""
    if not path:
        return None
    p = Path(str(path))
    if not p.is_absolute():
        p = ROOT / p
    try:
        return p.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return None


def meta_required(rel):
    """Whether a repo-relative file path needs a .meta (dot-components exempt)."""
    if not rel or rel.endswith(".meta"):
        return False
    return not any(part.startswith(".") for part in rel.split("/"))


def is_ignored(rel):
    r = git(["check-ignore", "-q", "--", rel])
    return bool(r and r.returncode == 0)


def meta_text(is_dir):
    body = "fileFormatVersion: 2\nguid: " + uuid.uuid4().hex + "\n"
    if is_dir:
        body += "folderAsset: yes\n"
    body += ("DefaultImporter:\n  externalObjects: {}\n  userData: \n"
             "  assetBundleName: \n  assetBundleVariant: \n")
    return body


def ensure_meta(path):
    """Create missing .meta for `path` and its repo ancestors. Returns created rels."""
    rel = rel_of(path)
    created = []
    if rel is None or not meta_required(rel) or is_ignored(rel):
        return created
    parts = rel.split("/")
    for i in range(1, len(parts)):
        drel = "/".join(parts[:i])
        if meta_required(drel) and not (ROOT / (drel + ".meta")).exists():
            (ROOT / (drel + ".meta")).write_text(meta_text(True), encoding="utf-8")
            created.append(drel + ".meta")
    target = ROOT / rel
    if target.exists() and not (ROOT / (rel + ".meta")).exists():
        (ROOT / (rel + ".meta")).write_text(meta_text(target.is_dir()), encoding="utf-8")
        created.append(rel + ".meta")
    return created


def scan_missing_meta():
    """Repo files (tracked or untracked-not-ignored) that lack .meta."""
    out = git_out(["ls-files", "-co", "--exclude-standard", "-z"], timeout=30)
    missing = []
    for rel in out.split("\0"):
        if rel and meta_required(rel) and not (ROOT / (rel + ".meta")).exists():
            missing.append(rel)
    return sorted(missing)


def _meta_edit_reason(rel):
    return (f"repo-gate: {rel} — .meta нельзя править вручную; их создаёт "
            f"только генератор: {MAKEMETA_CMD} <путь-к-файлу>. "
            "Для удаления лишнего файла удали сам файл, не его .meta.")


def protected_glob(rel):
    """The protected-surface pattern matching a repo-relative path, or None."""
    for pat in PROTECTED_GLOBS:
        if fnmatch.fnmatchcase(rel, pat):
            return pat
    return None


def _plugin_hook_paths():
    try:
        for d in sorted((ROOT / "plugins").iterdir()):
            if not d.is_dir():
                continue
            if (d / "hooks.json").exists():
                yield f"plugins/{d.name}/hooks.json"
            if (d / "hooks").is_dir():
                yield f"plugins/{d.name}/hooks"
    except Exception:
        return


def protected_ancestor(rel):
    """True if `rel` is a directory containing protected files — rm/mv of the
    directory would silently remove the gate."""
    prefix = rel.rstrip("/") + "/"
    cands = list(PROTECTED_PATHS) + list(_plugin_hook_paths()) \
        + [".github/workflows/", ".github/CODEOWNERS", "CODEOWNERS"]
    return any((p + "/").startswith(prefix) for p in cands)


def _protected_reason(rel):
    return (f"repo-gate: {rel} — protected surface, файл самого "
            "enforcement-механизма; правка/удаление внутри агентной сессии "
            "закрыты намеренно — это инвариант репозитория, а не policy. "
            "Легитимный канал: правка вне агентной сессии (редактор или "
            "терминал пользователя) + PR с review по CODEOWNERS. "
            "Срабатывание записано в .devin/process-events.jsonl.")


def _split_args(argstr):
    try:
        return [t for t in shlex.split(argstr) if not t.startswith("-")]
    except ValueError:
        return [t for t in argstr.split() if not t.startswith("-")]


def protected_exec_block(command):
    """Block reason if `command` touches the protected surface via silent
    exec channels (redirect targets are checked separately by the caller)."""
    for m in SILENT_WRITE_CMD_RE.finditer(command):
        cmd = m.group(1).split()[0].lower()
        if cmd == "git" and "--staged" in m.group(2).split():
            continue  # `git restore --staged` doesn't write the worktree
        toks = _split_args(m.group(2))
        if not toks:
            continue
        # cp writes only its destination; mv/rm write or destroy every arg.
        # For mv/rm, ancestors of protected paths count too (deleting or
        # moving a parent dir silently removes the gate).
        cands = toks[-1:] if cmd == "cp" else toks
        for t in cands:
            rel = rel_of(t)
            if not rel:
                continue
            if protected_glob(rel) or (cmd in ("mv", "rm")
                                       and protected_ancestor(rel)):
                return _protected_reason(rel)
        # `cp/mv src dir/` writes dir/basename(src) — check that target too.
        if cmd in ("cp", "mv") and len(toks) > 1:
            drel = rel_of(toks[-1])
            if drel and ((ROOT / drel).is_dir() or toks[-1].endswith("/")):
                for s in toks[:-1]:
                    cand = drel + "/" + Path(s).name
                    if protected_glob(cand):
                        return _protected_reason(cand)
    return None


def pending_block_reason(pending):
    return (
        "repo-gate: файлы без .meta: " + ", ".join(pending[:10])
        + (f" (+{len(pending) - 10})" if len(pending) > 10 else "")
        + ". Почини: " + MAKEMETA_CMD
        + " (или удали лишние файлы). .meta создаётся только генератором — вручную не править."
    )


def shell_segments(command):
    """Split a shell snippet into command segments (on ; && || | > < etc.)."""
    try:
        lex = shlex.shlex(command, posix=True, punctuation_chars="();<>|&")
        lex.whitespace_split = True
        toks = list(lex)
    except ValueError:
        return None  # unbalanced quotes etc. — caller falls back
    segs, cur = [], []
    for t in toks:
        if re.fullmatch(r"[();<>|&]+", t):
            if cur:
                segs.append(cur)
                cur = []
        else:
            cur.append(t)
    if cur:
        segs.append(cur)
    return segs


def parse_git_invocation(tokens):
    """Parse `git <global-flags> <subcommand> <args>`; return (subcommand, args, cdirs)."""
    i, cdirs = 1, []
    while i < len(tokens):
        t = tokens[i]
        if t in GIT_VALUE_FLAGS:
            if t == "-C" and i + 1 < len(tokens):
                cdirs.append(tokens[i + 1])
            i += 2
        elif t.startswith(GIT_PREFIX_FLAGS):
            i += 1
        elif t in GIT_NOARG_FLAGS or t in ("--version", "--help"):
            i += 1
        elif t == "--":
            i += 1
            break
        elif t.startswith("-"):
            i += 1  # unknown global flag: skip token (documented heuristic)
        else:
            break
    if i >= len(tokens):
        return None, [], cdirs
    return tokens[i], tokens[i + 1:], cdirs


def iter_git_invocations(command):
    """Yield (subcommand, args, repo_dir) for each git invocation in the snippet."""
    segs = shell_segments(command)
    if segs is None:
        # Unparseable shell: conservative substring fallback — gate any 'git commit'.
        if re.search(r"\bgit\b[^;&|]*\bcommit\b", command):
            yield "commit", [], ROOT
        return
    for seg in segs:
        while seg and re.match(r"^\w+=", seg[0]):
            seg = seg[1:]  # env assignments
        if not seg or Path(seg[0]).name != "git":
            continue
        sub, args, cdirs = parse_git_invocation(seg)
        repo_dir = ROOT
        if cdirs:
            base = (ROOT / cdirs[-1]).resolve()
            if cdirs[-1].startswith("/"):
                base = Path(cdirs[-1]).resolve()
            if base != ROOT and ROOT not in base.parents:
                repo_dir = base  # outside repo: gates skipped by caller
        yield sub, args, repo_dir


def parse_commit_args(args):
    out = {"messages": [], "files": [], "signoff": False, "all": False,
           "dry_run": False, "pathspecs": []}
    i, ddash = 0, False
    while i < len(args):
        t = args[i]
        if ddash:
            out["pathspecs"].append(t)
        elif t == "--":
            ddash = True
        elif t.startswith("--"):
            name, _, val = t.partition("=")
            if name == "--signoff":
                out["signoff"] = True
            elif name == "--all":
                out["all"] = True
            elif name == "--dry-run":
                out["dry_run"] = True
            elif name in COMMIT_VALUE_LONG:
                if val:
                    (out["messages"] if name == "--message" else
                     out["files"] if name == "--file" else []).append(val)
                else:
                    i += 1
                    if i < len(args):
                        if name == "--message":
                            out["messages"].append(args[i])
                        elif name == "--file":
                            out["files"].append(args[i])
        elif t.startswith("-") and t != "-":
            j = 1
            while j < len(t):
                c = t[j]
                if c == "m":
                    if j + 1 < len(t):
                        out["messages"].append(t[j + 1:])
                    else:
                        i += 1
                        if i < len(args):
                            out["messages"].append(args[i])
                    break
                if c == "F":
                    if j + 1 < len(t):
                        out["files"].append(t[j + 1:])
                    else:
                        i += 1
                        if i < len(args):
                            out["files"].append(args[i])
                    break
                if c == "a":
                    out["all"] = True
                elif c == "s":
                    out["signoff"] = True
                elif c in ("C", "c", "t", "u"):
                    if j + 1 >= len(t):
                        i += 1
                    break
                j += 1
        else:
            out["pathspecs"].append(t)
        i += 1
    return out


def pkg_version_text(path):
    try:
        m = VERSION_RE.search(Path(path).read_text(encoding="utf-8"))
        return m.group(1) if m else None
    except Exception:
        return None


def gate_commit(cargs, pending):
    """Checks for one `git commit` invocation. Returns a block reason or None."""
    if pending:
        return pending_block_reason(pending)

    if cargs["signoff"]:
        return ("repo-gate: `git commit -s/--signoff` добавляет трейлер "
                "Signed-off-by — запрещён AGENTS.md. Убери -s и повтори.")
    for msg in cargs["messages"]:
        m = TRAILER_RE.search(msg)
        if m:
            return ("repo-gate: в сообщении коммита запрещён трейлер/подпись "
                    f"'{m.group(0)}'. Убери трейлеры из -m/--message "
                    "(AGENTS.md: только содержательная часть).")
    for f in cargs["files"]:
        fp = (ROOT / f).resolve() if not os.path.isabs(f) else Path(f)
        try:
            text = fp.read_text(encoding="utf-8")
        except Exception:
            continue  # message unreadable statically — CI checks git log
        m = TRAILER_RE.search(text)
        if m:
            return ("repo-gate: файл сообщения коммита содержит запрещённый "
                    f"трейлер '{m.group(0)}' ({f}). Убери трейлеры и повтори.")

    if current_branch() != "main" and not cargs["dry_run"]:
        head_ver = git_out(["show", "HEAD:package.json"])
        head_ver = VERSION_RE.search(head_ver).group(1) if head_ver and VERSION_RE.search(head_ver) else None
        if head_ver:
            idx = git_out(["show", ":package.json"])
            idx_ver = VERSION_RE.search(idx).group(1) if idx and VERSION_RE.search(idx) else None
            work_ver = pkg_version_text(PKG_PATH)
            touched = cargs["all"] or any(
                os.path.basename(p) == "package.json" for p in cargs["pathspecs"])
            if idx_ver and idx_ver != head_ver:
                return ("repo-gate: коммит содержит изменение 'version' в "
                        f"package.json ({head_ver} -> {idx_ver}) вне ветки main. "
                        "Отмени правку version: git checkout HEAD -- package.json "
                        "— либо делай бамп в main.")
            if touched and work_ver and work_ver != head_ver:
                return ("repo-gate: коммит подхватит изменение 'version' в "
                        f"package.json ({head_ver} -> {work_ver}) вне ветки main. "
                        "Отмени правку version или не включай package.json в коммит.")

    try:
        r = subprocess.run(AUDIT_CMD, cwd=ROOT, text=True, capture_output=True,
                           timeout=AUDIT_TIMEOUT)
    except Exception as e:
        return (f"repo-gate: audit не запустился ({e!r}) — fail-closed. "
                f"Проверь вручную: {AUDIT_HINT}")
    errors = [ln[6:] for ln in r.stdout.splitlines() if ln.startswith("ERROR ")]
    if r.returncode != 0 or errors:
        shown = "; ".join(errors[:5]) or (r.stderr.strip()[:300] or "unknown")
        return ("repo-gate: audit не проходит — " + shown
                + f". Почини: {AUDIT_HINT} → исправь ERROR, затем повтори коммит.")
    return None


def exec_write_targets(command):
    targets = []
    for m in REDIRECT_TARGET_RE.finditer(command):
        t = m.group(1)
        if not t.startswith("&") and not t.startswith("/dev/"):
            targets.append(t)
    for m in MUTATING_CMD_RE.finditer(command):
        for tok in m.group(1).split():
            if not tok.startswith("-") and tok not in ("&&", "||"):
                targets.append(tok)
    return targets


def resolves_pending(command, pending):
    """True if the exec command only repairs the pending-meta set (or is read-only)."""
    if MAKEMETA_CMD.split()[-1] in command and "repo-gate" in command:
        return True
    targets = exec_write_targets(command)
    if not targets:
        return not EXEC_WRITE_RE.search(command)
    allowed = set(pending) | {p + ".meta" for p in pending}
    for t in targets:
        rel = rel_of(t)
        if rel is None:
            continue  # outside repo: not our pending problem
        if rel in allowed:
            continue
        if any(p == rel or p.startswith(rel + "/") for p in pending):
            continue  # removing/renaming an ancestor of a pending file resolves it
        if meta_required(rel) and not is_ignored(rel):
            return False
    return True


def target_paths(tool, tool_input):
    if tool == "apply_patch":
        out = []
        for text in _iter_strings(tool_input):
            for m in PATCH_TARGET_RE.finditer(text):
                out.extend(g for g in m.groups() if g)
        return out
    p = (tool_input.get("file_path") or tool_input.get("path")
         or tool_input.get("notebook_path") or "")
    return [p] if p else []


def _iter_strings(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from _iter_strings(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _iter_strings(v)


def version_block(tool, tool_input):
    """package.json 'version' guard for edit/write/apply_patch outside main."""
    if current_branch() == "main":
        return None
    cur_ver = pkg_version_text(PKG_PATH)
    if tool == "write":
        m = VERSION_RE.search(tool_input.get("content") or "")
        new = m.group(1) if m else None
        if new is None or (cur_ver and new != cur_ver):
            return _version_reason(cur_ver, new)
        return None
    if tool == "edit":
        old, new = (tool_input.get("old_string") or "",
                    tool_input.get("new_string") or "")
        if '"version"' not in old and '"version"' not in new:
            return None
        om = VERSION_RE.search(old)
        nm = VERSION_RE.search(new)
        old_v, new_v = (om.group(1) if om else None,
                        nm.group(1) if nm else None)
        if new_v and (new_v == old_v or new_v == cur_ver):
            return None
        return _version_reason(old_v or cur_ver, new_v)
    if tool == "apply_patch":
        removed, added = set(), set()
        for text in _iter_strings(tool_input):
            for ln in text.splitlines():
                if ln.startswith("-"):
                    m = VERSION_RE.search(ln[1:])
                    if m:
                        removed.add(m.group(1))
                elif ln.startswith("+"):
                    m = VERSION_RE.search(ln[1:])
                    if m:
                        added.add(m.group(1))
        if added and added != removed:
            return _version_reason(next(iter(removed), cur_ver), next(iter(added)))
    return None


def _version_reason(old_v, new_v):
    return (f"repo-gate: 'version' в package.json меняется только при мерже в "
            f"main (текущая ветка: {current_branch()}). "
            f"Правка {old_v or '?'} -> {new_v or '<удалено>'} запрещена: "
            "отмени изменение version или перенеси его в main.")


def handle_pre(payload):
    tool = payload.get("tool_name") or ""
    tool_input = payload.get("tool_input") or {}
    log_event("invoke", hook="pre", tool=tool)
    if tool in EXEC_TOOLS:
        command = (tool_input.get("command") or tool_input.get("text_input")
                   or tool_input.get("bytes_input") or "")
        workdir = tool_input.get("workdir")
        if workdir:
            try:
                wd = Path(workdir).resolve()
                if wd != ROOT and ROOT not in wd.parents:
                    return  # command runs outside this repo — not our invariants
            except Exception:
                pass
        if not command:
            return
        invocations = list(iter_git_invocations(command))
        commits = [(args, repo) for sub, args, repo in invocations
                   if sub == "commit"]
        if commits:
            pending = scan_missing_meta()
            for args, repo_dir in commits:
                if repo_dir != ROOT:
                    continue  # commit into another repo — not our invariants
                reason = gate_commit(parse_commit_args(args), pending)
                if reason:
                    log_event("block", tool=tool, invariant="commit",
                              reason=reason)
                    block(reason)
                    return
            return
        if not EXEC_WRITE_RE.search(command):
            return  # read-only command: no scan cost
        for m in REDIRECT_TARGET_RE.finditer(command):
            rel = rel_of(m.group(1))
            if not rel:
                continue
            if protected_glob(rel):
                reason = _protected_reason(rel)
                log_event("block", tool=tool, invariant="protected-readonly",
                          reason=reason)
                block(reason)
                return
            if rel.endswith(".meta"):
                reason = _meta_edit_reason(rel)
                log_event("block", tool=tool, invariant="meta-readonly",
                          reason=reason)
                block(reason)
                return
        reason = protected_exec_block(command)
        if reason:
            log_event("block", tool=tool, invariant="protected-readonly",
                      reason=reason)
            block(reason)
            return
        if META_WRITE_CMD_RE.search(command):
            reason = _meta_edit_reason("*.meta")
            log_event("block", tool=tool, invariant="meta-readonly",
                      reason=reason)
            block(reason)
            return
        pending = scan_missing_meta()
        if pending and not resolves_pending(command, pending):
            reason = pending_block_reason(pending)
            log_event("block", tool=tool, invariant="meta-coverage",
                      reason=reason)
            block(reason)
        return
    if tool not in WRITE_TOOLS:
        return
    targets = [t for t in (rel_of(p) for p in target_paths(tool, tool_input))
               if t is not None]
    for t in targets:
        if protected_glob(t):
            reason = _protected_reason(t)
            log_event("block", tool=tool, invariant="protected-readonly",
                      reason=reason)
            block(reason)
            return
        if t.endswith(".meta"):
            reason = _meta_edit_reason(t)
            log_event("block", tool=tool, invariant="meta-readonly",
                      reason=reason)
            block(reason)
            return
    pending = scan_missing_meta()
    if pending and any(meta_required(t) and not is_ignored(t) for t in targets):
        reason = pending_block_reason(pending)
        log_event("block", tool=tool, invariant="meta-coverage", reason=reason)
        block(reason)
        return
    if any(t == "package.json" for t in targets):
        reason = version_block(tool, tool_input)
        if reason:
            log_event("block", tool=tool, invariant="version-bump", reason=reason)
            block(reason)


def handle_post(payload):
    tool = payload.get("tool_name") or ""
    tool_input = payload.get("tool_input") or {}
    log_event("invoke", hook="post", tool=tool)
    created = []
    if tool in WRITE_TOOLS:
        for p in target_paths(tool, tool_input):
            try:
                created += ensure_meta(p)
            except Exception as e:
                log_event("meta-error", tool=tool, path=str(p), error=repr(e))
    elif tool in EXEC_TOOLS:
        command = (tool_input.get("command") or tool_input.get("text_input")
                   or tool_input.get("bytes_input") or "")
        if not command or not EXEC_WRITE_RE.search(command):
            return
    else:
        return
    for rel in scan_missing_meta():
        try:
            created += ensure_meta(ROOT / rel)
        except Exception as e:
            log_event("meta-error", tool=tool, path=rel, error=repr(e))
    pending = scan_missing_meta()
    save_state({"pending_meta": pending, "updated": utc_now()})
    if created:
        log_event("meta-created", tool=tool, files=created)
    if pending:
        emit({
            "hookSpecificOutput": {
                "hookEventName": "PostToolUse",
                "additionalContext": (
                    "repo-gate: файлы без .meta: " + ", ".join(pending[:10])
                    + f". Создай: {MAKEMETA_CMD} — следующие mutations "
                    "заблокированы до появления .meta."),
            }
        })


def handle_stop(payload):
    """Stop gate: with uncommitted changes, pending-meta and `audit.py
    validate` must be clean. Blocks once; a repeated stop passes and only
    requires the pending report promised in the first block reason."""
    log_event("invoke", hook="stop")
    if payload.get("stop_hook_active"):
        log_event("stop-skip",
                  note="stop_hook_active: повторный stop не блокируется")
        return
    dirty = git_out(["status", "--porcelain"], timeout=15)
    if not dirty:
        return
    pending = scan_missing_meta()
    if pending:
        reason = (
            "repo-gate: незакоммиченные изменения и файлы без .meta: "
            + ", ".join(pending[:10])
            + (f" (+{len(pending) - 10})" if len(pending) > 10 else "")
            + f". Почини: {MAKEMETA_CMD} (или удали лишние файлы) и завершай "
            "снова. Это одноразовый stop-gate: повторное завершение не "
            "блокируется, но pending обязан быть в финальном ответе.")
        log_event("block", hook="stop", invariant="meta-coverage",
                  reason=reason)
        block(reason)
        return
    try:
        r = subprocess.run(AUDIT_CMD, cwd=ROOT, text=True, capture_output=True,
                           timeout=AUDIT_TIMEOUT)
    except Exception as e:
        reason = (f"repo-gate: stop — audit не запустился ({e!r}) — "
                  f"fail-closed. Проверь вручную: {AUDIT_HINT}")
        log_event("block", hook="stop", invariant="audit", reason=reason)
        block(reason)
        return
    errors = [ln[6:] for ln in r.stdout.splitlines() if ln.startswith("ERROR ")]
    if r.returncode != 0 or errors:
        shown = "; ".join(errors[:5]) or (r.stderr.strip()[:300] or "unknown")
        reason = ("repo-gate: stop при незакоммиченных изменениях — audit "
                  f"находит ошибки: {shown}. Почини ({AUDIT_HINT}), закоммить "
                  "или откати изменения и завершай снова. Повторное "
                  "завершение не блокируется, но pending обязан быть в "
                  "финальном ответе.")
        log_event("block", hook="stop", invariant="audit", reason=reason)
        block(reason)


def lint_log(args):
    """`lint-log <git-log-args>` — forbidden trailers in commit messages
    (level-5 CI duplicate of the PreToolUse commit gate)."""
    r = git(["log", "--format=%H"] + list(args), timeout=60)
    if not r or r.returncode != 0:
        detail = (r.stderr.strip()[:200] if r else "git not available")
        print(f"ERROR lint-log: git log failed: {detail}")
        return 1
    shas = [ln for ln in r.stdout.splitlines() if ln.strip()]
    bad = []
    for sha in shas:
        msg = git_out(["log", "-1", "--format=%B", sha], timeout=15)
        m = TRAILER_RE.search(msg)
        if m:
            bad.append((sha[:12], m.group(0)))
    for sha, tok in bad:
        print(f"ERROR {sha}: запрещённый трейлер '{tok}' в сообщении коммита")
    print(f"lint-log: {len(shas)} commits, {len(bad)} violations")
    return 1 if bad else 0


def make_meta(paths):
    rels = [rel_of(p) for p in paths] if paths else scan_missing_meta()
    created = []
    for rel in rels:
        if rel is None:
            continue
        try:
            created += ensure_meta(ROOT / rel)
        except Exception as e:
            print(f"ERROR {rel}: {e!r}")
            return 1
    for c in created:
        print("created " + c)
    if not created:
        print("nothing to do")
    return 0


def main():
    if len(sys.argv) > 1 and sys.argv[1] in ("make-meta", "scan", "lint-log"):
        if sys.argv[1] == "scan":
            for rel in scan_missing_meta():
                print(rel)
            return 0
        if sys.argv[1] == "lint-log":
            return lint_log(sys.argv[2:])
        return make_meta(sys.argv[2:])
    event = sys.argv[1] if len(sys.argv) > 1 else ""
    try:
        payload = read_payload()
        if event == "pre":
            handle_pre(payload)
        elif event == "post":
            handle_post(payload)
        elif event == "stop":
            handle_stop(payload)
    except Exception as e:
        log_event("gate-error", hook=event, error=repr(e))
        if event == "pre":
            block(f"repo-gate: ошибка гейта ({e!r}) — fail-closed. "
                  f"Проверь: {MAKEMETA_CMD}; {AUDIT_HINT}")
        else:
            emit({"hookSpecificOutput": {
                "hookEventName": "PostToolUse",
                "additionalContext": f"repo-gate: ошибка post-хука ({e!r}); "
                                     f"проверь .meta вручную: {MAKEMETA_CMD}"}})
    return 0


if __name__ == "__main__":
    sys.exit(main() or 0)
