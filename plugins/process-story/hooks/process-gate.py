#!/usr/bin/env python3
"""process-story runtime gate.

Tracks the current non-trivial user prompt in .devin/process-gate-state.json,
injects the required process order, blocks project mutations before the
process artifacts exist, and gives the agent one blocking Stop reminder when
required gates are still missing. The Stop reminder is intentionally one-shot
per turn: in read-only Plan/Ask sessions some gates can be impossible to close,
and the correct outcome is an explicit pending report rather than an infinite
hook loop.
"""

import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(os.environ.get("DEVIN_PROJECT_DIR") or os.getcwd()).resolve()
DEVIN_DIR = ROOT / ".devin"
STATE_PATH = DEVIN_DIR / "process-gate-state.json"

BYPASS_RE = re.compile(
    r"(без\s+harness|no\s+harness|не\s+запускай\s+процесс|пропусти\s+процесс|"
    r"просто\s+ответь|коротко\s+ответь|quick\s+answer|answer\s+only)",
    re.IGNORECASE,
)

NONTRIVIAL_RE = re.compile(
    r"(архитект|проектир|дизайн|design|gdd|tdd|core|реверс|reverse|механик|"
    r"этап|stage|стори|story|задач|task|реализ|implement|implementation|внедр|"
    r"исправ|fix|баг|bug|рефактор|refactor|тест|test|ревью|review|план|plan|"
    r"мультиплеер|netcode|сетев|network|анализ|analy[sz]e|исслед|investigate)",
    re.IGNORECASE,
)

SUBAGENT_RE = re.compile(
    r"(архитект|проектир|design|gdd|tdd|core|реверс|reverse|рефактор|refactor|"
    r"анализ|analy[sz]e|исслед|investigate|ревью|review|много\s+файл|несколько\s+файл|"
    r"fanout|multi-file|trace|отлад|расслед)",
    re.IGNORECASE,
)

REVIEW_RE = re.compile(
    r"(архитект|проектир|design|gdd|tdd|core|реверс|reverse|реализ|implement|"
    r"исправ|fix|баг|bug|тест|test|рефактор|refactor|этап|stage|стори|story|"
    r"done|готов|review|ревью)",
    re.IGNORECASE,
)

NO_SUBAGENT_RE = re.compile(r"(без\s+субагент|не\s+используй\s+субагент|no\s+subagent)", re.IGNORECASE)
NO_REVIEW_RE = re.compile(r"(без\s+ревью|не\s+нужно\s+ревью|no\s+review)", re.IGNORECASE)

SUBAGENT_TOOL_RE = re.compile(r"^run_subagent$")
WRITE_TOOLS = {"edit", "write", "notebook_edit", "apply_patch"}
EXEC_WRITE_RE = re.compile(
    r"(?:^|[;&|])\s*(?:rm|mv|cp|mkdir|touch|tee|chmod|sed\s+-i|perl\s+-[^\s]*i|"
    r"git\s+(?:add|commit|apply|checkout|restore|mv|rm))\b|(?:^|[^>])>>?(?!\s*(?:&|/dev/null))",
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
PROCESS_BASENAMES = {"CHECKPOINT.md"}
PROCESS_SUFFIXES = (
    "/.devin/stage-log.md",
    "/.devin/workflow-log.md",
    "/.devin/workflow-log-archive.md",
    "/.devin/handoff-prompt.md",
    "/.devin/process-gate-state.json",
)


def read_payload():
    try:
        return json.load(sys.stdin)
    except Exception:
        return {}


def emit(obj):
    print(json.dumps(obj, ensure_ascii=False))


def utc_now():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def load_state():
    try:
        return json.loads(STATE_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_state(state):
    DEVIN_DIR.mkdir(parents=True, exist_ok=True)
    tmp = STATE_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(STATE_PATH)


def fresh_file(path, since):
    try:
        return path.exists() and path.stat().st_mtime >= since
    except OSError:
        return False


def normalized_path(path):
    return str(path or "").replace("\\", "/")


def is_process_file(path):
    p = normalized_path(path)
    name = p.rsplit("/", 1)[-1]
    if name in PROCESS_BASENAMES:
        return True
    root_prefix = normalized_path(str(ROOT))
    if p.startswith(root_prefix):
        rel = p[len(root_prefix):]
    else:
        rel = p if p.startswith("/") else "/" + p
    return any(rel.endswith(suffix) or rel == suffix for suffix in PROCESS_SUFFIXES)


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


def exec_write_targets(command):
    """Paths a shell snippet likely writes to: redirect targets and mutating-command args."""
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


def classify(prompt):
    if not prompt or BYPASS_RE.search(prompt):
        return {"active": False, "subagent": False, "review": False}
    active = bool(NONTRIVIAL_RE.search(prompt))
    return {
        "active": active,
        "subagent": active and bool(SUBAGENT_RE.search(prompt)) and not NO_SUBAGENT_RE.search(prompt),
        "review": active and bool(REVIEW_RE.search(prompt)) and not NO_REVIEW_RE.search(prompt),
    }


def prompt_context(state):
    req = state["requirements"]
    lines = [
        "PROCESS-GATE ACTIVE: задача классифицирована как нетривиальная. Порядок обязателен, не advisory:",
        "1) Сначала /process-story:story-loop: цель, границы, AC/источник истины, verdict READY/NEEDS WORK/BLOCKED.",
        "2) До первой project mutation создай/обнови CHECKPOINT.md и .devin/stage-log.md. Hook блокирует edit/write других файлов, пока этих артефактов нет.",
    ]
    if req.get("subagent"):
        lines.append(
            "3) Для разведки/веерных чтений (>3–5 файлов), архитектуры, реверса и проверки фактов обязательно используй run_subagent; это явное требование правила проекта, а не опция."
        )
    if req.get("review"):
        lines.append(
            "4) Перед финальным done/approval обязателен независимый reviewer/plan-reviewer через /process-verify:review-gate; self-review не засчитывается."
        )
    lines.extend([
        "5) Перед завершением обнови .devin/workflow-log.md фактическими проверками и pending.",
        "Plan/Ask: выполняй все read-only gates полностью, но не изменяй проект. Если запись артефакта или run_subagent технически недоступны, явно пометь gate=pending и назови ограничение режима; не выдавай процесс как выполненный.",
        "Escape hatch только из явного запроса пользователя: «без harness», «не используй субагентов», «без ревью».",
    ])
    return "\n".join(lines)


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
    explicit_bypass = bool(BYPASS_RE.search(prompt))

    if not kind["active"] and existing.get("active") and same_session and not explicit_bypass:
        state = existing
        state["prompt_id"] = payload.get("prompt_id")
        state["last_prompt_excerpt"] = prompt[:240]
        try:
            save_state(state)
        except Exception:
            pass
        emit({
            "hookSpecificOutput": {
                "hookEventName": "UserPromptSubmit",
                "additionalContext": "PROCESS-GATE STILL ACTIVE: продолжается нетривиальная задача этой сессии. Не завершай её молча: недостающие checkpoint/stage-log/subagent/review/workflow-log gates либо закрываются, либо явно отчитываются как pending с причиной режима/инструмента.",
            }
        })
        return

    state = {
        "version": 1,
        "session_id": payload.get("session_id"),
        "prompt_id": payload.get("prompt_id"),
        "active": kind["active"],
        "started_epoch": now,
        "started_at": utc_now(),
        "prompt_excerpt": prompt[:240],
        "requirements": {
            "artifacts": kind["active"],
            "subagent": kind["subagent"],
            "review": kind["review"],
            "workflow_log": kind["active"],
        },
        "evidence": {
            "subagent_used": False,
            "reviewer_used": False,
        },
    }
    try:
        save_state(state)
    except Exception:
        pass
    if kind["active"]:
        emit({
            "hookSpecificOutput": {
                "hookEventName": "UserPromptSubmit",
                "additionalContext": prompt_context(state),
            }
        })


def mutation_block_reason(missing):
    return (
        "process-gate: до project mutation нужно сначала создать/обновить процессные артефакты: "
        + ", ".join(missing)
        + ". Запись CHECKPOINT.md, .devin/stage-log.md и .devin/workflow-log.md разрешена; остальные edit/write временно блокируются. "
        "В Plan/Ask не обходи это записью проекта: завершай read-only анализ и явно помечай mutation gates как pending."
    )


def artifact_missing(state, include_workflow=False):
    since = float(state.get("started_epoch") or 0)
    missing = []
    if not fresh_file(ROOT / "CHECKPOINT.md", since):
        missing.append("CHECKPOINT.md")
    if not fresh_file(DEVIN_DIR / "stage-log.md", since):
        missing.append(".devin/stage-log.md")
    if include_workflow and not fresh_file(DEVIN_DIR / "workflow-log.md", since):
        missing.append(".devin/workflow-log.md")
    return missing


def handle_pre(payload):
    state = load_state()
    if not state.get("active"):
        return
    if payload.get("session_id") and state.get("session_id") and payload.get("session_id") != state.get("session_id"):
        return

    tool = payload.get("tool_name") or ""
    tool_input = payload.get("tool_input") or {}
    evidence = state.setdefault("evidence", {})

    if SUBAGENT_TOOL_RE.search(tool):
        evidence["subagent_used"] = True
        profile = str(tool_input.get("profile") or "").lower()
        if "reviewer" in profile:
            evidence["reviewer_used"] = True
        try:
            save_state(state)
        except Exception:
            pass
        return

    if tool in ("exec", "write_to_process"):
        command = (
            tool_input.get("command")
            or tool_input.get("text_input")
            or tool_input.get("bytes_input")
            or ""
        )
        if not command or not EXEC_WRITE_RE.search(command):
            return
        targets = exec_write_targets(command)
        if targets and all(is_process_file(t) for t in targets):
            return
        missing = artifact_missing(state)
        if missing:
            emit({"decision": "block", "reason": mutation_block_reason(missing)})
        return

    if tool not in WRITE_TOOLS:
        return

    if tool == "apply_patch":
        targets = apply_patch_targets(tool_input)
        if targets and all(is_process_file(t) for t in targets):
            return
    else:
        path = (
            tool_input.get("file_path")
            or tool_input.get("path")
            or tool_input.get("notebook_path")
            or ""
        )
        if is_process_file(path):
            return

    missing = artifact_missing(state)
    if missing:
        emit({"decision": "block", "reason": mutation_block_reason(missing)})


def handle_stop(payload):
    state = load_state()
    if not state.get("active"):
        return
    if payload.get("session_id") and state.get("session_id") and payload.get("session_id") != state.get("session_id"):
        return
    if payload.get("stop_hook_active"):
        state["active"] = False
        state["completed_with_pending_or_explicit_report"] = True
        try:
            save_state(state)
        except Exception:
            pass
        return

    req = state.get("requirements") or {}
    evidence = state.get("evidence") or {}
    missing = []
    if req.get("artifacts"):
        missing.extend(artifact_missing(state, include_workflow=bool(req.get("workflow_log"))))
    if req.get("subagent") and not evidence.get("subagent_used"):
        missing.append("run_subagent evidence")
    if req.get("review") and not evidence.get("reviewer_used"):
        missing.append("independent reviewer evidence")

    if not missing:
        state["active"] = False
        state["completed"] = True
        try:
            save_state(state)
        except Exception:
            pass
        return

    reason = (
        "process-gate: нельзя завершать нетривиальную задачу молча; отсутствуют gates: "
        + ", ".join(missing)
        + ". Выполни недостающее сейчас. Если текущий режим Plan/Ask или недоступность инструмента не позволяет закрыть gate, "
        "не выдумывай выполнение: явно перечисли gate=pending, причину режима и что должно быть выполнено после перехода в Code/Accept Edits/Smart/Bypass. "
        "Это одноразовый stop-gate; повторное завершение не блокируется, но pending обязан быть в финальном ответе."
    )
    emit({"decision": "block", "reason": reason})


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


def write_emergency_checkpoint(state):
    """Write a minimal recovery artifact before compaction.

    A hook cannot know the agent's in-memory reasoning, so this is deliberately
    a fallback rather than a replacement for /process-story:checkpoint. It never
    overwrites an existing root checkpoint; a stale root checkpoint is preserved
    and the emergency snapshot goes to .devin/emergency-checkpoint.md.
    """
    branch = git_output(["rev-parse", "--abbrev-ref", "HEAD"])
    head = git_output(["rev-parse", "HEAD"])
    status = git_output(["status", "--porcelain"])
    dirty = [line[3:] for line in status.splitlines() if len(line) > 3]
    created = utc_now()
    prompt = state.get("prompt_excerpt") or state.get("last_prompt_excerpt") or "не записан"
    content = [
        "---",
        f"created: {created}",
        f"branch: {branch}",
        f"head: {head[:12]}",
        "dirty:",
    ]
    content.extend([f"  - {p}" for p in dirty[:80]] or ["  - none"])
    content.extend([
        "planning:",
        "  - .devin/workflow-log.md",
        "  - .devin/stage-log.md",
        "---",
        "# Checkpoint: аварийный снимок перед компакцией",
        "",
        "## Где сейчас дела",
        f"Автоматический fallback process-gate. Исходный prompt: {prompt}",
        "Полное состояние рассуждений здесь не записано: перед компакцией агент обязан был выполнить /process-story:checkpoint.",
        "",
        "## Следующее действие",
        "Прочитать этот файл, хвост .devin/workflow-log.md и .devin/stage-log.md; восстановить текущий шаг по ним, затем записать полноценный CHECKPOINT.md.",
        "",
        "## Сделано",
        "Неизвестно из hook: смотри workflow-log и git status ниже.",
        "",
        "## В работе",
        prompt,
        "",
        "## Решения",
        "Не записаны автоматически.",
        "",
        "## Открытые вопросы",
        "Не записаны автоматически.",
        "",
        "## Тупики",
        "Не записаны автоматически.",
        "",
        "## Как проверить",
        "git status; хвост .devin/workflow-log.md; .devin/stage-log.md.",
        "",
        "## Заметка",
        "Это минимальный аварийный артефакт, созданный hook перед компакцией, а не полноценный checkpoint агента.",
        "",
    ])
    text = "\n".join(content)
    DEVIN_DIR.mkdir(parents=True, exist_ok=True)
    emergency = DEVIN_DIR / "emergency-checkpoint.md"
    emergency.write_text(text, encoding="utf-8")
    root_checkpoint = ROOT / "CHECKPOINT.md"
    if not root_checkpoint.exists():
        root_checkpoint.write_text(text, encoding="utf-8")
        return "CHECKPOINT.md"
    return ".devin/emergency-checkpoint.md"


def handle_precompact(payload):
    state = load_state()
    written = ""
    if state.get("active"):
        since = float(state.get("started_epoch") or 0)
        if not fresh_file(ROOT / "CHECKPOINT.md", since):
            try:
                written = write_emergency_checkpoint(state)
            except Exception:
                written = ""
    msg = "Перед компакцией обязателен полноценный /process-story:checkpoint: hook сохраняет только аварийный минимум, не состояние рассуждений."
    if written:
        msg += f" Аварийный snapshot записан: {written}. После компакции сначала восстанови состояние из него, workflow-log и stage-log."
    emit({
        "hookSpecificOutput": {
            "hookEventName": "PreCompact",
            "additionalContext": msg,
        }
    })


def main():
    payload = read_payload()
    event = sys.argv[1] if len(sys.argv) > 1 else ""
    if event == "prompt":
        handle_prompt(payload)
    elif event == "pre":
        handle_pre(payload)
    elif event == "stop":
        handle_stop(payload)
    elif event == "precompact":
        handle_precompact(payload)


if __name__ == "__main__":
    main()
