#!/usr/bin/env python3
"""process-story runtime gate (P1).

Tracks the current non-trivial user prompt in .devin/process-state.json,
injects the required process order, blocks project mutations before the
process artifacts exist AND are content-valid, validates artifacts after
each write (PostToolUse) and gives the agent one blocking Stop reminder
when required gates are still missing. The Stop reminder is intentionally
one-shot per turn: in read-only Plan/Ask sessions some gates can be
impossible to close, and the correct outcome is an explicit pending
report rather than an infinite hook loop.

Artifact checks are content-based (P1): an empty CHECKPOINT.md no longer
closes the gate — the block reason names the missing field. Freshness by
mtime is replaced by validity; a stale-but-valid artifact passes with a
warning in the event log, not a silent skip. Schemas live under
../schemas/ and are applied by _schema_errors() to the normalized
artifact/state dicts (a minimal local JSON-schema subset: required,
type, pattern, enum, minItems, minLength, minimum).

Process-file matching is path-exact: only <root>/CHECKPOINT.md and the
named .devin/* files are exempt; a nested docs/CHECKPOINT.md is a normal
project file and stays blocked until the real artifacts are valid.

Every invocation is appended to .devin/process-events.jsonl with a
uniform record: event, decision, reason, matched_invariant, tool_name,
session/prompt ids, fail_open_error. State and events files are
hook-owned: agent writes to them are blocked (state transitions are
written by hooks, not by model discipline, and never regress).

Compaction recovery (P5): `precompact` writes .devin/emergency-checkpoint.md
itself when a non-trivial process is active and no fresh valid CHECKPOINT.md
exists (branch, HEAD, dirty files, prompt, status, pending, next step) and
marks state `compaction_pending`. The next UserPromptSubmit — the first
guaranteed post-compaction event — promotes the marker to needs_restore;
`postcompact` is only an accelerator doing the same earlier (its delivery
via /compact is not verified on the platform). While needs_restore stands,
project mutations stay blocked until a restore-skill call or a fresh valid
CHECKPOINT.md records the `restored` transition. Repeated compactions
without a new checkpoint degrade to a warning proposing session-handoff;
handoff itself requires a valid checkpoint. process:manual and inactive
states carry no restore duty.

Subagent evidence (P4): run_subagent calls are recorded as bound entries
in evidence.calls[] — exact-profile kind (subagent_explore→explore,
reviewer/plan-reviewer→review), session/prompt/task_epoch binding (a call
from another task or session does not count), background flag and
PostToolUse status (ok/failed/launched/unobserved — a background call's
tool_response is only the launch ack, completion is not observed). The
explore gate closes only on
an explore-profile call; the review gate only on reviewer/plan-reviewer —
self-review and unrelated subagents do not count. Platform-reported call
failures revoke the entry; disabled-signature errors (no API providers,
permission denied, unknown tool) mark pending(subagents-disabled) with the
real reason. Fanout beyond FANOUT_LIMIT warns (advisory); the user's
explicit "развей на больше" lifts it for the task. Verdict text is captured
best-effort for the report, not content-verified.

Shell coverage (P6, parity with scripts/repo-gate.py): exec/write_to_process
commands are parsed at segment level — shlex splitting, wrapper stripping
(sudo/env/nice/timeout/xargs/VAR=x), git invocations past global flags
(`git -C`, `git -c k=v`, `git --no-pager`), cp/mv -> dir/ basename targets
and destructive rm/mv ancestors of hook-owned files. Write actions with
unresolvable targets (opaque substitutions, extractors, patch) gate
conservatively; opaque write-capable channels outside the known patterns
(interpreter -c/-e, stdin scripts, download-execute, find -exec) emit an
`exec-unrecognized` event + context warning — observability, never a
block, because arbitrary shell cannot be proven read-only.

Platform note: PreCompact fires (matcher "" covers manual+auto triggers)
but has no hookSpecificOutput variant — any stdout JSON is reported as
"hook failed". The precompact handler therefore emits nothing; snapshot +
events are the working channel. PostCompaction delivery via /compact is
not verified (dropped under ACP), so the restore duty is promoted on
UserPromptSubmit and the NEEDS-RESTORE protocol rides that context too.
"""

import json
import os
import re
import shlex
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(os.environ.get("DEVIN_PROJECT_DIR") or os.getcwd()).resolve()
DEVIN_DIR = ROOT / ".devin"
STATE_PATH = DEVIN_DIR / "process-state.json"
LEGACY_STATE_PATH = DEVIN_DIR / "process-gate-state.json"
EVENTS_PATH = DEVIN_DIR / "process-events.jsonl"
SCHEMA_DIR = Path(__file__).resolve().parent.parent / "schemas"

BYPASS_RE = re.compile(
    r"(без\s+harness|no\s+harness|не\s+запускай\s+процесс|пропусти\s+процесс|"
    r"без\s+процесс|no\s+process|skip\s+(the\s+)?process|"
    r"просто\s+(ответь|сделай|напиши|покажи)|коротко\s+ответь|"
    r"(никаких|без)\s+лишн\w*(\s+(шаг\w*|документ\w*|процедур\w*|сло\w*))?|"
    r"just\s+(answer|do\s+it|write)|quick\s+answer|answer\s+only)",
    re.IGNORECASE,
)

NONTRIVIAL_RE = re.compile(
    r"(архитект|проектир|дизайн|design|gdd|tdd|core|реверс|reverse|механик|"
    r"этап|stage|стори|story|задач|task|реализ|implement|implementation|внедр|"
    r"исправ|fix|баг|bug|рефактор|refactor|тест|test|ревью|review|план|plan|"
    r"мультиплеер|netcode|сетев|network|анализ|analy[sz]e|исслед|investigate|"
    r"разбор|разбер)",
    re.IGNORECASE,
)

SUBAGENT_RE = re.compile(
    r"(архитект|проектир|design|gdd|tdd|core|реверс|reverse|рефактор|refactor|"
    r"анализ|analy[sz]e|исслед|investigate|ревью|review|много\s+файл|несколько\s+файл|"
    r"fanout|multi-file|trace|отлад|расслед|разбор|разбер)",
    re.IGNORECASE,
)

REVIEW_RE = re.compile(
    r"(архитект|проектир|design|gdd|tdd|core|реверс|reverse|реализ|implement|"
    r"исправ|fix|баг|bug|тест|test|рефактор|refactor|этап|stage|стори|story|"
    r"done|готов|review|ревью|разбор|разбер)",
    re.IGNORECASE,
)

# Глаголы записи: сами по себе не доказывают mutation — нужна цель
# (file-path или имя артефакта), чтобы «напиши письмо» не активировало гейт.
MUTATION_VERB_RE = re.compile(
    r"(созда\w*|добав\w*|напиш\w*|измен\w*|удал\w*|перенес\w*|обнов\w*|"
    r"замен\w*|внедр\w*|внес\w*|сдела\w*|реализ\w*|исправ\w*|поправ\w*|"
    r"сгенер\w*|перепиш\w*|допиш\w*|собер\w*|"
    r"creat\w*|add\b|writ\w*|updat\w*|delet\w*|remov\w*|renam\w*|"
    r"implement\w*|fix\w*|mak\w*|generat\w*|modif\w*|refactor\w*|"
    r"patch\w*|build\w*|rewrit\w*|insert\w*)",
    re.IGNORECASE,
)

MUTATION_TARGET_RE = re.compile(
    r"(?:[\w.-]+[\\/])?[\w.-]+\.(?:cs|py|js|jsx|ts|tsx|json|jsonc|md|txt|"
    r"ya?ml|toml|xml|asmdef|asset|unity|prefab|shader|uss|uxml|html|css|"
    r"sh|sql|c|cpp|h|hpp|go|rs|java|rb|php|swift|kt|kts|fs|lua|gd|ini|cfg|"
    r"env|meta)\b"
    r"|[\\/][\w./-]+"
    r"|(?:^|\s)(?:файл\w*|file\w*|класс\w*|class\w*|скрипт\w*|script\w*|"
    r"модул\w*|modul\w*|функци\w*|function\w*|компонент\w*|component\w*|"
    r"структур\w*|struct\w*|интерфейс\w*|interface\w*|enum\w*|тест\w*|"
    r"конфиг\w*|config\w*|документ\w*|document\w*|папк\w*|folder\w*|"
    r"директор\w*|director\w*|сцен\w*|scene\w*|prefab\w*|шейдер\w*|shader\w*)",
    re.IGNORECASE,
)

# Вопросительная/исследовательская форма без mutation-verb — read-only prompt.
QUESTION_RE = re.compile(
    r"^\s*(который|какой|какая|какие|как\b|что\b|чем\b|кто\b|почему|зачем|"
    r"когда|где|куда|откуда|сколько|насколько|есть\s+ли|ли\b|верно\s+ли|"
    r"who\b|what\b|why\b|how\b|when\b|where\b|which\b|whose\b|whom\b|"
    r"is\b|are\b|does\b|do\b|did\b|can\b|could\b|should\b|would\b|"
    r"объясни|покажи|расскажи|перечисли|назови|посмотри|глянь|"
    r"explain|show\b|tell\b|list\b|describe|look\s+at)",
    re.IGNORECASE,
)

# Единый словарь пользовательских overrides (P3): имя -> regex.
# no-harness выключает процесс для prompt целиком; no-subagents/no-review
# снимают точечные gates; process:strict/process:manual — режимы.
OVERRIDE_RES = {
    "no-harness": BYPASS_RE,
    "no-subagents": re.compile(
        r"(без\s+субагент|не\s+(используй|нужн\w*)\s+субагент|"
        r"no\s+subagent|without\s+subagent|skip\s+subagent)", re.IGNORECASE),
    "no-review": re.compile(
        r"(без\s+ревью|не\s+нужн\w*\s+ревью|no\s+review|"
        r"without\s+review|skip\s+review)", re.IGNORECASE),
    # Явное расширение fanout-лимита пользователем (P4 cost policy).
    "fanout-extend": re.compile(
        r"(развей\s+на\s+больше|разверн\w*\s+(веер|fanout)|"
        r"больше\s+(параллельн\w*\s+)?(суб)?агент\w*|"
        r"(?:расширь|увеличь|сними)\s+(?:лимит\s+)?(?:параллельн\w*\s+)?"
        r"(?:веер\w*|fanout|субагент\w*)|"
        r"more\s+(?:parallel\s+)?(?:sub)?agents|wider\s+fanout|"
        r"increase\s+(?:the\s+)?fanout|fanout\s*[:=]?\s*\d+)",
        re.IGNORECASE),
    "strict": re.compile(r"process\s*:\s*strict\b", re.IGNORECASE),
    "manual": re.compile(r"process\s*:\s*manual\b", re.IGNORECASE),
}

# Слова-паразиты вокруг директив: «давай без ревью» всё ещё override-only.
FILLER_RE = re.compile(
    r"(?:\bок\b|\bну\b|давай|тогда|пожалуйста|плиз|пж|ладно|продолж\w*|дальше|"
    r"\bok\b|please|pls|continue\b|\bи\b|\bа\b|вот|ещё|еще)",
    re.IGNORECASE,
)


SUBAGENT_TOOL_RE = re.compile(r"^run_subagent$")

# P4: вид субагента — только точным матчем profile из tool_input.
# Подстрока «review» в тексте задачи reviewer-gate не засчитывает;
# self-review и unrelated-субагент gates не закрывают.
_PROFILE_KIND = {
    "subagent_explore": "explore",
    "explore": "explore",
    "reviewer": "reviewer",
    "process-verify:reviewer": "reviewer",
    "plan-reviewer": "plan_reviewer",
    "plan_reviewer": "plan_reviewer",
    "process-verify:plan-reviewer": "plan_reviewer",
    "subagent_general": "general",
    "general": "general",
}
# Какие виды закрывают какой gate. «legacy»/«legacy-reviewer» —
# синтетические записи для state, записанного до P4 (старые bool-биты).
EXPLORE_GATE_KINDS = ("explore", "legacy")
REVIEW_GATE_KINDS = ("reviewer", "plan_reviewer", "legacy-reviewer")
# Gate-релевантные виды: последняя нефейленная запись каждого вида
# выживает ротацию calls[] — evidence не должно вытесняться объёмом.
_GATING_KINDS = frozenset(EXPLORE_GATE_KINDS + REVIEW_GATE_KINDS)
# Cost policy: лимит fanout explore-вызовов на задачу; advisory-warning,
# не блок. Пользовательское «развей на больше» снимает (fanout_override).
FANOUT_LIMIT = 4
# Признаки недоступности субагентов в тексте ошибки tool_response:
# реальная причина отказа (имя настройки subagents_enabled платформой не
# подтверждено — детект по ошибке вызова: «no API providers», permission
# denied, unknown tool и т.п.).
SUBAGENT_DISABLED_RE = re.compile(
    r"(no\s+api\s+providers|api\s+providers?\s+(are\s+)?not\s+available|"
    r"unknown\s+tool|permission\s+denied|access\s+denied|"
    r"not\s+(available|enabled|permitted|allowed)|forbidden|disabled)",
    re.IGNORECASE)
# Best-effort вердикт из ответа reviewer/plan-reviewer: «gate: passed» и
# «verdict: CLEAN|GAPS|CANNOT-JUDGE». Observability only — содержательно
# вердикт не проверяется (задокументированный residual).
VERDICT_RE = re.compile(
    r"(gate\s*:\s*(?:passed|failed|pending)|"
    r"verdict\s*:\s*(?:CLEAN|GAPS|CANNOT-JUDGE|ship\.?|fix\b[^\n|]{0,40}|"
    r"pending\.?))",
    re.IGNORECASE)

SKILL_TOOL_RE = re.compile(r"^skill$")
RESTORE_SKILL_RE = re.compile(r"restore", re.IGNORECASE)
HANDOFF_SKILL_RE = re.compile(r"handoff", re.IGNORECASE)
DONE_STATUSES = ("done", "done-with-explicit-pending")
WRITE_TOOLS = {"edit", "write", "notebook_edit", "apply_patch"}
EXEC_TOOLS = {"exec", "write_to_process"}
# `>`/`>>`/`>|` redirect targets; `2>&1` and `>/dev/null` excluded below.
REDIRECT_TARGET_RE = re.compile(r"(?:^|[^>])>>?\|?\s*([^\s;&|><]+)")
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
# --- P6: exec parsing parity with scripts/repo-gate.py ---------------------
# repo-gate is deeper than the old regex scan: real shell segmentation,
# git subcommand parsed past global flags (`git -C`, `git -c k=v`,
# `git --no-pager`), cp/mv -> dir/ basename targets and destructive
# ancestors. Ported against the artifacts gate: a write target that cannot
# be proven process-only is a project mutation.
GIT_VALUE_FLAGS = {"-C", "-c", "--git-dir", "--work-tree", "--namespace",
                   "--exec-path"}
GIT_PREFIX_FLAGS = ("--git-dir=", "--work-tree=", "--namespace=",
                    "--exec-path=")
GIT_NOARG_FLAGS = {
    "-p", "--paginate", "-P", "--no-pager", "--no-replace-objects",
    "--literal-pathspecs", "--glob-pathspecs", "--noglob-pathspecs",
    "--icase-pathspecs", "--no-optional-locks", "--html-path",
    "--man-path", "--info-path", "--no-lazy-fetch", "--no-advice",
    "--bare"}
# Mutating subcommands: worktree/index/history writes. Read-only git
# (status/diff/log/show/branch/tag/config/fetch/remote) stays free —
# `git status 2>&1` must not gate.
GIT_MUTATING = {
    "add", "commit", "apply", "checkout", "restore", "mv", "rm",
    "switch", "reset", "pull", "merge", "rebase", "stash",
    "cherry-pick", "revert", "am", "init", "clean",
}
# rm/mv/clean actually delete or relocate — an ancestor dir of hook-owned
# files silently carries the control plane away.
GIT_DESTRUCTIVE = {"rm", "mv", "clean"}
GIT_STASH_MUTATING = {"push", "pop", "apply", "drop", "clear", "store",
                      "create"}
# cmd -> arg-to-target mapping: "all" — every non-flag arg writes/deletes;
# "dest" — last arg is the destination (cp/ln/rsync-style); "of=" — `dd`.
SEG_WRITE_CMDS = {
    "rm": "all", "rmdir": "all", "mv": "all", "shred": "all",
    "chmod": "rest", "chown": "rest", "chgrp": "rest", "mkdir": "all",
    "touch": "all", "tee": "all", "truncate": "all", "install": "dest",
    "cp": "dest", "ln": "dest", "scp": "dest", "rsync": "dest",
    "zip": "all", "dd": "of=",
    "gzip": "all", "gunzip": "all", "bzip2": "all", "bunzip2": "all",
    "xz": "all", "unxz": "all", "zstd": "all", "unzstd": "all",
}
# Flags whose following token is a value (mode/owner/ref), not a file.
SEG_CMD_VALUE_FLAGS = {
    "install": {"-m", "--mode", "-o", "--owner", "-g", "--group"},
    "chown": {"--from", "--reference"},
    "chgrp": {"--reference"},
    "chmod": {"--reference"},
}
FIND_MUTATING_FLAGS = {"-delete", "-exec", "-execdir", "-ok", "-okdir"}
DESTRUCTIVE_CMDS = {"rm", "rmdir", "mv", "shred"}
# sed/perl/ruby/awk with -i write the file in place (else stdout only).
INPLACE_CMDS = {"sed", "perl", "ruby", "awk"}
# Extractors write an unknown file set: gated conservatively via
# `unknown` targets — the all-process exemption cannot be proven.
SEG_EXTRACT_CMDS = {"unzip", "unrar", "7z", "7za", "7zz", "jar", "cpio",
                    "ar", "dpkg-deb"}
EXTRACT_VALUE_FLAGS = {"-d", "-o", "--directory"}
PATCH_VALUE_FLAGS = {"-i", "--input", "-o", "--output", "-d",
                     "--directory", "-D", "--define", "-B", "--prefix",
                     "--backup-prefix", "-z", "--suffix", "-b",
                     "--backup", "-u", "-c", "-e", "-N", "-R",
                     "--forward", "--reject-file"}
# Leading wrappers stripped before classification (plus VAR=x
# assignments) so `sudo rm f` / `env -i rm f` / `timeout 5 rm f`
# classify like the inner command.
WRAPPER_VALUE_FLAGS = {
    "sudo": {"-u", "-g", "-h", "-p", "-C", "-T", "-R", "-A", "-D",
             "-r", "-t", "--user", "--group", "--host", "--prompt",
             "--chdir", "--role", "--type"},
    "doas": {"-u"},
    "env": {"-u", "-C", "-S", "-P", "--unset", "--chdir",
            "--split-string", "--argv0"},
    "nice": {"-n", "--adjustment"},
    "ionice": {"-c", "-n", "-p", "--class", "--classdata", "--pid"},
    "stdbuf": {"-o", "-e", "-i", "--output", "--error", "--input"},
    "time": {"-o", "-a", "-f", "--output", "--append", "--format"},
    "xargs": {"-n", "-P", "-I", "-L", "-s", "-d", "-J",
              "--max-args", "--max-procs", "--replace",
              "--max-lines", "--max-chars", "--delimiter"},
    "timeout": {"-s", "-k", "--signal", "--kill-after"},
}
WRAPPER_PLAIN = {"nohup", "command", "builtin", "exec"}
WRAPPER_SKIP_POSITIONAL = {"timeout"}  # `timeout 5 cmd`: duration first
SHELL_NAMES = {"sh", "bash", "zsh", "dash", "ksh", "fish"}
INTERP_NAME_RE = re.compile(
    r"^(?:python|pypy|node|deno|bun|ruby|perl|php|lua|julia|osascript|"
    r"rscript|r|pwsh|powershell)\d*(?:\.\d+)*$", re.IGNORECASE)
INTERP_INLINE_FLAGS = {"-c", "-e", "-r", "--eval", "--print", "-p",
                       "-enc", "-encodedcommand", "-command",
                       "--command"}
RUNNER_NAMES = {"npx", "uvx", "bunx", "pipx"}
# Tokens unresolvable statically (`$VAR`, backticks, globs, braces) —
# the process-only exemption cannot be proven, so they gate.
OPAQUE_TOKEN_RE = re.compile(r"[$`*?{}\[\]\\]")
# exec-unrecognized signatures (warn + event, never block — arbitrary
# shell cannot be proven; a block would false-positive on pipelines).
DOWNLOAD_EXEC_RE = re.compile(
    r"(?:^|[;&|])\s*(?:curl|wget|fetch)\b[^;&|]*\|[^;&|]*"
    r"\b(?:sh|bash|zsh|dash|ksh|fish|python[0-9.]*|pypy[0-9.]*|node|"
    r"deno|bun|ruby|perl|php|lua[\w.]*|julia|pwsh|powershell)\b",
    re.IGNORECASE)
INTERP_STDIN_RE = re.compile(
    r"(?:^|[;&|])\s*(?:python[0-9.]*|pypy[0-9.]*|node|deno|bun|ruby|"
    r"perl|php|lua[\w.]*|julia|osascript|rscript|pwsh|powershell|sh|"
    r"bash|zsh|dash|ksh|fish)\b[^;&|<]*<<<?", re.IGNORECASE)
DECODER_RE = re.compile(
    r"(?:^|[;&|])\s*(?:xxd\b[^;&|]*\s-[^\s]*r|"
    r"base64\b[^;&|]*\s(?:-d|--decode|-D)\b|"
    r"openssl\b[^;&|]*\benc\b[^;&|]*\s-d\b|"
    r"gpg\b[^;&|]*\s-d\b|certutil\b[^;&|]*-?decode)", re.IGNORECASE)
FIND_MUTATE_RE = re.compile(
    r"(?:^|[;&|])\s*find\b[^;&|]*\s-(?:delete|exec|execdir|ok|okdir)\b",
    re.IGNORECASE)

# Process artifacts: exact repo-relative paths only. A nested
# docs/CHECKPOINT.md is a project file, not an artifact exemption.
PROCESS_SUFFIXES = (
    "/CHECKPOINT.md",
    "/.devin/stage-log.md",
    "/.devin/workflow-log.md",
    "/.devin/workflow-log-archive.md",
    "/.devin/handoff-prompt.md",
)
# Control-plane files: written by hook processes only. An agent write here
# would rewrite the state machine or the audit log — always blocked.
HOOK_OWNED_SUFFIXES = (
    "/.devin/process-state.json",
    "/.devin/process-gate-state.json",
    "/.devin/process-events.jsonl",
    "/.devin/emergency-checkpoint.md",
    "/.devin/skill-activation.json",
)

CHECKPOINT_SECTIONS = (
    "Где сейчас дела",
    "Следующее действие",
    "Сделано",
    "В работе",
    "Решения",
    "Открытые вопросы",
    "Тупики",
    "Как проверить",
)

ARTIFACT_LABELS = {
    "checkpoint": "CHECKPOINT.md",
    "stage-log": ".devin/stage-log.md",
    "workflow-log": ".devin/workflow-log.md",
}

WF_VERIFY_RE = re.compile(
    r"(провер|тест|test|audit|сборк|build|verif|rc\s*=|errors?|warnings?|"
    r"passed|failed|зелён|логи?:|скриншот|результат прогона)",
    re.IGNORECASE,
)
WF_PENDING_FIELD_RE = re.compile(
    r"(?im)^\s*[-*]?\s*(?:pending|gate\s*=\s*pending)\b",
)
BULLET_RE = re.compile(r"^\s*[-*•]\s+\S")

_PLACEHOLDER_TOKEN_RE = re.compile(
    r"(?:<[^>]*>|\{\{[^}]*\}\}|\.{3}|—|x{2,}|"
    r"(?i:todo|tbd|fixme|placeholder|заглушка|заполнить(?:\s+позже)?))\.?",
    re.IGNORECASE,
)

# Monotonic status progression; transitions never regress.
STATE_ORDER = (
    "inactive",
    "classified",
    "readiness-recorded",
    "checkpointed",
    "exploration-complete",
    "implementation-complete",
    "verification-complete",
    "independent-review-complete",
    "done",
    "done-with-explicit-pending",
)


def read_payload():
    try:
        return json.load(sys.stdin)
    except Exception:
        return {}


def emit(obj):
    print(json.dumps(obj, ensure_ascii=False))


def block(reason):
    emit({"decision": "block", "reason": reason})


def context(event_name, text):
    emit({"hookSpecificOutput": {
        "hookEventName": event_name,
        "additionalContext": text,
    }})


def utc_now():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def log_event(kind, **fields):
    """Uniform event record: every call site produces the same base keys so
    process-events.jsonl stays machine-readable."""
    rec = {
        "ts": utc_now(),
        "gate": "process-gate",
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


# --- schema subset validation ----------------------------------------------
# A minimal local JSON-schema checker for the subsets used by
# ../schemas/*.schema.json. Errors name the concrete field.

def _load_schema(name):
    try:
        return json.loads((SCHEMA_DIR / name).read_text(encoding="utf-8"))
    except Exception:
        return {}


def _is_type(v, t):
    if t == "object":
        return isinstance(v, dict)
    if t == "array":
        return isinstance(v, list)
    if t == "string":
        return isinstance(v, str)
    if t == "boolean":
        return isinstance(v, bool)
    if t == "integer":
        return isinstance(v, int) and not isinstance(v, bool)
    if t == "number":
        return isinstance(v, (int, float)) and not isinstance(v, bool)
    if t == "null":
        return v is None
    return True


def _schema_errors(obj, schema, prefix=""):
    """List of 'field: problem' strings for the supported schema subset."""
    errs = []
    if not isinstance(schema, dict) or not schema:
        return errs
    t = schema.get("type")
    types = t if isinstance(t, list) else ([t] if t else [])
    if types and not any(_is_type(obj, tt) for tt in types):
        return [f"{prefix.rstrip('.') or 'value'}: "
                f"неверный тип (ожидался {t})"]
    if isinstance(obj, dict):
        for k in schema.get("required", []):
            if k not in obj or obj[k] is None:
                errs.append(f"{prefix}{k}: отсутствует")
        props = schema.get("properties") or {}
        for k, v in obj.items():
            sub = props.get(k)
            if sub:
                errs += _schema_errors(v, sub, f"{prefix}{k}.")
    elif isinstance(obj, list):
        if "minItems" in schema and len(obj) < schema["minItems"]:
            errs.append(
                f"{prefix.rstrip('.') or 'value'}: "
                f"меньше {schema['minItems']} элементов")
        item_schema = schema.get("items")
        if item_schema:
            for i, it in enumerate(obj):
                errs += _schema_errors(it, item_schema, f"{prefix}[{i}].")
    elif isinstance(obj, str):
        if "minLength" in schema and len(obj) < schema["minLength"]:
            errs.append(f"{prefix.rstrip('.') or 'value'}: пустое или "
                        f"короче {schema['minLength']} символов")
        if "maxLength" in schema and len(obj) > schema["maxLength"]:
            errs.append(f"{prefix.rstrip('.') or 'value'}: длиннее "
                        f"{schema['maxLength']} символов")
        if "pattern" in schema and not re.search(schema["pattern"], obj):
            errs.append(f"{prefix.rstrip('.') or 'value'}: не соответствует "
                        f"pattern {schema['pattern']}")
        if "enum" in schema and obj not in schema["enum"]:
            errs.append(f"{prefix.rstrip('.') or 'value'}: значение вне enum")
    elif isinstance(obj, (int, float)) and not isinstance(obj, bool):
        if "minimum" in schema and obj < schema["minimum"]:
            errs.append(f"{prefix.rstrip('.') or 'value'}: "
                        f"< {schema['minimum']}")
    return errs


def load_state():
    for p in (STATE_PATH, LEGACY_STATE_PATH):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        if isinstance(data, dict) and data:
            if p == LEGACY_STATE_PATH:
                data.setdefault("migrated_from", p.name)
            return data
    return {}


def save_state(state):
    try:
        errs = _schema_errors(
            state, _load_schema("process-state.schema.json"), "state.")
        if errs:
            log_event("state-schema-error", errors=errs[:8],
                      decision="error",
                      fail_open_error="state diverged from schema")
    except Exception:
        pass
    try:
        DEVIN_DIR.mkdir(parents=True, exist_ok=True)
        tmp = STATE_PATH.with_name(
            f"{STATE_PATH.name}.{os.getpid()}.tmp")
        tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n",
                       encoding="utf-8")
        tmp.replace(STATE_PATH)
    except Exception as e:
        log_event("state-save-error", decision="error",
                  fail_open_error=repr(e))


def transition(state, to, trigger):
    """Monotonic: later transitions never overwrite a further-along status."""
    cur = state.get("status") or "inactive"
    if cur == to:
        return
    try:
        if STATE_ORDER.index(to) < STATE_ORDER.index(cur):
            return
    except ValueError:
        pass
    state["status"] = to
    state.setdefault("transitions", []).append(
        {"to": to, "ts": utc_now(), "trigger": trigger})


def normalized_path(path):
    return str(path or "").replace("\\", "/")


def _rel(path):
    """Repo-relative '/x/y' for paths under ROOT; None outside/unresolvable."""
    raw = normalized_path(path)
    if not raw:
        return None
    p = Path(raw)
    if not p.is_absolute():
        p = ROOT / raw
    try:
        return "/" + p.resolve().relative_to(ROOT).as_posix()
    except (OSError, ValueError):
        return None


def _relish(path):
    """Path for messages: repo-relative when possible."""
    return _rel(path) or "/" + normalized_path(path).lstrip("/")


def is_process_file(path):
    return _rel(path) in PROCESS_SUFFIXES


def is_hook_owned(path):
    return _rel(path) in HOOK_OWNED_SUFFIXES


def _iter_strings(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from _iter_strings(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _iter_strings(v)


def apply_patch_targets(tool_input):
    """File paths touched by an apply_patch call (OpenAI and unified-diff formats)."""
    targets = []
    for text in _iter_strings(tool_input):
        for m in PATCH_TARGET_RE.finditer(text):
            targets.extend(g for g in m.groups() if g)
    return targets


def _shell_tokens(command):
    try:
        lex = shlex.shlex(command, posix=True, punctuation_chars="();<>|&")
        lex.whitespace_split = True
        return list(lex)
    except ValueError:
        return None


def _shell_segments(command):
    """Command segments of a shell snippet (split on ; && || | > < ( )).
    None when shlex can't parse — caller falls back to regex (same
    conservative route as repo-gate)."""
    toks = _shell_tokens(command)
    if toks is None:
        return None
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


def _redirect_targets(command):
    """File targets of `>`/`>>`/`&>`; `2>&1`/`>&-` are fd ops.
    Token-based: `>` inside quotes is not a redirect."""
    toks = _shell_tokens(command)
    if toks is None:
        return None
    out, i = [], 0
    while i < len(toks):
        t = toks[i]
        if t in (">", ">>", ">|", "&>", "&>>") or (
                t == ">&" and i + 1 < len(toks)
                and toks[i + 1] not in ("-", "&")
                and not toks[i + 1].isdigit()):
            if (i + 1 < len(toks)
                    and not re.fullmatch(r"[();<>|&]+", toks[i + 1])):
                out.append(toks[i + 1])
                i += 2
                continue
        i += 1
    return out


def _strip_wrappers(toks):
    """Drop leading wrappers (sudo/env -i/nice/timeout/xargs/nohup/
    command/builtin/exec) and VAR=x assignments, so `sudo rm f`
    classifies like `rm f`. Loops to unwrap chains (`sudo timeout 5`)."""
    t = list(toks)
    for _ in range(8):
        while t and re.match(r"^[A-Za-z_]\w*=", t[0]):
            t = t[1:]
        if not t:
            return []
        n = Path(t[0]).name.lower()
        if n == "env":
            t = t[1:]
            while t and (t[0].startswith("-")
                         or re.match(r"^[A-Za-z_]\w*=", t[0])):
                t = t[2:] if t[0] in WRAPPER_VALUE_FLAGS["env"] else t[1:]
            continue
        vals = WRAPPER_VALUE_FLAGS.get(n)
        if n in WRAPPER_PLAIN or vals is not None:
            t = t[1:]
            while t and t[0].startswith("-"):
                t = t[2:] if vals and t[0] in vals else t[1:]
            if n in WRAPPER_SKIP_POSITIONAL \
                    and t and not t[0].startswith("-"):
                t = t[1:]
            continue
        break
    return t


def parse_git_invocation(tokens):
    """`git <global-flags> <subcommand> <args>` -> (sub, args, cdirs)."""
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
            i += 1  # unknown global flag: skip token (repo-gate heuristic)
        else:
            break
    if i >= len(tokens):
        return None, [], cdirs
    return tokens[i], tokens[i + 1:], cdirs


def _git_repo_dir(cdirs):
    """Dir the git invocation operates on (last -C wins); None outside ROOT."""
    if not cdirs:
        return ROOT
    d = cdirs[-1]
    base = (Path(d) if os.path.isabs(d) else ROOT / d).resolve()
    if base == ROOT or ROOT in base.parents:
        return base
    return None


def _git_mutates(sub, args):
    """Whether this git invocation writes worktree/index/history."""
    if sub not in GIT_MUTATING:
        return False
    if sub == "clean":
        if any(a in ("-n", "--dry-run")
               or re.fullmatch(r"-[a-zA-Z]*n[a-zA-Z]*", a)
               for a in args):
            return False
        return any(
            a in ("-f", "--force", "-i", "--interactive")
            or re.fullmatch(r"-[a-zA-Z]*[fi][a-zA-Z]*", a)
            for a in args)
    if sub == "stash":
        # bare `git stash` is `push`; `stash list`/`show` are read-only.
        return not args or args[0].startswith("-") \
            or args[0] in GIT_STASH_MUTATING
    if sub == "commit":
        return "--dry-run" not in args
    return True


def _interp_sig(name, args):
    """Opaque-channel signature for an interpreter call: inline code
    (-c/-e/--eval/-r/--print/-Command/-EncodedCommand; perl/ruby -pe/-ne
    clusters) or stdin (`interp -`). Script-file/-m runs stay free —
    the file or module on disk is inspectable, unlike inline code."""
    if name == "deno" and args and args[0] == "eval":
        return "deno-eval"
    for a in args:
        if a in INTERP_INLINE_FLAGS:
            return name + "-inline"
        if name in ("perl", "ruby") \
                and re.fullmatch(r"-[a-z]{1,4}", a) and "e" in a:
            return name + "-inline"
    if args and args[-1] == "-":
        return name + "-stdin"
    return None


def _unrecognized_raw(command):
    """Raw-text exec-unrecognized signatures: download-execute
    (`curl|sh`), interpreter fed via stdin/heredoc, decoders writing
    files, `find -delete/-exec`."""
    for sig, rx in (("download-exec", DOWNLOAD_EXEC_RE),
                    ("interp-stdin", INTERP_STDIN_RE),
                    ("decoder-write", DECODER_RE),
                    ("find-mutate", FIND_MUTATE_RE)):
        if rx.search(command):
            return sig
    return None


def _dir_target_expands(nonflag):
    """`cp/mv src dir/` effective targets: dir/basename(src) — parity with
    repo-gate: a dir destination writes the file inside it."""
    if len(nonflag) < 2:
        return []
    d = nonflag[-1]
    if _opaque(d):
        return []
    drel = _rel(d)
    if not drel or not ((ROOT / drel.lstrip("/")).is_dir()
                        or d.endswith("/")):
        return []
    return [d.rstrip("/") + "/" + Path(s).name
            for s in nonflag[:-1] if not _opaque(s)]


def _opaque(tok):
    return bool(OPAQUE_TOKEN_RE.search(tok))


def exec_scan(command, _depth=0):
    """(targets[(path, destructive)], unknown, unrecognized_sig) — write
    targets of a shell snippet. unknown: a write action whose target
    cannot be resolved (unparseable shell, opaque substitutions,
    extractors, patch) — gates conservatively as a project mutation.
    unrecognized: signature of an opaque write-capable channel that
    cannot be statically proven read-only — observability only."""
    targets, unknown, unrec = [], False, None
    rt = _redirect_targets(command)
    if rt is None:
        rt = [m.group(1) for m in REDIRECT_TARGET_RE.finditer(command)]
    for t in rt:
        if t.startswith("&") or t.startswith("/dev/"):
            continue
        if _opaque(t):
            unknown = True
        else:
            targets.append((t, False))
    segs = _shell_segments(command)
    if segs is None:
        # Unparseable shell: conservative regex fallback — mutating
        # substrings still gate (write action, unknown targets).
        for m in MUTATING_CMD_RE.finditer(command):
            nm = re.match(r"[;&|\s]*(\S+)", m.group(0))
            cname = Path(nm.group(1)).name.lower() if nm else ""
            destr = cname in DESTRUCTIVE_CMDS or cname == "git"
            for tok in m.group(1).split():
                if tok.startswith("-") or tok in ("&&", "||"):
                    continue
                if _opaque(tok):
                    unknown = True
                else:
                    targets.append((tok, destr))
        if re.search(
                r"\bgit\b[^;&|]*\b(?:add|commit|apply|checkout|restore|"
                r"mv|rm|switch|reset|pull|merge|rebase|stash|"
                r"cherry-pick|revert|am|init|clean)\b",
                command, re.IGNORECASE):
            unknown = True
        return targets, unknown, _unrecognized_raw(command)
    for seg in segs:
        toks = _strip_wrappers(seg)
        if not toks:
            continue
        name = Path(toks[0]).name.lower()
        args = toks[1:]
        # `xargs rm` feeds targets from stdin: the inner command is
        # recognized but its args are unresolvable — gate conservatively.
        if Path(seg[0]).name.lower() == "xargs" and toks != seg \
                and (name in SEG_WRITE_CMDS or name in INPLACE_CMDS
                     or name == "git" or name == "xargs"):
            unknown = True
        if name in SHELL_NAMES:
            c_idx = next((i for i, a in enumerate(args)
                          if a.startswith("-") and a != "--"
                          and "c" in a[1:]), -1)
            if c_idx != -1:
                if c_idx + 1 < len(args) and _depth < 3:
                    t2, u2, r2 = exec_scan(args[c_idx + 1], _depth + 1)
                    targets += t2
                    unknown = unknown or u2
                    unrec = unrec or r2
                elif c_idx + 1 < len(args):
                    unknown = True
            elif not args or "-" in args or "-s" in args:
                unrec = unrec or (name + "-stdin")
            continue
        if name == "eval":
            if args and _depth < 3:
                t2, u2, r2 = exec_scan(" ".join(args), _depth + 1)
                targets += t2
                unknown = unknown or u2
                unrec = unrec or r2
            continue
        if name == "git":
            sub, gargs, cdirs = parse_git_invocation(toks)
            if sub and _git_repo_dir(cdirs) is not None \
                    and _git_mutates(sub, gargs):
                # Mutating git writes repo metadata/history too; do not
                # exempt it just because the only visible arg looks like
                # a process artifact (e.g. `-m CHECKPOINT.md`).
                unknown = True
                destr = sub in GIT_DESTRUCTIVE
                for a in gargs:
                    if a.startswith("-"):
                        continue
                    if _opaque(a):
                        unknown = True
                    else:
                        targets.append((a, destr))
            continue
        if name in INPLACE_CMDS:
            if any(a == "--in-place"
                   or re.fullmatch(r"-[a-zA-Z]*i[a-zA-Z]*", a)
                   for a in args):
                skip = False
                for a in args:
                    if skip:
                        skip = False
                        continue
                    if a in ("-e", "-E", "-f", "-r"):
                        skip = True
                        continue
                    if a.startswith("-"):
                        continue
                    if _opaque(a):
                        unknown = True
                    else:
                        targets.append((a, False))
            continue
        if INTERP_NAME_RE.match(name):
            unrec = unrec or _interp_sig(name, args)
            continue
        if name in RUNNER_NAMES:
            unrec = unrec or "runner-exec"
            continue
        if name in ("tar", "bsdtar"):
            mode = ""
            for a in args:
                if a in ("--extract", "--create", "--get"):
                    mode = "x"
                    break
                if a in ("--list", "--diff", "--compare"):
                    mode = "t"
                    break
                if re.fullmatch(r"-?[a-z]+", a):
                    mode = a.lstrip("-")
                    break
            if "t" in mode:
                continue
            if "x" in mode or "c" in mode:
                unknown = True
                skip = False
                for a in args:
                    if skip:
                        skip = False
                        continue
                    if a in ("-C", "-f", "--file", "--directory", "-b",
                             "--blocking-factor", "-V"):
                        skip = True
                        continue
                    if a.startswith("-") or re.fullmatch(r"[a-z]+", a):
                        continue
                    if _opaque(a):
                        unknown = True
                    else:
                        targets.append((a, False))
            continue
        if name in ("patch", "gpatch"):
            unknown = True
            skip = False
            for a in args:
                if skip:
                    skip = False
                    continue
                if a in PATCH_VALUE_FLAGS:
                    skip = True
                    continue
                if a.startswith("-"):
                    continue
                if _opaque(a):
                    unknown = True
                else:
                    targets.append((a, False))
            continue
        if name in SEG_EXTRACT_CMDS:
            unknown = True
            skip = False
            for a in args:
                if skip:
                    skip = False
                    continue
                if a in EXTRACT_VALUE_FLAGS:
                    skip = True
                    continue
                if a.startswith("-"):
                    continue
                if _opaque(a):
                    unknown = True
                else:
                    targets.append((a, False))
            continue
        if name == "find":
            if any(a in FIND_MUTATING_FLAGS for a in args):
                unknown = True
                unrec = unrec or "find-mutate"
            continue
        selector = SEG_WRITE_CMDS.get(name)
        if selector == "of=":
            for a in args:
                if a.startswith("of="):
                    t = a[3:]
                    if _opaque(t):
                        unknown = True
                    else:
                        targets.append((t, False))
            continue
        if selector:
            vflags = SEG_CMD_VALUE_FLAGS.get(name, ())
            nonflag, skip = [], False
            for a in args:
                if skip:
                    skip = False
                    continue
                if a in vflags:
                    skip = True
                    continue
                if a.startswith("-"):
                    continue
                nonflag.append(a)
            destr = name in DESTRUCTIVE_CMDS
            cand = (nonflag if selector == "all" else
                    nonflag[1:] if selector == "rest" else nonflag[-1:])
            for t in cand:
                if _opaque(t):
                    unknown = True
                else:
                    targets.append((t, destr))
            if name in ("cp", "mv", "ln", "scp", "rsync", "install"):
                for t in _dir_target_expands(nonflag):
                    targets.append((t, destr))
            continue
    if unrec is None:
        unrec = _unrecognized_raw(command)
    return targets, unknown, unrec


def exec_write_targets(command):
    """Paths a shell snippet likely writes to (P6: shlex segments, git
    invocations past global flags, wrapper stripping, cp/mv -> dir/
    basename expansion — parity with scripts/repo-gate.py)."""
    return [t for t, _ in exec_scan(command)[0]]


def hook_owned_ancestor(path):
    """Repo-relative dir containing hook-owned files — destructive
    rm/mv/clean on it silently removes the control plane ('.'/'./' = ROOT)."""
    rel = _rel(path)
    if rel is None:
        return None
    r = rel.rstrip("/")
    if r in ("", "/", "/."):
        return rel
    prefix = r + "/"
    if any(owned.startswith(prefix) for owned in HOOK_OWNED_SUFFIXES):
        return rel
    return None


def _exec_unrecognized_note(sig):
    return ("exec-unrecognized: " + sig + " — hook не может доказать, "
            "что команда read-only (inline-код/stdin/download-execute/"
            "непрозрачная запись); событие записано в "
            ".devin/process-events.jsonl. Если команда меняет "
            "project-файлы — нужны валидные CHECKPOINT.md и "
            ".devin/stage-log.md, как для edit/write.")


def _exec_unrecognized(sig, tool, payload):
    """Observability-only path for write-capable channels outside the
    known patterns: event + context warning, never a block — arbitrary
    shell cannot be proven (P6.4)."""
    note = _exec_unrecognized_note(sig)
    log_event("exec-unrecognized", hook="pre", tool=tool,
              decision="warn", signature=sig, reason=note,
              session_id=payload.get("session_id"),
              prompt_id=payload.get("prompt_id"))
    context("PreToolUse", "process-gate: " + note)


def tool_targets(tool, tool_input):
    if tool == "apply_patch":
        return apply_patch_targets(tool_input)
    p = (tool_input.get("file_path") or tool_input.get("path")
         or tool_input.get("notebook_path") or "")
    return [p] if p else []


def find_overrides(prompt):
    """Имена и совпавшие фрагменты пользовательских overrides в prompt."""
    found = {}
    for name, rx in OVERRIDE_RES.items():
        m = rx.search(prompt or "")
        if m:
            found[name] = m.group(0)
    return found


def classify(prompt):
    """Детерминированная классификация (P3).

    verdict-цепочка: overrides -> mutation-intent -> question-strong ->
    nontrivial -> question-weak/short -> ambiguous (fail-closed
    в active). matched_rule пишется в events, чтобы промах
    классификации был виден.
    """
    overrides = find_overrides(prompt)
    result = {
        "active": False, "subagent": False, "review": False,
        "ambiguous": False, "mode": "normal",
        "overrides": overrides, "conflicts": [],
        "matched_rule": "empty", "disabled_gates": [],
    }
    if not prompt or not prompt.strip():
        result["overrides"] = {}
        return result

    strict = "strict" in overrides
    manual = "manual" in overrides
    # strict сильнее всех остальных overrides: это явный opt-in процесса.
    for weaker in ("no-harness", "manual", "no-subagents", "no-review"):
        if strict and weaker in overrides:
            result["conflicts"].append(f"strict > {weaker}")
            overrides.pop(weaker, None)
            manual = False
    if strict:
        result["mode"] = "strict"
    elif manual:
        result["mode"] = "manual"

    mutation = bool(
        MUTATION_VERB_RE.search(prompt) and MUTATION_TARGET_RE.search(prompt))
    nontrivial = bool(NONTRIVIAL_RE.search(prompt))
    verb = bool(MUTATION_VERB_RE.search(prompt))
    # Сильная вопросительная форма (стоп-слово в начале) сильнее nontrivial:
    # «что такое ревью?» — вопрос о понятии. Слабая («?» в конце императива)
    # слабее: «разбери GDD?» остаётся активной задачей.
    question_strong = bool(QUESTION_RE.search(prompt) and not verb)
    question_weak = bool(
        prompt.rstrip().endswith("?") and not verb and not question_strong)
    short_trivial = len(prompt.strip()) < 40 and not verb
    # override-only prompt: только директивы и слова-паразиты, без
    # содержательной части — это управление текущей задачей, а не новая
    # задача («без субагентов» содержит «баг» и ложно ловит nontrivial;
    # merge в существующий state сохраняет остальные требования задачи).
    stripped = prompt
    for frag in overrides.values():
        stripped = stripped.replace(frag, " ")
    stripped = FILLER_RE.sub(" ", stripped)
    result["override_only"] = bool(overrides) and not re.search(
        r"\w{4,}", stripped)

    if not strict and "no-harness" in overrides:
        result["matched_rule"] = "override:no-harness"
        result["disabled_gates"] = ["process"]
        return result
    if result["override_only"]:
        # Директивный prompt без содержательной части — управление текущей
        # задачей, а не новая задача. Без активной задачи он не должен сам
        # активировать процесс («без ревью» ловит nontrivial по «ревью»,
        # «без субагентов» — по «баг»); merge делает handle_prompt.
        result["matched_rule"] = "override-only"
        return result
    if strict:
        result.update(active=True, matched_rule="override:strict")
    elif manual:
        result.update(active=True, matched_rule="override:manual")
    elif mutation:
        result.update(active=True, matched_rule="mutation-intent")
    elif question_strong:
        result["matched_rule"] = "question-form"
        return result
    elif nontrivial:
        result.update(active=True, matched_rule="nontrivial-re")
    elif question_weak or short_trivial:
        result["matched_rule"] = (
            "question-form" if question_weak else "short-prompt")
        return result
    else:
        # Неоднозначный prompt: LLM-классификатора на платформе нет
        # (prompt-hooks не имеют эффекта на UserPromptSubmit, verified
        # 2026-12-07) — fail-closed в active, разметка через ambiguous.
        result.update(active=True, ambiguous=True,
                      matched_rule="ambiguous-fallback")

    if result["active"]:
        result["subagent"] = strict or (
            bool(SUBAGENT_RE.search(prompt))
            and "no-subagents" not in overrides)
        result["review"] = strict or (
            bool(REVIEW_RE.search(prompt))
            and "no-review" not in overrides)
        if "no-subagents" in overrides and not strict:
            result["disabled_gates"].append("subagent")
        if "no-review" in overrides and not strict:
            result["disabled_gates"].append("review")
        if manual:
            result["disabled_gates"].append("blocking")
    return result


def _overrides_summary(state):
    """Человеко-читаемое «какой gate и почему выключен» для reasons/context."""
    over = state.get("overrides") or {}
    if not over:
        return ""
    names = {
        "no-harness": "весь процесс",
        "no-subagents": "subagent gate",
        "no-review": "review gate",
        "strict": "strict-режим",
        "manual": "manual-режим",
        "fanout-extend": "fanout-лимит снят",
    }
    parts = [f"{names.get(k, k)} («{v}»)" for k, v in over.items()]
    return "Overrides: " + "; ".join(parts) + "."



# --- artifact validators (P1) ---------------------------------------------
# Errors name the concrete missing/invalid field, never just "invalid".
# Warnings cover soft-migration cases (legacy files without the new
# machine-readable fields) — visible in events, not a silent block.

def is_placeholder(line):
    """Empty or template-junk line: '<объём>', 'TODO', '...', '—'."""
    s = re.sub(r"^[\s>*•\-]+", "", line).strip()
    if not s:
        return True
    return bool(_PLACEHOLDER_TOKEN_RE.fullmatch(s))


def _strip_frontmatter(text):
    """(frontmatter dict, body). Simple key: value / key + '- item' lists."""
    if not text.startswith("---"):
        return {}, text
    lines = text.split("\n")
    if lines[0].strip() != "---":
        return {}, text
    end = None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end = i
            break
    if end is None:
        return {}, text
    fm, key = {}, None
    for ln in lines[1:end]:
        m = re.match(r"^([A-Za-z_][\w-]*)\s*:\s*(.*)$", ln)
        if m:
            key = m.group(1)
            val = m.group(2).strip()
            if val.lower() in ("true", "false"):
                fm[key] = val.lower() == "true"
            else:
                fm[key] = val if val else []
        elif key and re.match(r"^\s+-\s+", ln):
            if not isinstance(fm[key], list):
                fm[key] = [fm[key]]
            fm[key].append(re.sub(r"^\s+-\s+", "", ln).strip())
    return fm, "\n".join(lines[end + 1:])


def _md_sections(text):
    """Ordered [(heading, body)] for '##'..'######' headings."""
    out, cur, buf = [], None, []
    for ln in text.splitlines():
        m = re.match(r"^#{2,6}\s+(.*?)\s*#*\s*$", ln)
        if m:
            if cur is not None:
                out.append((cur, "\n".join(buf)))
            cur, buf = m.group(1).strip(), []
        elif cur is not None:
            buf.append(ln)
    if cur is not None:
        out.append((cur, "\n".join(buf)))
    return out


def _section_body(sections, name):
    for h, b in sections:
        if h.lower().startswith(name.lower()):
            return b
    return None


def _field_value(text, name):
    """Value of a '- Name: value' field. A field with an empty inline value
    collects indented/bullet continuation lines ('- Pending:\\n  - x').
    Returns None if the field is absent; '' if present but empty."""
    lines = text.splitlines()
    pat = re.compile(
        r"^(\s*)[-*]?\s*" + re.escape(name) + r"\s*[:：]\s*(.*?)\s*$",
        re.IGNORECASE)
    for i, ln in enumerate(lines):
        m = pat.match(ln)
        if not m:
            continue
        indent = len(m.group(1))
        parts = [m.group(2)] if m.group(2) else []
        for ln2 in lines[i + 1:]:
            if not ln2.strip():
                if parts:
                    break
                continue
            if re.match(r"^#{1,6}\s", ln2):
                break
            ind = len(ln2) - len(ln2.lstrip())
            if ind > indent:
                parts.append(ln2.strip())
                continue
            break
        if parts:
            return "; ".join(parts)
        return ""
    return None


def _non_placeholder_lines(body):
    return [ln for ln in body.splitlines()
            if ln.strip() and not is_placeholder(ln)]


def validate_checkpoint(path):
    errors, warnings = [], []
    try:
        text = path.read_text(encoding="utf-8")
    except Exception as e:
        return [f"не читается ({e!r})"], warnings
    if not text.strip():
        return ["файл пуст"], warnings
    fm, body = _strip_frontmatter(text)
    if str(fm.get("emergency") or "").lower() in ("true", "yes", "1"):
        errors.append(
            "это аварийный snapshot, записанный hook перед компакцией — "
            "нужен полноценный checkpoint через /process-story:checkpoint")
    if not fm:
        warnings.append(
            "нет frontmatter — legacy-формат; "
            "миграция: пересохрани через /process-story:checkpoint")
    else:
        # frontmatter присутствует → валидируется по schema (created и т.д.)
        for e in _schema_errors(
                fm, _load_schema("checkpoint-frontmatter.schema.json"),
                "frontmatter."):
            errors.append(e)
    sections = _md_sections(body)
    for name in CHECKPOINT_SECTIONS:
        b = _section_body(sections, name)
        if b is None:
            errors.append(f"отсутствует секция «{name}»")
        elif not _non_placeholder_lines(b):
            errors.append(f"секция «{name}» пустая или шаблонная")
    return errors, warnings


def validate_stage_log(path):
    errors, warnings = [], []
    try:
        text = path.read_text(encoding="utf-8")
    except Exception as e:
        return [f"не читается ({e!r})"], warnings
    if not text.strip():
        return ["файл пуст"], warnings
    sections = _md_sections(text)
    has_current = _section_body(sections, "Текущее состояние") is not None
    entry_heads = [h for h, _ in sections if h.lower().startswith("этап")]
    if not has_current and not entry_heads:
        errors.append("нет секции «Текущее состояние» и ни одной записи «### Этап»")
    pending = _field_value(text, "pending")
    if pending is None:
        errors.append("нет поля Pending — pending обязан быть явным "
                      "(минимум «Pending: нет»)")
    elif not pending.strip() or is_placeholder(pending):
        errors.append("поле Pending пустое или шаблонная заглушка, "
                      "а не содержимое")
    if not (_field_value(text, "гейты") or _field_value(text, "проверки")
            or _field_value(text, "ревью")):
        errors.append("нет статуса проверок — поле «Гейты», «Проверки» или «Ревью»")
    # Schema-driven check of the normalized entry records (date pattern).
    norm = {"entries": []}
    for h, b in sections:
        if h.lower().startswith("этап"):
            ent = {"name": h}
            dm = re.search(r"(\d{4}-\d{2}-\d{2})", h)
            if dm:
                ent["date"] = dm.group(1)
            ent["pending"] = _field_value(b, "pending") or ""
            norm["entries"].append(ent)
    if pending is not None:
        norm["pending"] = pending
    for e in _schema_errors(
            norm, _load_schema("stage-log-entry.schema.json")):
        if e.startswith("pending"):
            continue  # уже названо выше содержательным сообщением
        errors.append(e)
    return errors, warnings


def _workflow_entries(text):
    entries, cur_head, cur_date, buf = [], None, None, []
    for ln in text.splitlines():
        m = re.match(r"^##\s+(.*?)\s*$", ln)
        if m:
            if cur_head is not None:
                entries.append((cur_head, cur_date, "\n".join(buf)))
            cur_head = m.group(1).strip()
            dm = re.match(r"(\d{4}-\d{2}-\d{2})", cur_head)
            cur_date = dm.group(1) if dm else None
            buf = []
        elif cur_head is not None:
            buf.append(ln)
    if cur_head is not None:
        entries.append((cur_head, cur_date, "\n".join(buf)))
    return entries


def validate_workflow_log(path):
    errors, warnings = [], []
    try:
        text = path.read_text(encoding="utf-8")
    except Exception as e:
        return [f"не читается ({e!r})"], warnings
    if not text.strip():
        return ["файл пуст"], warnings
    entries = _workflow_entries(text)
    if not entries:
        errors.append("нет записей формата «## ГГГГ-ММ-ДД — <этап>: <что>»")
        return errors, warnings
    head, date, body = entries[-1]
    label = head[:60]
    scope = re.sub(r"^\d{4}-\d{2}-\d{2}\s*[-—:]?\s*", "", head).strip()
    actions = [ln.strip() for ln in body.splitlines()
               if BULLET_RE.match(ln) and not is_placeholder(ln)]
    pending_val = _field_value(body, "pending")
    has_pending = bool(pending_val and pending_val.strip()
                       and not is_placeholder(pending_val)) \
        or bool(WF_PENDING_FIELD_RE.search(body))
    has_verification = bool(WF_VERIFY_RE.search(body))
    norm = {"scope": scope}
    if date:
        norm["date"] = date
    if actions:
        norm["actions"] = actions
    if has_verification:
        norm["verification"] = body.strip()[:500]
    if has_pending:
        norm["pending"] = pending_val or "pending"
    for e in _schema_errors(
            norm, _load_schema("workflow-log-entry.schema.json")):
        if e.startswith("date"):
            errors.append(
                f"запись «{label}» без даты ГГГГ-ММ-ДД в заголовке")
        elif e.startswith("actions"):
            errors.append(f"запись «{label}» без фактических действий "
                          "(нужен непустой буллет «- …»)")
        else:
            errors.append(f"запись «{label}»: {e}")
    if actions and not (has_verification or has_pending):
        errors.append(f"запись «{label}» без итога проверки "
                      "и без явного pending")
    return errors, warnings


def validate_artifact(path, kind):
    if kind == "checkpoint":
        return validate_checkpoint(path)
    if kind == "stage-log":
        return validate_stage_log(path)
    if kind == "workflow-log":
        return validate_workflow_log(path)
    return [], []


_KIND_BY_REL = {
    "/CHECKPOINT.md": "checkpoint",
    "/.devin/stage-log.md": "stage-log",
    "/.devin/workflow-log.md": "workflow-log",
}


def _artifact_kind_for_path(path):
    rel = _rel(path)
    kind = _KIND_BY_REL.get(rel or "")
    if not kind:
        return None, None
    return kind, ROOT / rel.lstrip("/")


def _stale_for_task(state, path, kind):
    """True if the artifact predates the current task. Checkpoint freshness
    uses frontmatter `created` when present; otherwise mtime. Stale-but-valid
    is a warning (soft migration), not a block."""
    since = float(state.get("started_epoch") or 0)
    if not since:
        return False
    if kind == "checkpoint":
        try:
            fm, _ = _strip_frontmatter(path.read_text(encoding="utf-8"))
        except Exception:
            fm = {}
        created = fm.get("created")
        if isinstance(created, str) and created:
            try:
                ts = datetime.fromisoformat(
                    created.replace("Z", "+00:00")).timestamp()
                return ts < since - 60
            except Exception:
                pass
    try:
        return path.stat().st_mtime < since
    except OSError:
        return False


def artifact_problems(state, include_workflow=False):
    """(problems, warnings): validity replaces the P0 mtime check."""
    arts = [("CHECKPOINT.md", ROOT / "CHECKPOINT.md", "checkpoint"),
            (".devin/stage-log.md", DEVIN_DIR / "stage-log.md", "stage-log")]
    if include_workflow:
        arts.append((".devin/workflow-log.md",
                     DEVIN_DIR / "workflow-log.md", "workflow-log"))
    problems, warnings = [], []
    for label, path, kind in arts:
        if not path.exists():
            problems.append(f"{label}: отсутствует")
            continue
        errors, warns = validate_artifact(path, kind)
        problems += [f"{label}: {e}" for e in errors]
        warnings += [f"{label}: {w}" for w in warns]
        if not errors and _stale_for_task(state, path, kind):
            warnings.append(
                f"{label}: старше начала текущей задачи — "
                "обнови, если он про другую работу")
    return problems, warnings


# --- hook handlers ---------------------------------------------------------

def prompt_context(state):
    req = state["requirements"]
    mode = state.get("mode") or "normal"
    lines = [
        "PROCESS-GATE ACTIVE: задача классифицирована как нетривиальная. Порядок обязателен, не advisory:",
        "1) Сначала /process-story:story-loop: цель, границы, AC/источник истины, verdict READY/NEEDS WORK/BLOCKED.",
        "2) До первой project mutation создай/обнови валидные CHECKPOINT.md и .devin/stage-log.md — проверяется содержимое (обязательные секции, «Следующее действие», явный Pending), пустой файл gate не закрывает.",
    ]
    if req.get("subagent"):
        lines.append(
            "3) Для разведки/веерных чтений (>3–5 файлов) обязателен run_subagent с profile=subagent_explore; архитектура/design — explore + reviewer или plan-reviewer (routing matrix); это явное требование правила проекта, а не опция."
        )
    if req.get("review"):
        lines.append(
            "4) Перед финальным done/approval обязателен run_subagent с profile=reviewer (реализация, реверс) или plan-reviewer (design против плана) через /process-verify:review-gate; self-review и субагент другого профиля review-gate не закрывают."
        )
    lines.append(
        "5) Перед завершением обнови .devin/workflow-log.md записью «дата — действия — итог проверки или явный pending»."
    )
    if state.get("ambiguous"):
        lines.append(
            "Классификация: prompt неоднозначен — процесс активирован консервативно (fail-closed). Если задача окажется тривиальной и read-only, недостающие gates декларируй pending с причиной — молчаливый пропуск запрещён."
        )
    if mode == "strict":
        lines.append(
            "process:strict: все gates обязательны; pending-декларации и stop_hook_active gate не освобождают. Единственный выход — выполнить gates."
        )
    elif mode == "manual":
        lines.append(
            "process:manual: gates отслеживаются как напоминания без blocking. Невыполненные gates обязан назвать в финальном отчёте как pending(manual-режим)."
        )
    over = _overrides_summary(state)
    if over:
        lines.append(over)
    if state.get("needs_restore"):
        lines.append(
            "NEEDS-RESTORE: контекст был сжат при активной задаче — до "
            "любой project mutation обязателен restore-протокол: прочитай "
            ".devin/emergency-checkpoint.md (ветка, HEAD, dirty-файлы, "
            "исходный prompt, следующий шаг, pending), сверь branch/HEAD/"
            "dirty с git status, затем /process-story:restore или запиши "
            "валидный CHECKPOINT.md — переход restored снимет флаг.")
        _comp_n = int(state.get("compactions_since_checkpoint") or 0)
        if _comp_n >= 2:
            lines.append(
                f"DEGRADED-STATE: {_comp_n} компакций без нового "
                "checkpoint — состояние деградирует; после restore "
                "рассмотри /process-story:session-handoff в новую сессию.")
    lines.extend([
        "Plan/Ask: выполняй все read-only gates полностью, но не изменяй проект. Если запись артефакта или run_subagent технически недоступны, явно пометь gate=pending и назови ограничение режима; не выдавай процесс как выполненный.",
        "Пользовательские overrides: «без harness» / «без лишних шагов» / «просто сделай» — процесс выкл для prompt; «без субагентов» — subagent gate выкл; «без ревью» — review gate выкл; «process:strict» — все gates обязательны без pending; «process:manual» — напоминания без блокировок. Overrides действуют только на process gates.",
    ])
    return "\n".join(lines)


def apply_overrides(state, overrides):
    """Долить новые overrides в существующее активное состояние (P3):
    «без ревью»/«без субагентов»/режимы, пришедшие следущим prompt'ом,
    снимают/включают свои gates в текущей задаче. no-harness обрабатывается
    отдельной веткой (новая inactive-запись). Возвращает
    (changed, conflicts): strict сильнее weaker overrides — конфликтные
    директивы не мержатся, а ранее записанные weaker overrides снимаются,
    чтобы state не показывал выключенный gate при включённом strict."""
    if not overrides:
        return False, []
    merged = state.setdefault("overrides", {})
    changed = False
    conflicts = []
    strict = "strict" in overrides
    if strict:
        state["mode"] = "strict"
        changed = True
    effective_strict = strict or state.get("mode") == "strict"
    for name, frag in overrides.items():
        if name == "no-harness":
            continue
        if effective_strict and name in ("manual", "no-subagents", "no-review"):
            conflicts.append(f"strict > {name}")
            continue
        if name not in merged:
            merged[name] = frag
            changed = True
    if effective_strict:
        for weaker in ("manual", "no-subagents", "no-review"):
            if merged.pop(weaker, None) is not None:
                conflicts.append(f"strict > {weaker}")
                changed = True
    if "fanout-extend" in overrides and not state.get("fanout_override"):
        state["fanout_override"] = True
        changed = True
    req = state.setdefault("requirements", {})
    if strict:
        for k in ("artifacts", "subagent", "review", "workflow_log"):
            req[k] = True
        changed = True
    elif "manual" in overrides and state.get("mode") != "strict":
        if state.get("mode") != "manual":
            state["mode"] = "manual"
            changed = True
    if state.get("mode") != "strict":
        if "no-subagents" in overrides and req.get("subagent"):
            req["subagent"] = False
            changed = True
        if "no-review" in overrides and req.get("review"):
            req["review"] = False
            changed = True
    gates = set(state.get("disabled_gates") or [])
    if state.get("mode") == "strict":
        gates.discard("subagent")
        gates.discard("review")
        gates.discard("blocking")
    else:
        if "no-subagents" in overrides:
            gates.add("subagent")
        if "no-review" in overrides:
            gates.add("review")
        if state.get("mode") == "manual":
            gates.add("blocking")
    state["disabled_gates"] = sorted(gates)
    return changed, conflicts


def handle_prompt(payload):
    prompt = payload.get("prompt") or ""
    kind = classify(prompt)
    now = time.time()
    existing = load_state()
    same_session = (
        payload.get("session_id")
        and existing.get("session_id")
        and payload.get("session_id") == existing.get("session_id")
    )
    # session_id может отсутствовать в payload — тогда restore-требование
    # консервативно считается относящимся к этой сессии (лучше лишний
    # блок, чем тихая потеря needs_restore).
    restore_session = same_session or not payload.get("session_id")
    explicit_bypass = "no-harness" in (kind.get("overrides") or {})
    # P5-recovery: детерминированная промоция маркера PreCompact на первом
    # гарантированном событии — следующий промт после компакции всегда
    # доходит, PostCompaction здесь только ускоритель. «без harness» и
    # промт другой сессии промоции не делают: флаг умирает вместе со
    # старым state. Merge-ветка ниже подхватывает мутации existing; новая
    # задача получает needs_restore через carry-блок.
    if existing.get("compaction_pending") and restore_session \
            and not explicit_bypass:
        _promote_compaction_pending(existing, payload)
    log_event("classify", hook="prompt", decision="classify",
              active=kind["active"],
              subagent=kind["subagent"], review=kind["review"],
              ambiguous=kind["ambiguous"] or None,
              mode=kind["mode"] if kind["mode"] != "normal" else None,
              matched_rule=kind["matched_rule"],
              overrides=sorted(kind.get("overrides") or []) or None,
              conflicts=kind.get("conflicts") or None,
              session_id=payload.get("session_id"),
              prompt_id=payload.get("prompt_id"))
    if kind["ambiguous"]:
        log_event("classify-ambiguous", hook="prompt", decision="classify",
                  matched_rule=kind["matched_rule"],
                  reason="prompt не покрыт ни активирующими, ни "
                         "деактивирующими правилами — fail-closed в active",
                  session_id=payload.get("session_id"),
                  prompt_id=payload.get("prompt_id"))
    for c in kind.get("conflicts") or []:
        log_event("override-conflict", hook="prompt", decision="classify",
                  reason=f"конфликт overrides, применён {c}",
                  session_id=payload.get("session_id"),
                  prompt_id=payload.get("prompt_id"))

    if (not kind["active"] or kind.get("override_only")) \
            and existing.get("active") and not explicit_bypass \
            and (same_session or (existing.get("needs_restore")
                                  and restore_session)):
        state = existing
        state["prompt_id"] = payload.get("prompt_id")
        state["last_prompt_excerpt"] = prompt[:240]
        changed, oconf = apply_overrides(state, kind.get("overrides") or {})
        for c in oconf:
            log_event("override-conflict", hook="prompt",
                      decision="classify",
                      reason=f"конфликт overrides, применён {c}",
                      session_id=payload.get("session_id"),
                      prompt_id=payload.get("prompt_id"))
        if changed:
            log_event("overrides-applied", hook="prompt",
                      decision="classify",
                      overrides=sorted(state.get("overrides") or {}),
                      disabled_gates=state.get("disabled_gates") or None,
                      session_id=payload.get("session_id"),
                      prompt_id=payload.get("prompt_id"))
        try:
            save_state(state)
        except Exception:
            pass
        over = _overrides_summary(state)
        mode = state.get("mode") or "normal"
        extra = (" " + over) if over else ""
        if mode == "manual":
            extra += " manual-режим: gates — напоминания без блокировок."
        if state.get("needs_restore"):
            extra += (" NEEDS-RESTORE: после компакции до первой project "
                      "mutation обязателен restore по "
                      ".devin/emergency-checkpoint.md — прочитай, сверь "
                      "branch/HEAD/git status, затем /process-story:restore "
                      "или валидный CHECKPOINT.md.")
        context("UserPromptSubmit",
                "PROCESS-GATE STILL ACTIVE: продолжается нетривиальная задача этой сессии. Не завершай её молча: недостающие checkpoint/stage-log/subagent/review/workflow-log gates либо закрываются, либо явно отчитываются как pending с причиной режима/инструмента." + extra)
        return

    state = {
        "version": 2,
        "session_id": payload.get("session_id"),
        "prompt_id": payload.get("prompt_id"),
        "active": kind["active"],
        "mode": kind["mode"],
        "ambiguous": kind["ambiguous"],
        "status": "classified" if kind["active"] else "inactive",
        "transitions": [{
            "to": "classified" if kind["active"] else "inactive",
            "ts": utc_now(),
            "trigger": "UserPromptSubmit",
        }],
        "started_epoch": now,
        "started_at": utc_now(),
        "prompt_excerpt": prompt[:240],
        "overrides": kind.get("overrides") or {},
        "disabled_gates": kind.get("disabled_gates") or [],
        "requirements": {
            "artifacts": kind["active"],
            "subagent": kind["subagent"],
            "review": kind["review"],
            "workflow_log": kind["active"],
        },
        "evidence": {
            "subagent_attempted": False,
            "subagent_used": False,
            "reviewer_used": False,
        },
        "invalid_artifacts": {},
    }
    if "fanout-extend" in (kind.get("overrides") or {}):
        state["fanout_override"] = True
    if existing.get("needs_restore") and restore_session \
            and not explicit_bypass and kind["active"]:
        state["needs_restore"] = True
        if existing.get("compactions_since_checkpoint"):
            state["compactions_since_checkpoint"] = \
                existing["compactions_since_checkpoint"]
        log_event("restore-pending-carried", hook="prompt",
                  decision="flag",
                  reason="needs_restore пережил смену задачи: восстановление "
                         "по .devin/emergency-checkpoint.md обязательно до "
                         "мутаций (restore-skill или валидный CHECKPOINT.md)",
                  session_id=payload.get("session_id"),
                  prompt_id=payload.get("prompt_id"))
    try:
        save_state(state)
    except Exception:
        pass
    if kind["active"]:
        context("UserPromptSubmit", prompt_context(state))


def mutation_block_reason(problems):
    return (
        "process-gate: до project mutation нужны валидные процессные артефакты: "
        + "; ".join(problems)
        + ". Форматы — /process-story:checkpoint и /process-story:stage-log "
        "(обязательные секции, конкретное «Следующее действие», явный Pending). "
        "Запись CHECKPOINT.md, .devin/stage-log.md и .devin/workflow-log.md "
        "разрешена; остальные edit/write временно блокируются. "
        "В Plan/Ask не обходи это записью проекта: завершай read-only анализ "
        "и явно помечай mutation gates как pending."
    )


def hook_owned_reason(path):
    return (
        f"process-gate: {_relish(path)} — control-plane файл, его пишет "
        "только hook (state machine и журнал событий); запись сюда отключает "
        "гейт и запрещена. Для восстановления состояния — /process-story:restore."
    )


def hook_owned_ancestor_reason(path):
    return (
        f"process-gate: {_relish(path)} — каталог-предок control-plane "
        "файлов (state/events/emergency-checkpoint пишут только hooks); "
        "rm/mv/clean всего поддерева отключает гейт и запрещён. "
        "Для восстановления состояния — /process-story:restore."
    )


def _log_warnings(hook, warnings):
    for w in warnings:
        log_event("artifact-warning", hook=hook, warning=w)


def _subagent_profile(tool_input):
    return str(tool_input.get("profile") or "").lower()


def _subagent_kind(profile):
    """Вид субагента точным матчем профиля (P4): explore/reviewer/
    plan_reviewer/general/other. Routing matrix: fanout → subagent_explore;
    ревью реализации/реверс → reviewer; design-vs-plan → plan-reviewer.
    Текст задачи на вид не влияет — только profile."""
    return _PROFILE_KIND.get((profile or "").strip().lower(), "other")


def _subagent_calls(state):
    """Записи вызовов run_subagent текущей задачи. Legacy-state (до P4)
    без calls[] читается через синтетические записи: subagent_used →
    «legacy» (закрывает только explore-gate), reviewer_used →
    «legacy-reviewer» (только review-gate) — старая семантика битов
    сохраняется при чтении."""
    evidence = state.get("evidence") or {}
    calls = evidence.get("calls")
    if calls is not None:
        return calls
    legacy = []
    if evidence.get("subagent_used"):
        legacy.append({"kind": "legacy", "status": "ok"})
    if evidence.get("reviewer_used"):
        legacy.append({"kind": "legacy-reviewer", "status": "ok"})
    return legacy


def _ensure_calls(state):
    """calls[] текущей задачи для записи. При первой P4-записи legacy
    bool-биты материализуются в синтетические записи — миграция старого
    state без потери уже засчитанного evidence (обратная совместимость)."""
    evidence = state.setdefault("evidence", {})
    calls = evidence.get("calls")
    if calls is None:
        calls = []
        if evidence.get("subagent_used"):
            calls.append({"kind": "legacy", "status": "ok"})
        if evidence.get("reviewer_used"):
            calls.append({"kind": "legacy-reviewer", "status": "ok"})
        evidence["calls"] = calls
    return calls


def _call_bound(state, rec):
    """Evidence привязан к задаче: вызов из другой задачи/сессии не
    засчитывается (старое доказательство ≠ новое). Записи без полей
    привязки — legacy, считаются относящимися к этому state."""
    if "task_epoch" in rec \
            and rec.get("task_epoch") != state.get("started_epoch"):
        return False
    sid = rec.get("session_id")
    if sid and state.get("session_id") \
            and sid != state.get("session_id"):
        return False
    return True


def _gate_evidence(state, kinds):
    """True, если хотя бы один привязанный нефейленный вызов нужного вида."""
    for c in _subagent_calls(state):
        if c.get("kind") in kinds and c.get("status") != "failed" \
                and _call_bound(state, c):
            return True
    return False


def _sync_evidence_bits(state):
    """Плоские evidence-биты — производные calls[] (observability и
    обратная совместимость чтения); истина — записи вызовов."""
    evidence = state.setdefault("evidence", {})
    evidence["explore_used"] = _gate_evidence(state, ("explore", "legacy"))
    evidence["reviewer_used"] = _gate_evidence(
        state, ("reviewer", "legacy-reviewer"))
    evidence["plan_reviewer_used"] = _gate_evidence(state, ("plan_reviewer",))
    evidence["subagent_used"] = any(
        c.get("status") != "failed" and _call_bound(state, c)
        for c in _subagent_calls(state))


def _prune_calls(calls):
    """Ротация calls[]: свежие 50 записей + последняя нефейленная запись
    каждого gating-вида сверх лимита — иначе evidence закрытого gate
    вытеснялся бы объёмом поздних вызовов."""
    keep, seen = [], set()
    for c in reversed(calls):
        kind = c.get("kind")
        if (kind in _GATING_KINDS and kind not in seen
                and c.get("status") != "failed"):
            keep.append(c)
            seen.add(kind)
        elif len(keep) < 50:
            keep.append(c)
    calls[:] = list(reversed(keep))


def _record_subagent_attempt(state, tool, tool_input, payload):
    """PreToolUse: вызов фиксируется записью в evidence.calls[] с привязкой
    к задаче (session_id/prompt_id/task_epoch) — оптимистично, для платформ
    без PostToolUse на run_subagent. Ошибка в post переводит запись в
    failed и биты пересчитываются; background-вызов помечается — его
    completion платформой может не наблюдаться (residual в реестре)."""
    evidence = state.setdefault("evidence", {})
    calls = _ensure_calls(state)
    profile = _subagent_profile(tool_input)
    kind = _subagent_kind(profile)
    rec = {
        "profile": profile or None,
        "kind": kind,
        "background": bool(tool_input.get("is_background")),
        "session_id": payload.get("session_id") or state.get("session_id"),
        "prompt_id": payload.get("prompt_id") or state.get("prompt_id"),
        "task_epoch": state.get("started_epoch"),
        "ts": utc_now(),
        "status": "pending",
    }
    calls.append(rec)
    _prune_calls(calls)
    evidence["subagent_attempted"] = True
    _sync_evidence_bits(state)
    if kind in ("reviewer", "plan_reviewer"):
        transition(state, "independent-review-complete",
                   f"run_subagent:{kind}")
    elif kind == "explore":
        transition(state, "exploration-complete", "run_subagent:explore")
    warn = None
    if kind == "explore":
        # Параллельные = in-flight: completion не наблюдаем, поэтому
        # pending/unobserved/launched считаются ещё выполняющимися.
        n = sum(1 for c in calls
                if c.get("kind") == "explore" and _call_bound(state, c)
                and c.get("status") in ("pending", "unobserved", "launched"))
        if n > FANOUT_LIMIT and not state.get("fanout_override"):
            warn = (
                f"process-gate: fanout-limit — {n} параллельных "
                f"explore-субагентов (лимит {FANOUT_LIMIT}). Advisory, не "
                "блок: если веер оправдан, продолжай; пользователь может "
                "снять лимит («развей на больше» / «more parallel agents»).")
            log_event("fanout-limit", hook="pre", tool=tool,
                      decision="warn", reason=warn, explore_calls=n,
                      session_id=payload.get("session_id"),
                      prompt_id=payload.get("prompt_id"))
    try:
        save_state(state)
    except Exception:
        pass
    log_event("evidence", hook="pre", tool=tool, decision="evidence",
              profile=profile or None, subagent_kind=kind,
              background=rec["background"] or None,
              subagent_used=evidence.get("subagent_used"),
              explore_used=evidence.get("explore_used"),
              reviewer_used=evidence.get("reviewer_used"),
              plan_reviewer_used=evidence.get("plan_reviewer_used"),
              session_id=payload.get("session_id"),
              prompt_id=payload.get("prompt_id"))
    if warn:
        context("PreToolUse", warn)


def _skill_name(tool_input):
    return str(tool_input.get("skill") or tool_input.get("name")
               or tool_input.get("command") or "")


def _record_restored(state, trigger):
    """Переход-факт восстановления после компакции. 'restored' — не статус
    в STATE_ORDER (восстановление не двигает прогресс задачи), поэтому
    запись добавляется в transitions напрямую, без смены status."""
    state.setdefault("transitions", []).append(
        {"to": "restored", "ts": utc_now(), "trigger": trigger})


def restore_block_reason(state):
    n = int(state.get("compactions_since_checkpoint") or 0)
    extra = ""
    if n >= 2:
        extra = (f" DEGRADED-STATE: {n} компакций без нового checkpoint — "
                 "состояние деградирует; после restore рассмотри "
                 "/process-story:session-handoff в новую сессию.")
    return (
        "process-gate: needs_restore — после компакции мутации project-файлов "
        "заблокированы до восстановления состояния. Протокол: прочитай "
        ".devin/emergency-checkpoint.md (ветка/HEAD/dirty-файлы/исходный "
        "prompt/следующий шаг/pending — без перечитывания истории), сверь "
        "branch/HEAD/dirty с git rev-parse и git status, затем вызови "
        "/process-story:restore или запиши валидный CHECKPOINT.md — "
        "needs_restore снимется (переход restored). Чтения и процессные "
        "файлы не блокируются." + extra
    )


def _needs_restore_gate(state, hook, tool):
    """needs_restore: мутации project-файлов блокируются до restore
    (вызов restore-skill или валидный свежий CHECKPOINT.md). Возвращает
    True, если вызов обработан — block в normal/strict, warn в manual."""
    if not state.get("needs_restore"):
        return False
    reason = restore_block_reason(state)
    if (state.get("mode") or "normal") == "manual":
        reason = ("process-gate (process:manual — напоминание, не блок): "
                  + reason + " " + _overrides_summary(state))
        log_event("manual-warn", hook=hook, tool=tool, decision="warn",
                  matched_invariant="needs-restore", reason=reason)
        context("PreToolUse", reason)
    else:
        log_event("block", hook=hook, tool=tool, decision="block",
                  matched_invariant="needs-restore", reason=reason)
        block(reason)
    return True


def _handle_skill_tool(state, tool, tool_input):
    """PreToolUse на `skill`: restore-skill засчитывает восстановление
    (снимает needs_restore, переход restored); session-handoff блокируется
    без валидного CHECKPOINT.md — промт новой сессии иначе строится на
    пустом состоянии. Прочие skills не гейтятся."""
    name = _skill_name(tool_input)
    if RESTORE_SKILL_RE.search(name):
        if state.get("needs_restore"):
            state["_restore_rollback"] = int(
                state.get("compactions_since_checkpoint") or 0)
            state["needs_restore"] = False
            state["compactions_since_checkpoint"] = 0
            _record_restored(state, "skill:" + (name or "restore"))
            try:
                save_state(state)
            except Exception:
                pass
            log_event("restored", hook="pre", tool=tool,
                      decision="restore", skill=name or None,
                      matched_invariant="needs-restore",
                      reason="needs_restore снят вызовом restore-skill")
        return
    if not HANDOFF_SKILL_RE.search(name):
        return
    cp = ROOT / "CHECKPOINT.md"
    errs = (["CHECKPOINT.md отсутствует"] if not cp.exists()
            else validate_checkpoint(cp)[0])
    if not errs:
        return
    reason = (
        "process-gate: session-handoff генерирует промт только после "
        "валидного CHECKPOINT.md — " + "; ".join(errs)
        + ". Сначала /process-story:checkpoint (обязательные секции, "
        "конкретное «Следующее действие»), затем handoff.")
    if (state.get("mode") or "normal") == "manual":
        reason = ("process-gate (process:manual — напоминание, не блок): "
                  + reason + " " + _overrides_summary(state))
        log_event("manual-warn", hook="pre", tool=tool, decision="warn",
                  matched_invariant="handoff-checkpoint", reason=reason)
        context("PreToolUse", reason)
    else:
        log_event("block", hook="pre", tool=tool, decision="block",
                  matched_invariant="handoff-checkpoint", reason=reason)
        block(reason)


def handle_pre(payload):
    state = load_state()
    if not state.get("active"):
        return
    if payload.get("session_id") and state.get("session_id") and payload.get("session_id") != state.get("session_id"):
        return

    tool = payload.get("tool_name") or ""
    tool_input = payload.get("tool_input") or {}

    if SKILL_TOOL_RE.search(tool):
        _handle_skill_tool(state, tool, tool_input)
        return

    if SUBAGENT_TOOL_RE.search(tool):
        _record_subagent_attempt(state, tool, tool_input, payload)
        return

    if tool in EXEC_TOOLS:
        command = (
            tool_input.get("command")
            or tool_input.get("text_input")
            or tool_input.get("bytes_input")
            or ""
        )
        if not command:
            return
        # P6: segment-level scan — a command is gated when it has concrete
        # write targets OR an unresolvable write action (unknown). A mixed
        # process+project command is a project mutation: the process-only
        # exemption requires ALL targets to be artifacts and no unknown.
        targets, unknown, unrec = exec_scan(command)
        if unrec:
            log_event("exec-unrecognized", hook="pre", tool=tool,
                      decision="warn", signature=unrec,
                      reason=_exec_unrecognized_note(unrec),
                      session_id=payload.get("session_id"),
                      prompt_id=payload.get("prompt_id"))
        if not targets and not unknown:
            if unrec:
                context("PreToolUse",
                        "process-gate: " + _exec_unrecognized_note(unrec))
                log_event("allow", hook="pre", tool=tool,
                          decision="allow",
                          matched_invariant="exec-unrecognized")
            return
        owned = next((t for t, _ in targets if is_hook_owned(t)), None)
        if not owned:
            owned = next((t for t, d in targets
                          if d and hook_owned_ancestor(t)), None)
        if owned:
            reason = (hook_owned_reason(owned) if is_hook_owned(owned)
                      else hook_owned_ancestor_reason(owned))
            if unrec:
                reason += " " + _exec_unrecognized_note(unrec)
            log_event("block", hook="pre", tool=tool, decision="block",
                      matched_invariant="hook-owned", reason=reason)
            block(reason)
            return
        if targets and not unknown and all(
                is_process_file(t) for t, _ in targets):
            log_event("allow", hook="pre", tool=tool, decision="allow",
                      matched_invariant="process-exemption")
            if unrec:
                context("PreToolUse",
                        "process-gate: " + _exec_unrecognized_note(unrec))
            return
        if _needs_restore_gate(state, "pre", tool):
            return
        problems, warnings = artifact_problems(state)
        _log_warnings("pre", warnings)
        if problems:
            reason = mutation_block_reason(problems)
            if unrec:
                reason += " " + _exec_unrecognized_note(unrec)
            if (state.get("mode") or "normal") == "manual":
                reason = ("process-gate (process:manual — напоминание, "
                          "не блок): " + reason + " "
                          + _overrides_summary(state))
                log_event("manual-warn", hook="pre", tool=tool,
                          decision="warn",
                          matched_invariant="artifacts", reason=reason)
                context("PreToolUse", reason)
            else:
                log_event("block", hook="pre", tool=tool, decision="block",
                          matched_invariant="artifacts", reason=reason)
                block(reason)
        else:
            if unrec:
                context("PreToolUse",
                        "process-gate: " + _exec_unrecognized_note(unrec))
            log_event("allow", hook="pre", tool=tool, decision="allow",
                      matched_invariant="artifacts")
        return

    if tool not in WRITE_TOOLS:
        return

    targets = tool_targets(tool, tool_input)
    owned = next((t for t in targets if is_hook_owned(t)), None)
    if owned:
        reason = hook_owned_reason(owned)
        log_event("block", hook="pre", tool=tool, decision="block",
                  matched_invariant="hook-owned", reason=reason)
        block(reason)
        return
    if targets and all(is_process_file(t) for t in targets):
        log_event("allow", hook="pre", tool=tool, decision="allow",
                  matched_invariant="process-exemption")
        return

    if _needs_restore_gate(state, "pre", tool):
        return
    problems, warnings = artifact_problems(state)
    _log_warnings("pre", warnings)
    if problems:
        reason = mutation_block_reason(problems)
        if (state.get("mode") or "normal") == "manual":
            reason = ("process-gate (process:manual — напоминание, "
                      "не блок): " + reason + " "
                      + _overrides_summary(state))
            log_event("manual-warn", hook="pre", tool=tool,
                      decision="warn",
                      matched_invariant="artifacts", reason=reason)
            context("PreToolUse", reason)
        else:
            log_event("block", hook="pre", tool=tool, decision="block",
                      matched_invariant="artifacts", reason=reason)
            block(reason)
    else:
        log_event("allow", hook="pre", tool=tool, decision="allow",
                  matched_invariant="artifacts")


def _subagent_response_error(payload):
    """(failed, reason, saw_response) для PostToolUse run_subagent.
    saw_response=False — платформа не доставила tool_response (у background-
    вызовов это ожидаемо): ошибкой не считаем, но честно маркируем
    unobserved. Причина хранится для disabled-детекта и отчёта."""
    saw = False
    for key in ("tool_response", "tool_result", "result", "response"):
        resp = payload.get(key)
        if resp is None:
            continue
        saw = True
        if isinstance(resp, dict):
            if resp.get("is_error") or resp.get("error") or resp.get("failed"):
                return True, str(
                    resp.get("error") or resp.get("message")
                    or resp.get("status") or "tool_response error"), saw
            if str(resp.get("status") or "").lower() in (
                    "error", "failed", "denied"):
                return True, str(
                    resp.get("error") or resp.get("status")), saw
        elif isinstance(resp, str) and re.search(
                r"(?i)\b(?:error|failed|denied)\s*[:=]", resp[:400]):
            return True, resp[:200], saw
    if payload.get("error"):
        return True, str(payload.get("error")), True
    if payload.get("is_error"):
        return True, "is_error", True
    return False, "", saw


def _subagent_response_failed(payload):
    """Best-effort detection of a failed tool call from a PostToolUse
    payload. Unknown/missing response → not failed (compat)."""
    return _subagent_response_error(payload)[0]


def _extract_verdict(payload):
    """Best-effort вердикт субагента из tool_response («gate: passed»,
    «verdict: CLEAN» — форматы reviewer/plan-reviewer). Структурные ключи
    gate/verdict в dict читаются напрямую; json.dumps несериализуемого
    payload хук не роняет. Только для отчёта: содержательная проверка
    вердикта — задокументированный residual."""
    for key in ("tool_response", "tool_result", "result", "response"):
        resp = payload.get(key)
        if resp is None:
            continue
        if isinstance(resp, dict):
            gate = str(resp.get("gate") or "").lower()
            if gate in ("passed", "failed", "pending"):
                return f"gate: {gate}"
            if resp.get("verdict"):
                return f"verdict: {resp.get('verdict')}"[:80]
            try:
                text = json.dumps(resp, ensure_ascii=False)
            except (TypeError, ValueError):
                text = str(resp)
        else:
            text = resp if isinstance(resp, str) else str(resp)
        m = VERDICT_RE.search(text)
        if m:
            return m.group(0).strip()[:80]
    return None


def handle_post(payload):
    """Validate process artifacts after they are written. The write itself is
    not rolled back, but an invalid artifact is marked in state and does not
    close the gate — the next mutation and Stop stay blocked.

    For run_subagent, a PostToolUse failure response revokes the evidence
    recorded at PreToolUse (attempt alone no longer closes the gate when
    the platform reports the call failed)."""
    state = load_state()
    if not state.get("active"):
        return
    if payload.get("session_id") and state.get("session_id") and payload.get("session_id") != state.get("session_id"):
        return

    tool = payload.get("tool_name") or ""
    tool_input = payload.get("tool_input") or {}

    if SUBAGENT_TOOL_RE.search(tool):
        evidence = state.setdefault("evidence", {})
        calls = _ensure_calls(state)
        profile = _subagent_profile(tool_input)
        rec = next((c for c in reversed(calls)
                    if c.get("status") == "pending"
                    and (c.get("profile") or "") == (profile or "")), None)
        if rec is None:
            # Точный матч: чужой pending не ассоциируем — вызов без своей
            # pre-записи фиксируем новой записью, иначе unrelated-профиль
            # мог бы закрыть чужой gate.
            rec = {
                "profile": profile or None,
                "kind": _subagent_kind(profile),
                "background": bool(tool_input.get("is_background")),
                "session_id": payload.get("session_id")
                or state.get("session_id"),
                "prompt_id": payload.get("prompt_id")
                or state.get("prompt_id"),
                "task_epoch": state.get("started_epoch"),
                "ts": utc_now(),
                "status": "pending",
            }
            calls.append(rec)
            _prune_calls(calls)
        failed, err, saw = _subagent_response_error(payload)
        verdict = _extract_verdict(payload)
        if rec is not None and verdict:
            rec["verdict"] = verdict
        if failed:
            if rec is not None:
                rec["status"] = "failed"
                rec["error"] = (err or "")[:200]
            evidence["subagent_failed"] = True
            disabled = bool(SUBAGENT_DISABLED_RE.search(err or ""))
            if disabled:
                evidence["subagents_disabled"] = (err or "")[:160]
            _sync_evidence_bits(state)
            try:
                save_state(state)
            except Exception:
                pass
            if disabled:
                log_event("subagents-disabled", hook="post", tool=tool,
                          decision="pending", profile=profile or None,
                          matched_invariant="subagents-disabled",
                          reason=f"run_subagent недоступен: {err[:200]}",
                          session_id=payload.get("session_id"))
                context("PostToolUse",
                        "process-gate: run_subagent отклонён платформой: "
                        + (err or "")[:300]
                        + ". subagent/review gates помечены "
                          "pending(subagents-disabled) — это не пропуск: "
                          "в финале явно перечисли их с этой причиной "
                          "(или повтори вызов, если ошибка транзиентна).")
            else:
                log_event("subagent-failed", hook="post", tool=tool,
                          decision="evidence-revoked",
                          profile=profile or None,
                          reason="run_subagent завершился ошибкой — "
                                 "evidence не засчитан",
                          error=(err or "")[:200],
                          session_id=payload.get("session_id"))
                context("PostToolUse",
                        "process-gate: run_subagent завершился ошибкой — "
                        "subagent/review gates не засчитаны; нужен успешный "
                        "вызов или явный pending.")
            return
        if rec is not None:
            if not saw:
                rec["status"] = "unobserved"
            elif rec.get("background"):
                # tool_response у background-вызова — ack запуска, не исход
                # (platform-verified: отказ провайдера до hook не доходит).
                rec["status"] = "launched"
            else:
                rec["status"] = "ok"
        if not (rec is not None and rec.get("background")):
            # launched-ack не доказывает доступность провайдера — disabled
            # снимает только наблюдаемое завершение foreground-вызова.
            evidence.pop("subagents_disabled", None)
            evidence.pop("subagent_failed", None)
        _sync_evidence_bits(state)
        try:
            save_state(state)
        except Exception:
            pass
        if rec is not None and rec.get("background"):
            log_event("subagent-background", hook="post", tool=tool,
                      decision="evidence", profile=profile or None,
                      status=rec.get("status"),
                      reason="completion background-субагента платформой "
                             "не подтверждается: tool_response — ack "
                             "запуска, исход не наблюдается (residual)",
                      session_id=payload.get("session_id"))
        log_event("subagent-completed", hook="post", tool=tool,
                  decision="evidence", profile=profile or None,
                  verdict=verdict,
                  session_id=payload.get("session_id"))
        return

    if SKILL_TOOL_RE.search(tool):
        name = _skill_name(tool_input)
        rb = state.pop("_restore_rollback", None)
        if rb is not None:
            if _subagent_response_failed(payload):
                state["needs_restore"] = True
                state["compactions_since_checkpoint"] = rb
                trs = state.get("transitions") or []
                if trs and trs[-1].get("to") == "restored" \
                        and str(trs[-1].get("trigger") or "") \
                        .startswith("skill:"):
                    trs.pop()
                try:
                    save_state(state)
                except Exception:
                    pass
                log_event("restore-failed", hook="post", tool=tool,
                          decision="restore-revoked", skill=name or None,
                          matched_invariant="needs-restore",
                          reason="restore-skill завершился ошибкой — "
                                 "needs_restore возвращён")
                context("PostToolUse",
                        "process-gate: restore-skill завершился ошибкой — "
                        "needs_restore остаётся; повтори "
                        "/process-story:restore или запиши валидный "
                        "CHECKPOINT.md.")
            else:
                try:
                    save_state(state)
                except Exception:
                    pass
                log_event("restore-confirmed", hook="post", tool=tool,
                          decision="restore", skill=name or None)
        return

    if tool in EXEC_TOOLS:
        command = (tool_input.get("command") or tool_input.get("text_input")
                   or tool_input.get("bytes_input") or "")
        targets = exec_write_targets(command) if command else []
    elif tool in WRITE_TOOLS:
        targets = tool_targets(tool, tool_input)
    else:
        return

    touched = []
    for t in targets:
        kind, apath = _artifact_kind_for_path(t)
        if kind:
            touched.append((kind, apath))
    if not touched:
        return

    invalid = state.setdefault("invalid_artifacts", {})
    problems, notes = [], []
    for kind, apath in touched:
        label = ARTIFACT_LABELS[kind]
        errors, warnings = validate_artifact(apath, kind)
        if errors:
            invalid[label] = errors
            problems.append(f"{label}: " + "; ".join(errors))
            log_event("artifact-invalid", hook="post", tool=tool,
                      decision="mark", artifact=label, errors=errors)
        else:
            if invalid.pop(label, None) is not None:
                log_event("artifact-fixed", hook="post", artifact=label)
            log_event("artifact-valid", hook="post", tool=tool,
                      decision="allow", artifact=label)
        for w in warnings:
            notes.append(f"{label}: {w}")
            log_event("artifact-warning", hook="post",
                      artifact=label, warning=w)

    ok_cp = (ROOT / "CHECKPOINT.md").exists() \
        and not validate_checkpoint(ROOT / "CHECKPOINT.md")[0]
    ok_sl = (DEVIN_DIR / "stage-log.md").exists() \
        and not validate_stage_log(DEVIN_DIR / "stage-log.md")[0]
    if ok_cp and ok_sl:
        transition(state, "checkpointed", "artifacts-valid")
    if ok_cp and not _stale_for_task(
            state, ROOT / "CHECKPOINT.md", "checkpoint"):
        if state.get("needs_restore"):
            state["needs_restore"] = False
            _record_restored(state, "checkpoint-valid")
            log_event("restored", hook="post", tool=tool,
                      decision="restore", artifact="CHECKPOINT.md",
                      matched_invariant="needs-restore",
                      reason="needs_restore снят валидным свежим "
                             "CHECKPOINT.md")
        if state.get("compactions_since_checkpoint"):
            state["compactions_since_checkpoint"] = 0
            log_event("compaction-counter-reset", hook="post",
                      decision="restore")
    try:
        save_state(state)
    except Exception:
        pass

    if problems:
        context("PostToolUse",
                "process-gate: артефакт записан, но gate им не закрывается — "
                "исправь названные поля: " + "; ".join(problems))
    elif notes:
        context("PostToolUse",
                "process-gate: артефакт принят, замечания: " + "; ".join(notes))


def _missing_gates(state, hook="stop"):
    req = state.get("requirements") or {}
    evidence = state.get("evidence") or {}
    missing = []
    if req.get("artifacts"):
        problems, warnings = artifact_problems(
            state, include_workflow=bool(req.get("workflow_log")))
        _log_warnings(hook, warnings)
        missing.extend(problems)
    disabled = evidence.get("subagents_disabled")
    if req.get("subagent") and not _gate_evidence(state, EXPLORE_GATE_KINDS):
        missing.append(
            "run_subagent evidence (profile subagent_explore) — "
            f"pending(subagents-disabled): {disabled}" if disabled
            else "run_subagent evidence (profile subagent_explore)")
    if req.get("review") and not _gate_evidence(state, REVIEW_GATE_KINDS):
        missing.append(
            "independent reviewer evidence (profile "
            "reviewer/plan-reviewer) — "
            f"pending(subagents-disabled): {disabled}" if disabled
            else "independent reviewer evidence "
                 "(profile reviewer/plan-reviewer)")
    return missing


def _finish(state, status, trigger):
    state["active"] = False
    transition(state, status, trigger)
    try:
        save_state(state)
    except Exception:
        pass


def handle_stop(payload):
    state = load_state()
    if not state.get("active"):
        return
    if payload.get("session_id") and state.get("session_id") and payload.get("session_id") != state.get("session_id"):
        return
    mode = state.get("mode") or "normal"
    missing = _missing_gates(state)
    over = _overrides_summary(state)

    if not missing:
        state["completed"] = True
        _finish(state, "done", "stop-gates-green")
        log_event("allow", hook="stop", decision="allow",
                  matched_invariant="gates")
        return

    if mode == "strict":
        reason = (
            "process-gate (process:strict): нельзя завершать нетривиальную задачу; отсутствуют gates: "
            + "; ".join(missing)
            + ". strict-режим не принимает pending-декларации: выполни недостающее сейчас — "
            "если gate технически недостижим в текущем режиме, скажи пользователю, что нужен Code/Accept Edits/Smart/Bypass "
            "или снятие process:strict. "
            + over
        )
        log_event("block", hook="stop", decision="block",
                  matched_invariant="gates", reason=reason)
        block(reason)
        return

    if mode == "manual":
        state["manual_pending"] = missing
        state["completed_with_pending_or_explicit_report"] = True
        _finish(state, "done-with-explicit-pending", "stop-manual")
        log_event("manual-warn", hook="stop", decision="warn",
                  matched_invariant="gates",
                  missing=missing,
                  reason="process:manual — gates не закрыты, "
                         "напоминание без блокировки")
        context("Stop",
                "process-gate (process:manual): gates не выполнены — "
                + "; ".join(missing)
                + ". Блокировки нет (manual-режим), но финальный отчёт "
                  "обязан пометить manual-режим и перечислить эти gates "
                  "как pending с причиной. " + over)
        return

    if payload.get("stop_hook_active"):
        state["completed_with_pending_or_explicit_report"] = True
        _finish(state, "done-with-explicit-pending", "stop_hook_active")
        log_event("stop-skip", hook="stop", decision="allow",
                  reason="stop_hook_active: повторный stop не блокируется")
        return

    reason = (
        "process-gate: нельзя завершать нетривиальную задачу молча; отсутствуют gates: "
        + "; ".join(missing)
        + ". Выполни недостающее сейчас. Если текущий режим Plan/Ask или недоступность инструмента не позволяет закрыть gate, "
        "не выдумывай выполнение: явно перечисли gate=pending, причину режима и что должно быть выполнено после перехода в Code/Accept Edits/Smart/Bypass. "
        "Это одноразовый stop-gate; повторное завершение не блокируется, но pending обязан быть в финальном ответе. "
        + over
    )
    log_event("block", hook="stop", decision="block",
              matched_invariant="gates", reason=reason)
    block(reason)


def git_output(args):
    try:
        return subprocess.run(
            ["git"] + args,
            cwd=ROOT,
            text=True,
            capture_output=True,
            timeout=5,
        ).stdout.strip()
    except Exception:
        return ""


def _checkpoint_section_text(section):
    """Содержательный текст секции корневого CHECKPOINT.md ('' если файла
    или наполнения нет) — источник «следующего шага» для snapshot."""
    try:
        text = (ROOT / "CHECKPOINT.md").read_text(encoding="utf-8")
    except Exception:
        return ""
    _, body = _strip_frontmatter(text)
    b = _section_body(_md_sections(body), section)
    if not b:
        return ""
    return "\n".join(_non_placeholder_lines(b)).strip()


def _pending_snapshot(state):
    """Pending-поля для аварийного snapshot: manual_pending, поле Pending
    из stage-log и незакрытые gates."""
    pending = list(state.get("manual_pending") or [])
    try:
        sp = (_field_value(
            (DEVIN_DIR / "stage-log.md").read_text(encoding="utf-8"),
            "pending") or "").strip()
    except Exception:
        sp = ""
    if sp:
        pending.append(sp)
    for g in _missing_gates(state, hook="precompact"):
        if g not in pending:
            pending.append(g)
    return pending


def write_emergency_checkpoint(state):
    """Аварийный snapshot перед компакцией -> .devin/emergency-checkpoint.md.

    Файл hook-owned и помечен emergency: true — checkpoint-gate он не
    закрывает; полноценный checkpoint остаётся обязанностью агента. Snapshot
    самодостаточен для восстановления без перечитывания истории: ветка,
    HEAD, dirty-файлы, исходный prompt, status, pending, следующий шаг.
    Возвращает (имя файла, число захваченных полей)."""
    branch = git_output(["rev-parse", "--abbrev-ref", "HEAD"])
    head = git_output(["rev-parse", "HEAD"])
    status_out = git_output(["status", "--porcelain"])
    dirty = [line[3:] for line in status_out.splitlines() if len(line) > 3]
    created = utc_now()
    prompt = (state.get("prompt_excerpt")
              or state.get("last_prompt_excerpt") or "не записан")
    status = state.get("status") or "unknown"
    pending = _pending_snapshot(state)
    next_step = ""
    cp = ROOT / "CHECKPOINT.md"
    if cp.exists() and not _stale_for_task(state, cp, "checkpoint"):
        next_step = _checkpoint_section_text("Следующее действие")
    if not next_step:
        next_step = (
            "Восстановить состояние по этому файлу, .devin/stage-log.md и "
            "хвосту .devin/workflow-log.md, затем записать полноценный "
            "CHECKPOINT.md.")
    fields = sum(bool(v) for v in (
        branch, head, dirty, pending, next_step,
        prompt != "не записан", status))
    lines = [
        "---",
        f"created: {created}",
        "emergency: true",
        f"branch: {branch or 'unknown'}",
        f"head: {head or 'unknown'}",
        f"status: {status}",
        "dirty:",
    ]
    lines += [f"  - {p}" for p in dirty[:80]] or ["  - none"]
    lines.append("pending:")
    lines += [f"  - {p}" for p in pending[:20]] or ["  - none"]
    lines += [
        "---",
        "# Emergency checkpoint: аварийный snapshot process-gate",
        "",
        "Записан hook при компакции (`emergency: true`) — восстановительный "
        "минимум, не полноценный checkpoint агента: gate он не закрывает.",
        "",
        "## Ветка и HEAD",
        f"- branch: `{branch or 'не определена'}`",
        f"- HEAD: `{head or 'не определён'}`",
        f"- status гейта: `{status}`",
        "",
        "## Исходный prompt",
        prompt,
        "",
        "## Dirty-файлы (`git status --porcelain`)",
    ]
    lines += [f"- {p}" for p in dirty[:80]] or ["- (нет)"]
    lines += [
        "",
        "## Следующий шаг",
        next_step,
        "",
        "## Pending",
    ]
    lines += [f"- {p}" for p in pending[:20]] or ["- нет"]
    lines += [
        "",
        "## Как проверить",
        "git rev-parse --abbrev-ref HEAD; git rev-parse HEAD; "
        "git status --porcelain — сверить с полями выше; "
        "хвост .devin/workflow-log.md и .devin/stage-log.md.",
        "",
    ]
    DEVIN_DIR.mkdir(parents=True, exist_ok=True)
    target = DEVIN_DIR / "emergency-checkpoint.md"
    target.write_text("\n".join(lines), encoding="utf-8")
    state["emergency_checkpoint"] = True
    return target.name, fields


def _checkpoint_fresh_valid(state):
    """CHECKPOINT.md валиден и свежий: created (mtime у legacy) позже
    старта текущей задачи — snapshot дублировать не нужно."""
    cp = ROOT / "CHECKPOINT.md"
    if not cp.exists() or validate_checkpoint(cp)[0]:
        return False
    return not _stale_for_task(state, cp, "checkpoint")


def _promote_compaction_pending(state, payload):
    """compaction_pending → needs_restore на первом гарантированном
    событии после snapshot'а — UserPromptSubmit: следующий промт после
    компакции всегда доходит, тогда как доставка PostCompaction при
    /compact через ACP не подтверждена (enforcement на ней не стоит).
    Семантика та же, что в handle_postcompact: restore не требуется при
    завершённой или неактивной задаче, manual-режиме и свежем валидном
    CHECKPOINT.md. Отменённый /compact (маркер без реальной компакции)
    ставит needs_restore на живом контексте — приемлемо: restore по
    emergency-checkpoint идемпотентен (зафиксировано в реестре)."""
    state.pop("compaction_pending", None)
    done = (state.get("status") or "") in DONE_STATUSES
    if not state.get("active") or done:
        log_event("compaction-pending-cleared", hook="prompt",
                  decision="skip",
                  reason="задача завершена или неактивна — restore "
                         "не требуется",
                  session_id=payload.get("session_id"),
                  prompt_id=payload.get("prompt_id"))
        return False
    manual = (state.get("mode") or "normal") == "manual"
    fresh_cp = _checkpoint_fresh_valid(state)
    n = 0 if fresh_cp else int(
        state.get("compactions_since_checkpoint") or 0) + 1
    state["compactions_since_checkpoint"] = n
    state["needs_restore"] = not fresh_cp and not manual
    ev_name = ("compaction-promoted-manual" if manual
               else "compaction-promoted-fresh-checkpoint" if fresh_cp
               else "compaction-promoted")
    log_event(ev_name, hook="prompt",
              decision="warn" if manual or fresh_cp else "flag",
              compactions_since_checkpoint=n, fresh_checkpoint=fresh_cp,
              reason="compaction_pending → needs_restore без "
                     "PostCompaction: промоция на первом промпте после "
                     "PreCompact-snapshot",
              session_id=payload.get("session_id"),
              prompt_id=payload.get("prompt_id"))
    if state["needs_restore"] and n >= 2:
        log_event("degraded-state", hook="prompt", decision="warn",
                  compactions_since_checkpoint=n,
                  reason="повторные компакции без нового checkpoint",
                  session_id=payload.get("session_id"),
                  prompt_id=payload.get("prompt_id"))
    return bool(state["needs_restore"])


def handle_precompact(payload):
    """PreCompact: аварийный snapshot, не reminder (P5). При активной
    незавершённой задаче hook сам пишет .devin/emergency-checkpoint.md;
    свежий валидный CHECKPOINT.md снимает нужду в snapshot. Событие
    precompact-snapshot пишется всегда с числом захваченных полей."""
    state = load_state()
    done = (state.get("status") or "") in DONE_STATUSES
    active = bool(state.get("active")) and not done
    written, fields = "", 0
    if active:
        if _checkpoint_fresh_valid(state):
            log_event("precompact-fresh-checkpoint", hook="precompact",
                      decision="allow", file="CHECKPOINT.md",
                      session_id=payload.get("session_id"))
        else:
            try:
                written, fields = write_emergency_checkpoint(state)
                if written:
                    # P5-recovery: маркер промоционируется в needs_restore
                    # первым промтом после компакции — доставка
                    # PostCompaction для этого не нужна. Без snapshot
                    # флаг не ставится: restore не нужен, checkpoint жив.
                    state["compaction_pending"] = True
                save_state(state)
            except Exception:
                written, fields = "", 0
            if written:
                log_event("emergency-checkpoint", hook="precompact",
                          decision="allow", file=written,
                          session_id=payload.get("session_id"))
                log_event("compaction-pending-set", hook="precompact",
                          decision="flag",
                          reason="snapshot записан; следующий промт "
                                 "промоционирует маркер в needs_restore "
                                 "без PostCompaction",
                          session_id=payload.get("session_id"))
    log_event("precompact-snapshot", hook="precompact",
              decision="snapshot" if written else "skip",
              fields=fields, file=written or None,
              trigger=payload.get("trigger"),
              reason=(None if written else
                      "свежий валидный CHECKPOINT.md уже есть"
                      if active else "нет активного процесса"),
              session_id=payload.get("session_id"))
    # NB: у PreCompact нет hookSpecificOutput-варианта на платформе —
    # любой stdout-вывод (включая context-инъекцию) размечается «hook
    # failed». Snapshot и events — рабочий канал; инструктаж агенту
    # доставляет PostCompaction-инъекция.


def handle_postcompact(payload):
    """PostCompaction: обязательное восстановление (P5) — опциональный
    ускоритель промоции compaction_pending: доставленное событие выставляет
    needs_restore до первого промта и снимает маркер разом; без доставки
    ту же работу делает UserPromptSubmit (_promote_compaction_pending).
    При активной задаче помечает needs_restore — мутации project-файлов
    блокируются, пока restore не засчитан (вызов restore-skill или
    валидный свежий CHECKPOINT.md → переход restored). Повторные компакции
    без нового checkpoint — degraded-state warning + предложение handoff.
    process:manual и неактивный процесс — без требования: override
    честнее блока."""
    state = load_state()
    had_pending = bool(state.pop("compaction_pending", None))
    done = (state.get("status") or "") in DONE_STATUSES
    if not state.get("active") or done:
        log_event("postcompact", hook="postcompact", decision="skip",
                  trigger=payload.get("trigger"),
                  cleared_compaction_pending=had_pending or None,
                  reason="нет активного незавершённого процесса",
                  session_id=payload.get("session_id"))
        if not done:
            context("PostCompaction",
                    "Контекст был сжат. Перед продолжением — хвост "
                    ".devin/workflow-log.md и .devin/stage-log.md; "
                    "если есть CHECKPOINT.md — /process-story:restore.")
        return
    fresh_cp = _checkpoint_fresh_valid(state)
    n = 0 if fresh_cp else int(
        state.get("compactions_since_checkpoint") or 0) + 1
    state["compactions_since_checkpoint"] = n
    manual = (state.get("mode") or "normal") == "manual"
    state["needs_restore"] = not fresh_cp and not manual
    try:
        save_state(state)
    except Exception:
        pass
    ev_name = ("postcompact-manual" if manual
               else "postcompact-fresh-checkpoint" if fresh_cp
               else "postcompact-needs-restore")
    log_event(ev_name, hook="postcompact",
              decision="warn" if manual or fresh_cp else "flag",
              compactions_since_checkpoint=n, fresh_checkpoint=fresh_cp,
              cleared_compaction_pending=had_pending or None,
              trigger=payload.get("trigger"),
              session_id=payload.get("session_id"))
    if manual:
        context("PostCompaction",
                "process-gate (process:manual — напоминание, не блок): "
                "контекст сжат при активной задаче. Рекомендуется restore: "
                "прочитай .devin/emergency-checkpoint.md / CHECKPOINT.md, "
                "сверь git status, продолжи по stage-log.")
        return
    if fresh_cp:
        context("PostCompaction",
                "process-gate: контекст сжат; валидный свежий CHECKPOINT.md "
                "на месте — продолжай по нему и .devin/stage-log.md; "
                "перед мутациями сверь git status.")
        return
    lines = [
        "PROCESS-GATE NEEDS-RESTORE: контекст сжат при активной нетривиальной задаче — модель потеряла контекст гейтов, файлы и state остались. До любой project mutation обязателен restore-протокол:",
        "1) Прочитай .devin/emergency-checkpoint.md (аварийный snapshot hook: ветка, HEAD, dirty-файлы, исходный prompt, следующий шаг, pending); если его нет — CHECKPOINT.md и .devin/stage-log.md.",
        "2) Сверь snapshot с реальным состоянием: git rev-parse --abbrev-ref HEAD, git rev-parse HEAD, git status --porcelain — расхождения назови явно.",
        "3) Restore засчитывается вызовом /process-story:restore ИЛИ записью валидного CHECKPOINT.md — needs_restore снимается, фиксируется переход restored.",
        "Мутации project-файлов до restore блокируются; чтения и процессные файлы (CHECKPOINT.md, .devin/stage-log.md, .devin/workflow-log.md) разрешены.",
    ]
    if n >= 2:
        lines.append(
            f"DEGRADED-STATE: {n} компакций без нового checkpoint — "
            "состояние деградирует; после restore рассмотри "
            "/process-story:session-handoff в новую сессию "
            "(handoff требует валидный CHECKPOINT.md).")
        log_event("degraded-state", hook="postcompact", decision="warn",
                  compactions_since_checkpoint=n,
                  reason="повторные компакции без нового checkpoint",
                  session_id=payload.get("session_id"))
    context("PostCompaction", "\n".join(lines))


def cmd_validate_artifacts():
    """`validate-artifacts` — content check of the process artifacts against
    ../schemas contract. JSON report on stdout; exit 1 on any error."""
    report, ok = {}, True
    for label, path, kind in (
            ("CHECKPOINT.md", ROOT / "CHECKPOINT.md", "checkpoint"),
            (".devin/stage-log.md", DEVIN_DIR / "stage-log.md", "stage-log"),
            (".devin/workflow-log.md", DEVIN_DIR / "workflow-log.md",
             "workflow-log")):
        if not path.exists():
            report[label] = {"exists": False, "errors": ["отсутствует"],
                             "warnings": []}
            ok = False
            continue
        errors, warnings = validate_artifact(path, kind)
        report[label] = {"exists": True, "errors": errors,
                         "warnings": warnings}
        if errors:
            ok = False
    print(json.dumps({"ok": ok, "artifacts": report},
                     ensure_ascii=False, indent=2))
    log_event("validate-artifacts", decision="allow" if ok else "block",
              ok=ok)
    return 0 if ok else 1


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "validate-artifacts":
        return cmd_validate_artifacts()
    event = sys.argv[1] if len(sys.argv) > 1 else ""
    try:
        payload = read_payload()
        log_event("invoke", hook=event, decision="invoke",
                  tool_name=payload.get("tool_name"),
                  session_id=payload.get("session_id"),
                  prompt_id=payload.get("prompt_id"))
        if event == "prompt":
            handle_prompt(payload)
        elif event == "pre":
            handle_pre(payload)
        elif event == "post":
            handle_post(payload)
        elif event == "stop":
            handle_stop(payload)
        elif event == "precompact":
            handle_precompact(payload)
        elif event == "postcompact":
            handle_postcompact(payload)
    except Exception as e:
        log_event("gate-error", hook=event, decision="error",
                  fail_open_error=repr(e))
        if event in ("pre", "stop"):
            block(f"process-gate: ошибка гейта ({e!r}) — fail-closed. "
                  "Проверь вручную: process-gate.py validate-artifacts")
        else:
            names = {"post": "PostToolUse", "prompt": "UserPromptSubmit",
                     "precompact": "PreCompact",
                     "postcompact": "PostCompaction"}
            context(names.get(event, "PostToolUse"),
                    f"process-gate: ошибка hook ({e!r}); проверь артефакты "
                    "вручную: process-gate.py validate-artifacts")
    return 0


if __name__ == "__main__":
    sys.exit(main() or 0)
