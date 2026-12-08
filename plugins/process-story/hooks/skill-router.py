#!/usr/bin/env python3
"""skill activation router (P2) — deterministic routing of enabled skills.

Modes (argv):
  session-scan — scan the consuming project (Packages/manifest.json,
    packages-lock.json, *.asmdef, vendored dirs, file types, using-
    namespaces, symbols) and write .devin/skill-activation.json:
    active routes, conflict winners, reasons, disabled alternatives.
    Prints human-readable summary lines for session-start.sh.
  route — UserPromptSubmit handler. Maps the prompt (+ process-gate
    verdict) onto project routes and injects 1-3 compressed mandatory
    guidance blocks (activation.guidance from SKILL.md frontmatter —
    deterministic source; each block ≤ ~15 lines) via
    hookSpecificOutput. Full knowledge still requires invoking the
    skill — the block states the mandatory minimum + pointer.
  check-paths — PreToolUse handler on edit/write/apply_patch/exec. Real
    file paths and symbols activate routes without words in the prompt
    (.uxml -> UI Toolkit, Assets/**/Net -> netcode routes). Also records
    full skill invocations when the `skill` tool is observed.
  lint — validate activation frontmatter of every skill (class enum,
    list fields, conflicts -> existing plugins, guidance size). Exit 1
    on errors; part of the selftest so dead fields cannot spread.

Router output is advisory injection: a router failure degrades to a
warning, never a block — blocking gates live in process-gate.py.

States in .devin/process-events.jsonl (gate=skill-router):
  not-relevant | route-matched | guidance-injected | full-invoked |
  telemetry-unavailable. Skill-invocation observability: hooks.json
  PreToolUse matcher containing `skill` makes `skill` tool calls
  observable (full-invoked evidence). Until the first call is seen the
  status is `pending`; a matcher without `skill` is reported as
  `telemetry-unavailable` — enforced outcome is the injected guidance
  and the recorded evidence, not a faked invocation.
"""

import importlib.util
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(os.environ.get("DEVIN_PROJECT_DIR") or os.getcwd()).resolve()
DEVIN_DIR = ROOT / ".devin"
ACTIVATION_PATH = DEVIN_DIR / "skill-activation.json"
EVENTS_PATH = DEVIN_DIR / "process-events.jsonl"
HOOKS_DIR = Path(__file__).resolve().parent
PLUGIN_DIR = HOOKS_DIR.parent                 # plugins/<plugin>
PLUGINS_ROOT = PLUGIN_DIR.parent              # plugins/
HOOKS_JSON = Path(os.environ.get("SKILL_ROUTER_HOOKS_JSON")
                  or PLUGIN_DIR / "hooks.json")

# Shared helpers — single source for the schema-subset validator,
# path/tool-target parsing and the classify verdict (process-gate.py).
_spec = importlib.util.spec_from_file_location(
    "process_gate", HOOKS_DIR / "process-gate.py")
_pg = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_pg)

_schema_errors = _pg._schema_errors
_load_schema = _pg._load_schema
utc_now = _pg.utc_now
tool_targets = _pg.tool_targets
exec_write_targets = _pg.exec_write_targets
EXEC_WRITE_RE = _pg.EXEC_WRITE_RE
_rel = _pg._rel
_iter_strings = _pg._iter_strings
classify = _pg.classify
find_overrides = _pg.find_overrides

MAX_INJECTIONS = 3
MAX_GUIDANCE_LINES = 15
MAX_SCAN_FILES = 4000
MAX_CS_SCAN = 400
MAX_USINGS = 60
MAX_DIRS_REPORT = 40

ACTIVATION_CLASSES = ("enforced", "routed", "manual", "reference", "dormant")
LIST_FIELDS = ("task_types", "packages", "namespaces", "path_patterns",
               "symbols", "conflicts", "negative_triggers", "guidance")
PROJECT_FIELDS = ("packages", "namespaces", "path_patterns", "symbols")
SKIP_DIRS = {"obj", "bin", "Library", "Temp", "Logs", "log", "node_modules",
             ".git", ".devin", "Build", "Builds"}
EVIDENCE_STRENGTH = {"package": 3, "vendored": 3, "asmdef": 3,
                     "namespace": 3, "path": 2, "symbol": 2, "task": 0}
EXEC_TOOLS = {"exec", "write_to_process"}

# Deterministic prompt -> task_types dictionary.
TASK_TYPE_RES = {
    "implementation": re.compile(
        r"(реализ|implement|созда\w*|creat\w*|добав|\badd\b|напиш\w*|"
        r"writ\w*|сдела\w*|mak\w*|build\w*|собер\w*|исправ\w*|fix\w*|"
        r"внедр\w*|scaffold)"),
    "refactor": re.compile(r"(рефактор|refactor|перепиш\w*|rewrit\w*|"
                           r"миграц\w*|migrat\w*)"),
    "architecture": re.compile(r"(архитект|проектир|design|gdd|tdd|стори|"
                               r"этап|story|спроект)"),
    "networking": re.compile(
        r"(netcode|network\w*|multiplayer|мультиплеер|сетев|syncvar|\brpc\b|"
        r"replicat|mirror|fish-?net|photon|lag\s*comp|interpolat)"),
    "serialization": re.compile(
        r"(сериализ\w*|serializ\w*|binary|protobuf|memorypack|messagepack|"
        r"binarywriter)"),
    "save-system": re.compile(r"(сейв\w*|save\w*|сохранени\w*|persist\w*)"),
    "ui": re.compile(
        r"(\bui\b|\bux\b|uxml|\buss\b|canvas|layout|интерфейс|экран\w*|"
        r"кнопк\w*|button|меню|menu|hud\b|префаб\w*\s+ui)"),
    "input": re.compile(r"(input|ввод|геймпад|gamepad|клавиатур|keyboard|"
                        r"мыш|mouse|control\s*scheme)"),
    "composition": re.compile(r"(\bdi\b|inject\w*|vcontainer|zenject|"
                              r"dependency|зависимост|composition|lifetime)"),
    "debug": re.compile(r"(баг|bug|почему|why\b|trace|расслед|отлад|debug|"
                        r"crash|падени|падает|десинк|desync)"),
    "testing": re.compile(r"(тест\w*|test\w*|verify|проверк|coverage|"
                          r"mutation)"),
    "review": re.compile(r"(ревью|review|аудит|audit)"),
    "docs": re.compile(r"(документ\w*|документац\w*|спецификац\w*|\bdocs?\b|"
                       r"readme|тест-?план|спринт)"),
    "design": re.compile(r"(дизайн|design|gdd|tdd|механик\w*|баланс)"),
    "deploy": re.compile(r"(деплой|deploy|hosting|хостинг|docker|"
                         r"выделенн\w*\s*сервер|dedicated)"),
    "perf": re.compile(r"(производительн\w*|perf|оптимиз\w*|optimiz\w*|"
                       r"lag\b|лаг\w*|jitter|bandwidth|fps\b|пинг|latency)"),
    "migration": re.compile(r"(миграц\w*|migrat\w*|устарев\w*|deprecated|"
                            r"unet\b)"),
    "scaffold": re.compile(r"(scaffold|скаффолд|каркас|заготовк\w*)"),
}


def emit(obj):
    print(json.dumps(obj, ensure_ascii=False))


def context(event_name, text):
    emit({"hookSpecificOutput": {
        "hookEventName": event_name,
        "additionalContext": text,
    }})


def log_event(kind, **fields):
    rec = {
        "ts": utc_now(),
        "gate": "skill-router",
        "event": kind,
        "hook": fields.pop("hook", None),
        "session_id": fields.pop("session_id", None),
        "prompt_id": fields.pop("prompt_id", None),
        "tool_name": fields.pop("tool_name", fields.pop("tool", None)),
        "decision": fields.pop("decision", None),
        "reason": fields.pop("reason", None),
        "matched_invariant": fields.pop(
            "matched_invariant", fields.pop("invariant", None)),
        "fail_open_error": fields.pop(
            "fail_open_error", fields.pop("error", None)),
    }
    rec.update({k: v for k, v in fields.items() if v is not None})
    try:
        DEVIN_DIR.mkdir(parents=True, exist_ok=True)
        with EVENTS_PATH.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except Exception:
        pass


# --- SKILL.md frontmatter (YAML subset) ------------------------------------

def _yaml_scalar(v):
    v = v.strip()
    if v.startswith("[") and v.endswith("]"):
        inner = v[1:-1].strip()
        return [x.strip().strip("\"'") for x in inner.split(",")
                if x.strip()]
    low = v.lower()
    if low in ("true", "false"):
        return low == "true"
    try:
        return int(v)
    except ValueError:
        pass
    if len(v) >= 2 and v[0] in "\"'" and v[-1] == v[0]:
        return v[1:-1]
    return v


def parse_frontmatter(text):
    """(meta, body). YAML subset: scalars, [inline] lists, '- item' lists,
    folded '>' scalars and one level of nested maps (activation: block)."""
    if not text.startswith("---"):
        return {}, text
    lines = text.split("\n")
    if lines[0].strip() != "---":
        return {}, text
    end = next((i for i in range(1, len(lines))
                if lines[i].strip() == "---"), None)
    if end is None:
        return {}, text

    def next_meaningful(idx):
        for j in range(idx, end):
            if lines[j].strip() and not lines[j].strip().startswith("#"):
                return j
        return None

    root = {}
    stack = [(-1, root)]
    i = 1
    while i < end:
        ln = lines[i]
        s = ln.strip()
        i += 1
        if not s or s.startswith("#"):
            continue
        indent = len(ln) - len(ln.lstrip())
        while len(stack) > 1 and indent <= stack[-1][0]:
            stack.pop()
        parent = stack[-1][1]
        m = re.match(r"^-\s+(.*)$", s)
        if m:
            if isinstance(parent, list):
                parent.append(_yaml_scalar(m.group(1)))
            continue
        m = re.match(r"^([\w.-]+)\s*:\s*(.*)$", s)
        if not m or not isinstance(parent, dict):
            continue
        key, val = m.group(1), m.group(2).strip()
        if val in (">", "|", ">-", "|-", ">+", "|+"):
            buf, j = [], next_meaningful(i)
            while j is not None and j < end:
                ind = len(lines[j]) - len(lines[j].lstrip())
                if ind <= indent:
                    break
                buf.append(lines[j].strip())
                i = j + 1
                j = next_meaningful(i)
            parent[key] = " ".join(buf)
            continue
        if val:
            parent[key] = _yaml_scalar(val)
            continue
        j = next_meaningful(i)
        container = ""
        if j is not None:
            nindent = len(lines[j]) - len(lines[j].lstrip())
            if nindent > indent:
                container = [] if lines[j].strip().startswith("-") else {}
        parent[key] = container
        if isinstance(container, (dict, list)):
            stack.append((indent, container))
    return root, "\n".join(lines[end + 1:])


def load_registry():
    """All skills shipped with the harness plugins."""
    skills = []
    for md in sorted(PLUGINS_ROOT.glob("*/skills/*/SKILL.md")):
        try:
            meta, _body = parse_frontmatter(md.read_text(encoding="utf-8"))
        except Exception:
            meta = {}
        act = meta.get("activation")
        raw_valid = act is None or isinstance(act, dict)
        if not isinstance(act, dict):
            act = {}
        skills.append({
            "plugin": md.parents[2].name,
            "skill": str(meta.get("name") or md.parent.name),
            "path": md,
            "activation": act,
            "raw_valid": raw_valid,
            "class": str(act.get("class") or "reference"),
            "priority": act.get("priority")
            if isinstance(act.get("priority"), int) else 0,
            "guidance": [str(g) for g in (act.get("guidance") or [])
                         if str(g).strip()],
        })
    return skills


def activation_errors(rec, registry):
    """Lint one skill's activation block; dead fields must not spread."""
    errs = []
    key = f"{rec['plugin']}:{rec['skill']}"
    act = rec["activation"]
    if not rec["raw_valid"]:
        errs.append(f"{key}: activation не является map")
        return errs
    if not act:
        return errs
    cls = act.get("class")
    if cls not in ACTIVATION_CLASSES:
        errs.append(f"{key}: activation.class={cls!r} вне enum "
                    f"{list(ACTIVATION_CLASSES)}")
    for f in LIST_FIELDS:
        if f in act and not isinstance(act[f], list):
            errs.append(f"{key}: activation.{f} не список")
    if "priority" in act and not isinstance(act["priority"], int):
        errs.append(f"{key}: activation.priority не int")
    g = act.get("guidance") or []
    glines = sum(len(str(item).splitlines()) for item in g)
    if glines > MAX_GUIDANCE_LINES:
        errs.append(f"{key}: guidance длиннее {MAX_GUIDANCE_LINES} строк")
    if cls in ("routed", "enforced") and not g:
        errs.append(f"{key}: class={cls} без guidance — "
                    "router нечего инжектить")
    known = {r["plugin"] for r in registry}
    for c in act.get("conflicts") or []:
        if c not in known:
            errs.append(f"{key}: conflicts -> неизвестный plugin {c!r}")
    return errs


# --- project scan ----------------------------------------------------------

def _rel_files():
    files, dirs = [], set()
    for base in ("Assets", "Packages"):
        b = ROOT / base
        if not b.is_dir():
            continue
        for dirpath, dirnames, filenames in os.walk(b):
            dirnames[:] = [d for d in dirnames
                           if not d.startswith(".") and d not in SKIP_DIRS]
            rel_dir = os.path.relpath(dirpath, ROOT).replace(os.sep, "/")
            depth = rel_dir.count("/") + 1
            if base == "Assets" and depth <= 3:
                dirs.update(dirnames)
            for fn in filenames:
                files.append(f"{rel_dir}/{fn}")
                if len(files) >= MAX_SCAN_FILES:
                    return files, dirs
    return files, dirs


def _load_pkg_deps():
    pkgs = set()
    for name in ("manifest.json", "packages-lock.json"):
        try:
            data = json.loads(
                (ROOT / "Packages" / name).read_text(encoding="utf-8"))
        except Exception:
            continue
        deps = data.get("dependencies") or {}
        if isinstance(deps, dict):
            pkgs.update(str(k) for k in deps.keys())
        elif isinstance(deps, list):
            pkgs.update(str(d) for d in deps)
    return pkgs


USING_RE = re.compile(r"^\s*using\s+([A-Z][\w.]*)\s*;", re.MULTILINE)


def scan_project(registry):
    sig = {"packages": _load_pkg_deps(), "asmdef": set(), "vendored": set(),
           "namespaces": set(), "symbols": set(), "extensions": set()}
    files, dirs = _rel_files()
    sig["vendored"] = dirs
    sig["files_count"] = len(files)
    for f in files:
        sig["extensions"].add(Path(f).suffix.lower())
        if f.endswith(".asmdef"):
            try:
                data = json.loads((ROOT / f).read_text(encoding="utf-8"))
            except Exception:
                continue
            for k in (data.get("name"), *(data.get("references") or [])):
                if isinstance(k, str) and k:
                    sig["asmdef"].add(k)
    wanted = sorted({s for r in registry
                     for s in (r["activation"].get("symbols") or [])})
    sym_re = (re.compile(r"\b(" + "|".join(re.escape(s) for s in wanted)
                         + r")\b") if wanted else None)
    cs_files = [f for f in files if f.endswith(".cs")][:MAX_CS_SCAN]
    for f in cs_files:
        try:
            text = (ROOT / f).read_text(encoding="utf-8",
                                        errors="replace")[:512 * 1024]
        except Exception:
            continue
        for m in USING_RE.finditer(text):
            if len(sig["namespaces"]) < MAX_USINGS:
                sig["namespaces"].add(m.group(1))
        if sym_re:
            for m in sym_re.finditer(text):
                sig["symbols"].add(m.group(1))
    sig["files"] = files
    return sig


def _hit(token, values):
    """Token matches a detected value: exact, dotted-segment, or segment
    boundary (>=4 chars) — 'network' не ловит 'networking'."""
    t = str(token).lower()
    if not t:
        return None
    seg = (re.compile(r"(?:^|\.)" + re.escape(t) + r"(?:\.|$)")
           if len(t) >= 4 else None)
    for v in values:
        vl = str(v).lower()
        if vl == t or vl.startswith(t + ".") or vl.endswith("." + t):
            return v
        if seg is not None and seg.search(vl):
            return v
    return None


def glob_re(pat):
    out, i = "", 0
    while i < len(pat):
        if pat[i:i + 3] == "**/":
            out += "(?:.*/)?"
            i += 3
        elif pat[i:i + 2] == "**":
            out += ".*"
            i += 2
        elif pat[i] == "*":
            out += "[^/]*"
            i += 1
        elif pat[i] == "?":
            out += "[^/]"
            i += 1
        else:
            out += re.escape(pat[i])
            i += 1
    return re.compile("^" + out + "$")


def match_evidence(rec, sig):
    """[(strength, 'kind:detail')] — project-level evidence for a skill."""
    act = rec["activation"]
    matched = []
    dep_pool = sig["packages"] | sig["asmdef"] | sig["vendored"]
    for p in act.get("packages") or []:
        hit = _hit(p, dep_pool)
        if hit:
            matched.append(("package", f"package:{p}~{hit}"))
    for ns in act.get("namespaces") or []:
        hit = _hit(ns, sig["namespaces"] | sig["asmdef"])
        if hit:
            matched.append(("namespace", f"namespace:{ns}~{hit}"))
    files = sig.get("files") or []
    for pat in act.get("path_patterns") or []:
        rx = glob_re(pat)
        hit = next((f for f in files if rx.match(f)), None)
        if hit:
            matched.append(("path", f"path:{pat}~{hit}"))
    for s in act.get("symbols") or []:
        if s in sig["symbols"]:
            matched.append(("symbol", f"symbol:{s}"))
    return matched


def compute_status(rec, matched):
    cls = rec["class"]
    if cls in ("manual", "reference", "dormant"):
        return cls
    if matched:
        return "active"
    has_project_conditions = any(
        rec["activation"].get(f) for f in PROJECT_FIELDS)
    if not has_project_conditions and rec["activation"].get("task_types"):
        return "armed"   # task-level routing only (generic skills)
    return "available"   # needs factual dependency or explicit mention


def resolve_conflicts(skills):
    """Deterministic: factual dependency > theoretical; stronger evidence,
    then priority, then name. Loser -> status 'rejected' + reason."""
    by_plugin = {}
    for r in skills:
        by_plugin.setdefault(r["plugin"], []).append(r)
    conflicts, decided = [], set()
    for r in skills:
        if r["status"] in ("manual", "reference", "dormant", "rejected"):
            continue
        for cname in (r["activation"].get("conflicts") or []):
            for l in by_plugin.get(cname, []):
                if l is r:
                    continue
                pair = tuple(sorted((f"{r['plugin']}:{r['skill']}",
                                     f"{l['plugin']}:{l['skill']}")))
                if pair in decided or l["status"] == "rejected":
                    continue
                decided.add(pair)
                r_act = r["status"] in ("active", "armed")
                l_act = l["status"] in ("active", "armed")
                winner, loser, why = None, None, ""
                if r_act and not l_act:
                    winner, loser = r, l
                    why = (f"{r['skill']} имеет фактическую зависимость "
                           f"({'; '.join(x[1] for x in r['matched'][:3])}), "
                           f"{l['skill']} — теоретическая альтернатива")
                elif l_act and not r_act:
                    winner, loser = l, r
                    why = (f"{l['skill']} имеет фактическую зависимость "
                           f"({'; '.join(x[1] for x in l['matched'][:3])}), "
                           f"{r['skill']} — теоретическая альтернатива")
                elif r_act and l_act:
                    rk = (r["strength"], r["priority"], r["skill"])
                    lk = (l["strength"], l["priority"], l["skill"])
                    winner, loser = (r, l) if rk >= lk else (l, r)
                    why = (f"обе зависимости в проекте; "
                           f"{winner['skill']} сильнее "
                           f"(evidence={winner['strength']}, "
                           f"priority={winner['priority']})")
                if winner:
                    loser["status"] = "rejected"
                    loser["reject_reason"] = why
                    conflicts.append({
                        "winner": f"{winner['plugin']}:{winner['skill']}",
                        "loser": f"{loser['plugin']}:{l['skill']}",
                        "reason": why})
    return conflicts


def invocation_observability():
    """Can this runtime observe skill invocations? Deterministic check:
    hooks.json PreToolUse matcher containing `skill` is required; the
    first observed `skill` tool call upgrades pending -> observed."""
    try:
        hooks = json.loads(HOOKS_JSON.read_text(encoding="utf-8"))
    except Exception:
        return "unavailable"
    text = json.dumps(hooks.get("PreToolUse") or [])
    if not re.search(r"\bskill\b", text):
        return "unavailable"
    return "pending"


def session_scan():
    registry = load_registry()
    lint_errs = [e for r in registry for e in activation_errors(r, registry)]
    for e in lint_errs:
        log_event("activation-invalid", hook="session-scan",
                  decision="warn", reason=e)
    sig = scan_project(registry)
    for rec in registry:
        rec["matched"] = match_evidence(rec, sig)
        rec["strength"] = max(
            (EVIDENCE_STRENGTH[k] for k, _ in rec["matched"]), default=0)
        rec["status"] = compute_status(rec, rec["matched"])
    conflicts = resolve_conflicts(registry)
    obs = invocation_observability()
    prev = load_activation() or {}
    observed = prev.get("observed_invocations", 0) > 0
    if observed and obs == "pending":
        obs = "observed"
    activation = {
        "version": 1,
        "generated_at": utc_now(),
        "project": {
            "packages": sorted(sig["packages"]),
            "asmdef": sorted(sig["asmdef"]),
            "vendored": sorted(sig["vendored"])[:MAX_DIRS_REPORT],
            "extensions": sorted(sig["extensions"]),
            "namespaces": sorted(sig["namespaces"]),
            "symbols": sorted(sig["symbols"]),
            "files_count": sig["files_count"],
        },
        "skills": [{
            "plugin": r["plugin"], "skill": r["skill"],
            "key": f"{r['plugin']}:{r['skill']}",
            "class": r["class"], "priority": r["priority"],
            "status": r["status"],
            "matched": [d for _, d in r["matched"]],
            "evidence_strength": r["strength"],
            "task_types": r["activation"].get("task_types") or [],
            "reject_reason": r.get("reject_reason"),
        } for r in registry],
        "conflicts": conflicts,
        "invocation_observability": obs,
        "observed_invocations": prev.get("observed_invocations", 0),
        "injected": {},
    }
    errs = _schema_errors(
        activation, _load_schema("skill-activation.schema.json"),
        "activation.")
    if errs:
        log_event("activation-schema-error", hook="session-scan",
                  decision="error", errors=errs[:8],
                  fail_open_error="skill-activation.json diverged "
                                  "from schema")
    try:
        DEVIN_DIR.mkdir(parents=True, exist_ok=True)
        tmp = ACTIVATION_PATH.with_name(
            f"{ACTIVATION_PATH.name}.{os.getpid()}.tmp")
        tmp.write_text(json.dumps(activation, ensure_ascii=False,
                                  indent=2) + "\n", encoding="utf-8")
        tmp.replace(ACTIVATION_PATH)
    except Exception as e:
        log_event("activation-save-error", hook="session-scan",
                  decision="error", fail_open_error=repr(e))
    if obs == "unavailable":
        log_event("telemetry", hook="session-scan",
                  decision="telemetry-unavailable",
                  reason="hooks.json PreToolUse matcher не содержит "
                         "`skill` — платформа не наблюдает invocation; "
                         "enforce'ится observable outcome")
    counts = {}
    for s in activation["skills"]:
        counts[s["status"]] = counts.get(s["status"], 0) + 1
    log_event("session-scan", hook="session-scan", decision="scan",
              routes_active=counts.get("active", 0),
              routes_armed=counts.get("armed", 0),
              rejected=counts.get("rejected", 0),
              conflicts=len(conflicts),
              invocation_observability=obs,
              lint_errors=len(lint_errs) or None)
    return activation


def load_activation():
    try:
        data = json.loads(ACTIVATION_PATH.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) and data else None
    except Exception:
        return None


def save_activation(act):
    try:
        DEVIN_DIR.mkdir(parents=True, exist_ok=True)
        tmp = ACTIVATION_PATH.with_name(
            f"{ACTIVATION_PATH.name}.{os.getpid()}.tmp")
        tmp.write_text(json.dumps(act, ensure_ascii=False, indent=2) + "\n",
                       encoding="utf-8")
        tmp.replace(ACTIVATION_PATH)
    except Exception as e:
        log_event("activation-save-error", decision="error",
                  fail_open_error=repr(e))


def get_activation():
    """Routes: fresh file, else lazy session-scan (SessionStart may not
    have run in this environment — routing must not depend on it)."""
    act = load_activation()
    if act is None:
        act = session_scan()
    return act


# --- prompt routing --------------------------------------------------------

def detect_task_types(prompt):
    return {t for t, rx in TASK_TYPE_RES.items() if rx.search(prompt)}


def _word_hit(token, prompt):
    return bool(re.search(r"(?<![\w])" + re.escape(str(token).lower())
                          + r"(?![\w])", prompt.lower()))


def _explicit_mentions(rec_meta, prompt):
    """Prompt explicitly names the skill/plugin/package/symbol."""
    toks = [rec_meta["skill"], rec_meta["plugin"]]
    toks += rec_meta.get("packages") or []
    toks += rec_meta.get("symbols") or []
    toks += rec_meta.get("namespaces") or []
    return [t for t in toks if _word_hit(t, prompt)]


def _negative_hit(rec_meta, prompt):
    for n in rec_meta.get("negative_triggers") or []:
        if _word_hit(n, prompt):
            return n
    return None


def guidance_block(rec_meta, reasons):
    head = (f"SKILL-ROUTE {rec_meta['plugin']}:{rec_meta['skill']} "
            f"[{rec_meta['class']}] — matched: {', '.join(reasons)}.")
    body = rec_meta["guidance"] or [
        f"Применяй skill /{rec_meta['plugin']}:{rec_meta['skill']}."]
    footer = (f"Полный skill обязателен для специфики — compressed-блок "
              f"не заменяет его: /{rec_meta['plugin']}:{rec_meta['skill']}.")
    return "\n".join([head] + body + [footer])


def _skills_meta():
    return {f"{r['plugin']}:{r['skill']}": r for r in load_registry()}


def handle_route(payload):
    prompt = payload.get("prompt") or ""
    session = payload.get("session_id")
    pid = payload.get("prompt_id")
    kind = classify(prompt)             # переиспользуем verdict process-gate
    overrides = dict(_pg.load_state().get("overrides") or {})
    overrides.update(find_overrides(prompt))
    if "no-harness" in overrides:
        log_event("route", hook="route", decision="not-relevant",
                  matched_rule=kind["matched_rule"],
                  reason="override:no-harness — routing suppressed",
                  session_id=session, prompt_id=pid)
        return
    if kind.get("matched_rule") == "override-only":
        log_event("route", hook="route", decision="not-relevant",
                  matched_rule=kind["matched_rule"],
                  reason="override-only prompt — управление текущей задачей, "
                         "не новый route",
                  session_id=session, prompt_id=pid)
        return
    act = get_activation()
    meta = _skills_meta()
    ttypes = detect_task_types(prompt)
    if kind["matched_rule"] == "mutation-intent":
        ttypes.add("implementation")
    injected_keys = act.setdefault("injected", {})
    matched, suppressed = [], []
    for s in act["skills"]:
        if s["status"] in ("manual", "reference", "dormant"):
            continue
        rm = meta.get(s["key"])
        if rm is None:
            continue
        rec_meta = {"plugin": rm["plugin"], "skill": rm["skill"],
                    "class": rm["class"], "priority": s["priority"],
                    "guidance": rm["guidance"],
                    "task_types": s.get("task_types") or [],
                    "packages": rm["activation"].get("packages") or [],
                    "namespaces": rm["activation"].get("namespaces") or [],
                    "symbols": rm["activation"].get("symbols") or [],
                    "negative_triggers":
                        rm["activation"].get("negative_triggers") or []}
        explicit = _explicit_mentions(rec_meta, prompt)
        neg = _negative_hit(rec_meta, prompt)
        if neg and not explicit:
            suppressed.append((s, f"negative_trigger:{neg}"))
            continue
        generic = not any(rec_meta.get(f) for f in
                          ("packages", "namespaces", "symbols"))
        reasons = []
        if explicit:
            reasons.append("explicit:" + ",".join(explicit[:3]))
        if s["status"] == "rejected" and not explicit:
            suppressed.append(
                (s, f"rejected:{s.get('reject_reason') or 'conflict'}"))
            continue
        tmatch = ttypes & set(rec_meta["task_types"])
        if tmatch and (s["status"] in ("active", "armed")
                       or generic or explicit):
            reasons.append("task:" + ",".join(sorted(tmatch)[:3]))
        if not reasons:
            continue
        matched.append((s, rec_meta, reasons, bool(explicit)))

    matched.sort(key=lambda x: (x[3], x[1]["priority"]), reverse=True)
    top, rest = matched[:MAX_INJECTIONS], matched[MAX_INJECTIONS:]
    blocks, new_inject = [], False
    for s, rm, reasons, _explicit in rest:
        log_event("route", hook="route", decision="route-matched",
                  skill=s["key"], reasons=reasons,
                  reason=f"сверх лимита инъекций (top-{MAX_INJECTIONS} "
                         "по priority) — применение не гарантировано",
                  session_id=session, prompt_id=pid)
    for s, rm, reasons, _explicit in top:
        if injected_keys.get(s["key"]) == (session or "unknown"):
            log_event("route", hook="route", decision="route-matched",
                      skill=s["key"], reasons=reasons,
                      reason="уже инжектирован в этой сессии",
                      session_id=session, prompt_id=pid)
            continue
        blocks.append(guidance_block(rm, reasons))
        injected_keys[s["key"]] = session or "unknown"
        new_inject = True
        log_event("route", hook="route", decision="guidance-injected",
                  skill=s["key"], reasons=reasons,
                  invocation_observability=act.get(
                      "invocation_observability"),
                  session_id=session, prompt_id=pid)
    for s, why in suppressed:
        log_event("route", hook="route", decision="route-matched",
                  skill=s["key"], injected=False, reason=why,
                  session_id=session, prompt_id=pid)
    if not matched and not suppressed:
        log_event("route", hook="route", decision="not-relevant",
                  matched_rule=kind["matched_rule"],
                  task_types=sorted(ttypes) or None,
                  session_id=session, prompt_id=pid)
    if new_inject:
        save_activation(act)
    if blocks:
        context("UserPromptSubmit",
                "SKILL-ROUTER: для этой задачи активны routes — применяй "
                "обязательный минимум ниже; полный skill вызови для "
                "специфики.\n\n" + "\n\n".join(blocks))


def handle_check_paths(payload):
    tool = payload.get("tool_name") or ""
    tool_input = payload.get("tool_input") or {}
    session = payload.get("session_id")
    act = get_activation()

    if tool == "skill":
        name = (tool_input.get("skill") or tool_input.get("name")
                or tool_input.get("command") or "")
        act["observed_invocations"] = \
            int(act.get("observed_invocations") or 0) + 1
        if act.get("invocation_observability") in (None, "pending"):
            act["invocation_observability"] = "observed"
        save_activation(act)
        log_event("skill-invoked", hook="check-paths", tool=tool,
                  decision="full-invoked", skill=name or None,
                  reason="platform-observed skill invocation",
                  session_id=session,
                  prompt_id=payload.get("prompt_id"))
        return

    if tool in EXEC_TOOLS:
        command = (tool_input.get("command") or tool_input.get("text_input")
                   or tool_input.get("bytes_input") or "")
        if isinstance(command, bytes):
            command = command.decode("utf-8", errors="replace")
        targets = exec_write_targets(command) if command else []
    else:
        targets = tool_targets(tool, tool_input)
    if not targets:
        return
    rels = [(_rel(t) or "").lstrip("/") for t in targets]
    rels = [r for r in rels if r]
    if not rels:
        return
    content = " ".join(t for t in _iter_strings(tool_input))[:200 * 1024]
    meta = _skills_meta()
    injected_keys = act.setdefault("injected", {})
    blocks, live_changed = [], False
    for s in act["skills"]:
        if s["status"] in ("manual", "reference", "dormant", "rejected"):
            continue
        rm = meta.get(s["key"])
        if rm is None:
            continue
        reasons = []
        for pat in rm["activation"].get("path_patterns") or []:
            rx = glob_re(pat)
            hit = next((r for r in rels if rx.match(r)), None)
            if hit:
                reasons.append(f"path:{pat}~{hit}")
        if content:
            for sym in rm["activation"].get("symbols") or []:
                if re.search(r"\b" + re.escape(sym) + r"\b", content):
                    reasons.append(f"symbol:{sym}")
        if not reasons:
            continue
        if s["status"] in ("available", "armed"):
            s["status"] = "active"
            s.setdefault("matched", []).extend(reasons)
            live_changed = True
            log_event("route-activated", hook="check-paths", tool=tool,
                      decision="route-matched", skill=s["key"],
                      reasons=reasons,
                      reason="live evidence из tool_input "
                             "(после session-scan)",
                      session_id=session)
        if injected_keys.get(s["key"]) == (session or "unknown"):
            log_event("route", hook="check-paths", tool=tool,
                      decision="route-matched", skill=s["key"],
                      reasons=reasons,
                      reason="уже инжектирован в этой сессии",
                      session_id=session)
            continue
        blocks.append((s, reasons))
    blocks.sort(key=lambda x: -x[0].get("priority", 0))
    for s, reasons in blocks[:MAX_INJECTIONS]:
        log_event("route", hook="check-paths", tool=tool,
                  decision="guidance-injected", skill=s["key"],
                  reasons=reasons, session_id=session)
        injected_keys[s["key"]] = session or "unknown"
    for s, reasons in blocks[MAX_INJECTIONS:]:
        log_event("route", hook="check-paths", tool=tool,
                  decision="route-matched", skill=s["key"],
                  reasons=reasons,
                  reason=f"сверх лимита инъекций (top-{MAX_INJECTIONS})",
                  session_id=session)
    if blocks:
        save_activation(act)
        out = []
        for s, reasons in blocks[:MAX_INJECTIONS]:
            rm = meta[s["key"]]
            rec_meta = {"plugin": rm["plugin"], "skill": rm["skill"],
                        "class": rm["class"], "guidance": rm["guidance"]}
            out.append(guidance_block(rec_meta, reasons))
        context("PreToolUse",
                "SKILL-ROUTER: целевые файлы активировали routes — "
                "обязательный минимум:\n\n" + "\n\n".join(out))
    elif live_changed:
        save_activation(act)


def cmd_lint():
    registry = load_registry()
    errs = [e for r in registry for e in activation_errors(r, registry)]
    report = {
        "skills": len(registry),
        "with_activation": sum(1 for r in registry if r["activation"]),
        "errors": errs,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    for e in errs:
        log_event("activation-lint-error", decision="error", reason=e)
    return 1 if errs else 0


def cmd_scan():
    act = session_scan()
    counts = {}
    for s in act["skills"]:
        counts[s["status"]] = counts.get(s["status"], 0) + 1
    print("skill-activation: "
          + ", ".join(f"{k}={v}" for k, v in sorted(counts.items())))
    for s in act["skills"]:
        if s["status"] in ("active", "armed"):
            print(f"  {s['status']}: {s['key']} "
                  f"(priority {s['priority']})"
                  + (" — " + "; ".join(s["matched"][:2])
                     if s["matched"] else ""))
    for c in act["conflicts"]:
        print(f"  conflict: {c['winner']} > {c['loser']} — {c['reason']}")
    if act.get("invocation_observability") == "unavailable":
        print("  telemetry-unavailable: hooks.json PreToolUse matcher "
              "не содержит `skill` — факт invocation платформой не "
              "наблюдается, enforce'ится observable outcome")
    return 0


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode in ("session-scan", "scan"):
        return cmd_scan()
    if mode == "lint":
        return cmd_lint()
    payload = {}
    try:
        payload = json.load(sys.stdin)
    except Exception:
        payload = {}
    try:
        if mode == "route":
            handle_route(payload)
        elif mode == "check-paths":
            handle_check_paths(payload)
    except Exception as e:
        # Advisory injection: router failure -> warning, never a block.
        log_event("router-error", hook=mode, decision="error",
                  fail_open_error=repr(e))
        names = {"route": "UserPromptSubmit", "check-paths": "PreToolUse"}
        context(names.get(mode, "PreToolUse"),
                f"skill-router: ошибка router ({e!r}) — advisory-инъекция "
                "пропущена; проверь skill-activation.json вручную")
    return 0


if __name__ == "__main__":
    sys.exit(main() or 0)
