#!/usr/bin/env python3
"""Process-gate self-test (P1): canary hook payloads against
plugins/process-story/hooks/process-gate.py.

Same code runs locally and in CI: platform hooks are not needed — each case
spawns a throwaway project dir (DEVIN_PROJECT_DIR), calls the gate script
directly with a fake UserPromptSubmit/PreToolUse/PostToolUse/Stop payload
and asserts the decision. A dead or disabled gate fails the run.
Exit 0 = all gates alive.
"""
import json
import os
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GATE = ROOT / "plugins" / "process-story" / "hooks" / "process-gate.py"
HOOKS_PATH = ROOT / "plugins" / "process-story" / "hooks.json"

passed, failed, skipped = [], [], []


class Proj:
    """Throwaway consuming project with process-gate state under .devin/."""

    def __init__(self):
        self.dir = Path(tempfile.mkdtemp(prefix="pgate-selftest-"))
        (self.dir / ".devin").mkdir(parents=True, exist_ok=True)
        self.env = dict(os.environ, DEVIN_PROJECT_DIR=str(self.dir))

    def call(self, mode, payload):
        r = subprocess.run(
            ["python3", str(GATE), mode],
            input=json.dumps(payload), text=True, capture_output=True,
            cwd=self.dir, env=self.env, timeout=60)
        decision_block, ctx = False, ""
        for line in r.stdout.splitlines():
            try:
                obj = json.loads(line)
            except Exception:
                continue
            if obj.get("decision") == "block":
                decision_block = True
                ctx += " " + str(obj.get("reason") or "")
            ctx += " " + json.dumps(
                obj.get("hookSpecificOutput") or {}, ensure_ascii=False)
        return decision_block, ctx, r.stdout.strip()

    def write(self, rel, text):
        p = self.dir / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    def events(self):
        p = self.dir / ".devin" / "process-events.jsonl"
        if not p.exists():
            return []
        return [json.loads(ln) for ln in p.read_text().splitlines() if ln.strip()]


def check(name, cond, detail=""):
    if cond:
        passed.append(name)
    else:
        failed.append(f"{name}" + (f" — {detail[:300]}" if detail else ""))


def check_block(name, blocked, ctx, needle=""):
    ok = blocked and (not needle or needle in ctx)
    check(name, ok, f"blocked={blocked} needle={needle!r} ctx={ctx}")


VALID_CHECKPOINT = """---
created: {created}
branch: test
head: abc123
---
# Checkpoint: тестовая задача

## Где сейчас дела
Реализация фичи X, шаг 2 из 4.

## Следующее действие
Дописать обработчик в src/x.py и прогнать тест.

## Сделано
Скелет модуля и фикстуры.

## В работе
Обработчик события.

## Решения
Выбран вариант B по критерию latency.

## Открытые вопросы
Нет.

## Тупики
Подход A — не проходит по памяти.

## Как проверить
python3 -m pytest tests/test_x.py
"""

VALID_STAGE_LOG = """# Stage Log

## Текущее состояние

- Последний закрытый этап: нет, задача в работе
- Гейты: ревью — pending, мутации — pending
- Pending: ревью после реализации
"""

STAGE_LOG_MULTILINE_PENDING = """# Stage Log

## Текущее состояние

- Последний закрытый этап: нет, задача в работе
- Гейты: ревью — pending, мутации — pending
- Pending:
  - ревью после реализации
"""

VALID_WORKFLOW_LOG = """# Workflow Log

## 2026-12-07 — этап-x: реализация обработчика

- Добавлен обработчик события в src/x.py.
- `python3 -m pytest tests/test_x.py` — 3 passed, 0 failed.
"""

WORKFLOW_NO_CHECK = """# Workflow Log

## 2026-12-07 — этап-x: реализация обработчика

- Добавил обработчик события в src/x.py.
"""

LEGACY_CHECKPOINT = VALID_CHECKPOINT.split("---\n", 1)[1].split("---\n", 1)[1]


def wfile(rel, content="x"):
    return {"tool_name": "write",
            "tool_input": {"file_path": str(rel), "content": content}}


def main():
    # 0. Wiring: hooks.json must register the gate on all five events.
    try:
        hooks = json.loads(HOOKS_PATH.read_text(encoding="utf-8"))
        text = json.dumps(hooks)
        for event in ("UserPromptSubmit", "PreToolUse", "PostToolUse",
                      "Stop", "PreCompact"):
            entries = hooks.get(event) or []
            wired = any("process-gate.py" in json.dumps(e) for e in entries)
            check(f"wiring:{event}", wired,
                  "process-gate.py not referenced")
    except Exception as e:
        failed.append(f"wiring: hooks.json unreadable ({e!r})")

    pr = Proj()
    s = {"session_id": "s1"}

    # 1. Trivial prompt: gate stays inactive, no injection.
    blocked, ctx, _ = pr.call("prompt", {**s, "prompt": "который час?"})
    check("trivial-prompt", not blocked and "PROCESS-GATE ACTIVE" not in ctx,
          ctx)
    st = json.loads((pr.dir / ".devin" / "process-state.json").read_text())
    check("trivial-state", st.get("active") is False and
          st.get("status") == "inactive", json.dumps(st)[:200])

    # 2. Non-trivial prompt with overrides: artifacts required, subagent/
    # review off. Injection carries the runtime contract.
    blocked, ctx, _ = pr.call("prompt", {**s, "prompt_id": "p2",
        "prompt": "реализуй фикс механики, без субагентов, без ревью"})
    check("nontrivial-prompt", "PROCESS-GATE ACTIVE" in ctx, ctx)
    st = json.loads((pr.dir / ".devin" / "process-state.json").read_text())
    check("state-classified", st.get("active") and
          st.get("status") == "classified", json.dumps(st)[:200])
    check("state-transitions", any(t.get("to") == "classified"
          for t in st.get("transitions", [])), json.dumps(st)[:200])

    # 3. Mutation before artifacts -> block naming the missing artifacts.
    blocked, ctx, _ = pr.call("pre", {**s, **wfile(pr.dir / "src" / "x.py")})
    check_block("pre:no-artifacts", blocked, ctx, "CHECKPOINT.md")
    check("pre:names-stage-log", "stage-log" in ctx, ctx)
    blocked, ctx, _ = pr.call("pre", {**s,
        "tool_name": "exec",
        "tool_input": {"command": "echo x > src/y.txt"}})
    check("pre:exec-no-artifacts", blocked, ctx)

    # 3b. Вложенный CHECKPOINT.md — project file, не artifact exemption.
    blocked, ctx, _ = pr.call(
        "pre", {**s, **wfile(pr.dir / "docs" / "CHECKPOINT.md")})
    check_block("pre:nested-checkpoint-blocked", blocked, ctx,
                "CHECKPOINT.md")

    # 4. Process exemption: writing artifacts is allowed before gates close.
    blocked, ctx, _ = pr.call("pre", {**s, **wfile(pr.dir / "CHECKPOINT.md")})
    check("exempt:checkpoint-write", not blocked, ctx)
    blocked, ctx, _ = pr.call("pre", {**s, **wfile(pr.dir / ".devin" / "stage-log.md")})
    check("exempt:stage-log-write", not blocked, ctx)

    # 5. Empty CHECKPOINT.md: post marks it invalid, gate stays closed and
    # the block names the missing field.
    pr.write("CHECKPOINT.md", "")
    blocked, ctx, _ = pr.call("post", {**s, **wfile(pr.dir / "CHECKPOINT.md")})
    check("post:empty-marked", "не закрывается" in ctx, ctx)
    st = json.loads((pr.dir / ".devin" / "process-state.json").read_text())
    check("post:invalid-state",
          "CHECKPOINT.md" in (st.get("invalid_artifacts") or {}),
          json.dumps(st)[:200])
    blocked, ctx, _ = pr.call("pre", {**s, **wfile(pr.dir / "src" / "x.py")})
    check_block("pre:empty-checkpoint", blocked, ctx, "файл пуст")

    # 6. Template checkpoint (placeholder text) does not close the gate
    # either — the missing/placeholder field is named.
    pr.write("CHECKPOINT.md", VALID_CHECKPOINT.replace(
        "Дописать обработчик в src/x.py и прогнать тест.", "<действие>"))
    pr.call("post", {**s, **wfile(pr.dir / "CHECKPOINT.md")})
    blocked, ctx, _ = pr.call("pre", {**s, **wfile(pr.dir / "src" / "x.py")})
    check_block("pre:template-checkpoint", blocked, ctx,
                "Следующее действие")

    # 7. Valid checkpoint accepted; stage-log without explicit Pending
    # fails with a named field.
    pr.write("CHECKPOINT.md", VALID_CHECKPOINT.format(
        created=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")))
    blocked, ctx, _ = pr.call("post", {**s, **wfile(pr.dir / "CHECKPOINT.md")})
    check("post:checkpoint-valid", "не закрывается" not in ctx, ctx)
    pr.write(".devin/stage-log.md", "# Stage Log\n\n## Текущее состояние\n\n- Гейты: ревью — pending\n")
    pr.call("post", {**s, **wfile(pr.dir / ".devin" / "stage-log.md")})
    blocked, ctx, _ = pr.call("pre", {**s, **wfile(pr.dir / "src" / "x.py")})
    check_block("pre:no-pending-field", blocked, ctx, "Pending")

    # 8. Both artifacts valid -> mutation passes.
    pr.write(".devin/stage-log.md", VALID_STAGE_LOG)
    pr.call("post", {**s, **wfile(pr.dir / ".devin" / "stage-log.md")})
    blocked, ctx, _ = pr.call("pre", {**s, **wfile(pr.dir / "src" / "x.py")})
    check("pre:valid-artifacts-pass", not blocked, ctx)

    # 8b. Pending списком (многострочное поле) тоже валиден.
    pr.write(".devin/stage-log.md", STAGE_LOG_MULTILINE_PENDING)
    pr.call("post", {**s, **wfile(pr.dir / ".devin" / "stage-log.md")})
    blocked, ctx, _ = pr.call("pre", {**s, **wfile(pr.dir / "src" / "x.py")})
    check("pre:multiline-pending", not blocked, ctx)

    # 9. exec writing only process files passes; exec project mutation
    # gates the same way; hook-owned targets block.
    blocked, ctx, _ = pr.call("pre", {**s,
        "tool_name": "exec",
        "tool_input": {"command": "echo done >> .devin/workflow-log.md"}})
    check("exempt:exec-process-file", not blocked, ctx)
    blocked, ctx, _ = pr.call("pre", {**s,
        "tool_name": "exec",
        "tool_input": {"command": "echo x > src/y.txt"}})
    check("pre:exec-project-file", not blocked, ctx)
    blocked, ctx, _ = pr.call("pre", {**s,
        "tool_name": "exec",
        "tool_input": {"command": "echo x > .devin/process-events.jsonl"}})
    check_block("pre:hook-owned-exec", blocked, ctx, "control-plane")
    blocked, ctx, _ = pr.call("pre", {**s,
        **wfile(pr.dir / ".devin" / "process-state.json")})
    check_block("pre:hook-owned-write", blocked, ctx, "control-plane")

    # 10. Stop: workflow-log entry without verification blocks; a valid
    # entry (date + actions + check) closes the last gate.
    blocked, ctx, _ = pr.call("stop", s)
    check_block("stop:no-workflow", blocked, ctx, "workflow-log")
    pr.write(".devin/workflow-log.md", WORKFLOW_NO_CHECK)
    pr.call("post", {**s, **wfile(pr.dir / ".devin" / "workflow-log.md")})
    blocked, ctx, _ = pr.call("stop", s)
    check_block("stop:workflow-no-check", blocked, ctx, "проверки")
    pr.write(".devin/workflow-log.md", VALID_WORKFLOW_LOG)
    pr.call("post", {**s, **wfile(pr.dir / ".devin" / "workflow-log.md")})
    blocked, ctx, _ = pr.call("stop", s)
    check("stop:valid-passes", not blocked, ctx)
    st = json.loads((pr.dir / ".devin" / "process-state.json").read_text())
    check("state-done", st.get("status") == "done", json.dumps(st)[:200])

    # 11. Evidence gates: subagent/review requirements block stop until a
    # real run_subagent call records evidence. PostToolUse с ошибкой
    # отзывает evidence; успешный вызов + валидные артефакты закрывают все
    # gates; status не откатывается с independent-review-complete.
    pr2 = Proj()
    s2 = {"session_id": "s2"}
    pr2.call("prompt", {**s2,
             "prompt": "архитектурный разбор core и рефакторинг"})
    blocked, ctx, _ = pr2.call("stop", s2)
    check_block("stop:subagent-evidence", blocked, ctx,
                "run_subagent evidence")
    check("stop:reviewer-evidence", "reviewer evidence" in ctx, ctx)

    sub = {"tool_name": "run_subagent",
           "tool_input": {"profile": "process-verify:reviewer",
                          "task": "review"}}
    pr2.call("pre", {**s2, **sub})
    pr2.call("post", {**s2, **sub,
             "tool_response": {"is_error": True, "error": "denied"}})
    blocked, ctx, _ = pr2.call("stop", s2)
    check("stop:evidence-revoked", "reviewer evidence" in ctx, ctx)

    pr2.call("pre", {**s2, **sub})
    pr2.call("post", {**s2, **sub, "tool_response": {"ok": True}})
    st = json.loads((pr2.dir / ".devin" / "process-state.json").read_text())
    check("evidence-bits", st["evidence"]["subagent_used"]
          and st["evidence"]["reviewer_used"], json.dumps(st)[:200])
    check("state:review-complete",
          st.get("status") == "independent-review-complete",
          json.dumps(st)[:200])

    pr2.write("CHECKPOINT.md", VALID_CHECKPOINT.format(
        created=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")))
    pr2.write(".devin/stage-log.md", VALID_STAGE_LOG)
    pr2.write(".devin/workflow-log.md", VALID_WORKFLOW_LOG)
    pr2.call("post", {**s2, **wfile(pr2.dir / ".devin" / "stage-log.md")})
    st = json.loads((pr2.dir / ".devin" / "process-state.json").read_text())
    check("state:no-regress",
          st.get("status") == "independent-review-complete",
          json.dumps(st)[:200])
    blocked, ctx, _ = pr2.call("stop", s2)
    check("stop:full-flow-pass", not blocked, ctx)
    st = json.loads((pr2.dir / ".devin" / "process-state.json").read_text())
    check("state:pr2-done", st.get("status") == "done",
          json.dumps(st)[:200])

    # 12. stop_hook_active never blocks (one-shot gate -> pending report).
    pr4 = Proj()
    s4 = {"session_id": "s4"}
    pr4.call("prompt", {**s4, "prompt": "реализуй фикс, без субагентов, без ревью"})
    blocked, ctx, _ = pr4.call("stop", {**s4, "stop_hook_active": True})
    check("stop:hook-active", not blocked, ctx)
    st = json.loads((pr4.dir / ".devin" / "process-state.json").read_text())
    check("state-pending-done",
          st.get("status") == "done-with-explicit-pending",
          json.dumps(st)[:200])

    # 13. Legacy checkpoint without frontmatter: soft migration — warning
    # in events, not a block.
    pr3 = Proj()
    s3 = {"session_id": "s3"}
    pr3.call("prompt", {**s3,
             "prompt": "реализуй фикс, без субагентов, без ревью"})
    pr3.write("CHECKPOINT.md", LEGACY_CHECKPOINT)
    pr3.write(".devin/stage-log.md", VALID_STAGE_LOG)
    blocked, ctx, _ = pr3.call("post", {**s3, **wfile(pr3.dir / "CHECKPOINT.md")})
    check("legacy:checkpoint-passes", "не закрывается" not in ctx, ctx)
    blocked, ctx, _ = pr3.call("pre", {**s3, **wfile(pr3.dir / "src" / "x.py")})
    check("legacy:mutation-passes", not blocked, ctx)
    ev = pr3.events()
    check("legacy:warning-event",
          any(e.get("event") == "artifact-warning" for e in ev),
          json.dumps(ev)[:300])

    # 14. Every invocation lands in process-events.jsonl.
    ev = pr.events()
    kinds = {e.get("event") for e in ev}
    check("events:invoke", "invoke" in kinds, json.dumps(sorted(kinds)))
    check("events:block-or-artifact",
          bool(kinds & {"block", "artifact-invalid", "artifact-valid",
                        "classify"}), json.dumps(sorted(kinds)))
    check("events:gate-name",
          all(e.get("gate") == "process-gate" for e in ev), "")
    blocks = [e for e in ev if e.get("event") == "block"]
    check("events:uniform-block",
          bool(blocks) and all(
              e.get("decision") == "block" and e.get("reason")
              and e.get("matched_invariant") for e in blocks),
          json.dumps(blocks)[:300])
    check("events:uniform-keys",
          all("decision" in e and "tool_name" in e for e in ev), "")

    # 15. validate-artifacts CLI: exit code follows validity.
    r = subprocess.run(["python3", str(GATE), "validate-artifacts"],
                       text=True, capture_output=True, cwd=pr.dir,
                       env=pr.env, timeout=60)
    rep = json.loads(r.stdout)
    check("cli:valid-ok", r.returncode == 0 and rep.get("ok") is True,
          r.stdout[:200])
    pr.write(".devin/stage-log.md", "")
    r = subprocess.run(["python3", str(GATE), "validate-artifacts"],
                       text=True, capture_output=True, cwd=pr.dir,
                       env=pr.env, timeout=60)
    rep = json.loads(r.stdout)
    check("cli:invalid-rc1", r.returncode == 1 and rep.get("ok") is False,
          r.stdout[:200])

    print(f"process-gate-selftest: {len(passed)} passed, "
          f"{len(failed)} failed, {len(skipped)} skipped")
    for sk in skipped:
        print(f"  SKIP {sk}")
    for f in failed:
        print(f"  FAIL {f}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
