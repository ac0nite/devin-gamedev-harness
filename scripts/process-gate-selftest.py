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
import re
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
                      "Stop", "PreCompact", "PostCompaction"):
            entries = hooks.get(event) or []
            wired = any("process-gate.py" in json.dumps(e) for e in entries)
            check(f"wiring:{event}", wired,
                  "process-gate.py not referenced")
        pg_pre = [e for e in (hooks.get("PreToolUse") or [])
                  if "process-gate.py" in json.dumps(e)]
        check("wiring:pre-skill-matcher",
              bool(pg_pre) and "skill" in (pg_pre[0].get("matcher") or ""),
              json.dumps(pg_pre)[:200])
        pg_post = [e for e in (hooks.get("PostToolUse") or [])
                   if "process-gate.py" in json.dumps(e)]
        check("wiring:post-skill-matcher",
              bool(pg_post) and "skill" in (pg_post[0].get("matcher") or ""),
              json.dumps(pg_post)[:200])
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
    # P4: каждый вид субагента закрывает только свой gate — для задачи с
    # explore+review нужны вызовы обоих профилей.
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
    exp = {"tool_name": "run_subagent",
           "tool_input": {"profile": "subagent_explore",
                          "task": "scan"}}
    pr2.call("pre", {**s2, **sub})
    pr2.call("post", {**s2, **sub,
             "tool_response": {"is_error": True, "error": "denied"}})
    blocked, ctx, _ = pr2.call("stop", s2)
    check("stop:evidence-revoked", "reviewer evidence" in ctx, ctx)

    pr2.call("pre", {**s2, **exp})
    pr2.call("post", {**s2, **exp, "tool_response": {"ok": True}})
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

    # 16. P3 classify matrix: deterministic rules, overrides, ambiguity.
    # Each case: fresh Proj, prompt -> state + classify event checks.
    CLASSIFY_CASES = [
        # (prompt, active, matched_rule, mode, req_off)
        ("который час?", False, "question-form", "normal", None),
        ("что такое dependency injection?", False, "question-form",
         "normal", None),
        ("что такое code review?", False, "question-form", "normal",
         None),
        ("привет", False, "short-prompt", "normal", None),
        ("покажи файл src/Player.cs", False, "question-form", "normal",
         None),
        ("Создай файл src/Player.cs с классом Player", True,
         "mutation-intent", "normal", None),
        ("add a new file src/Player.cs with class Player", True,
         "mutation-intent", "normal", None),
        ("напиши функцию расчёта урона", True, "mutation-intent",
         "normal", None),
        ("удали временный файл", True, "mutation-intent", "normal", None),
        ("разбери GDD и скажи, что с core loop", True, "nontrivial-re",
         "normal", None),
        ("реализуй задачу: логин", True, "nontrivial-re", "normal", None),
        ("реализуй X без harness", False, "override:no-harness",
         "normal", None),
        ("создай файл src/x.cs, никаких лишних шагов и документов",
         False, "override:no-harness", "normal", None),
        ("просто сделай src/x.cs", False, "override:no-harness",
         "normal", None),
        ("quick answer: что такое Mirror", False, "override:no-harness",
         "normal", None),
        ("реализуй X без субагентов", True, "nontrivial-re", "normal",
         "subagent"),
        ("реализуй X без ревью", True, "nontrivial-re", "normal",
         "review"),
        ("без ревью", False, "override-only", "normal", None),
        ("без субагентов", False, "override-only", "normal", None),
        ("ок, без ревью", False, "override-only", "normal", None),
        ("продолжай, без ревью", False, "override-only", "normal",
         None),
        ("process:manual", False, "override-only", "manual", None),
        ("process:strict", False, "override-only", "strict", None),
        ("создай файл src/a.cs без ревью", True, "mutation-intent",
         "normal", "review"),
        ("реализуй фичу process:strict", True, "override:strict",
         "strict", None),
        ("реализуй фичу process:manual", True, "override:manual",
         "manual", None),
        ("давай обсудим устройство проекта подробнее и подумаем, как оно "
         "устроено", True, "ambiguous-fallback", "normal", None),
        ("добавь кнопку в меню", True, "ambiguous-fallback", "normal",
         None),
    ]
    for i, (prompt, want_active, want_rule, want_mode,
            req_off) in enumerate(CLASSIFY_CASES):
        pc = Proj()
        pc.call("prompt", {"session_id": f"cx{i}", "prompt": prompt})
        st = json.loads(
            (pc.dir / ".devin" / "process-state.json").read_text())
        tag = prompt[:38]
        check(f"classify[{i}]:active:{tag}", st.get("active") is want_active,
              json.dumps(st)[:200])
        ev = [e for e in pc.events() if e.get("event") == "classify"]
        got_rule = ev[-1].get("matched_rule") if ev else None
        check(f"classify[{i}]:rule:{tag}", got_rule == want_rule,
              json.dumps(ev)[:200])
        if want_active:
            req = st.get("requirements") or {}
            if req_off:
                check(f"classify[{i}]:req-off:{tag}",
                      req.get(req_off) is False and
                      req_off in (st.get("disabled_gates") or []),
                      json.dumps(st)[:200])
                check(f"classify[{i}]:override-in-state:{tag}",
                      bool(st.get("overrides")), json.dumps(st)[:200])
            if want_mode != "normal":
                check(f"classify[{i}]:mode:{tag}",
                      st.get("mode") == want_mode, json.dumps(st)[:200])
            if want_rule == "ambiguous-fallback":
                check(f"classify[{i}]:ambiguous-flag:{tag}",
                      st.get("ambiguous") is True, json.dumps(st)[:200])
                kinds = {e.get("event") for e in pc.events()}
                check(f"classify[{i}]:ambiguous-event:{tag}",
                      "classify-ambiguous" in kinds,
                      json.dumps(sorted(kinds)))

    # 17. process:strict — pending-декларации не принимаются:
    # stop_hook_active при незакрытых gates блокирует повторно.
    ps = Proj()
    ss = {"session_id": "strict1"}
    ps.call("prompt", {**ss, "prompt": "реализуй фичу process:strict"})
    blocked, ctx, _ = ps.call("stop", {**ss, "stop_hook_active": True})
    check_block("strict:stop-hook-active-blocked", blocked, ctx, "strict")
    blocked, ctx, _ = ps.call("stop", {**ss, "stop_hook_active": True})
    check("strict:still-blocked", blocked, ctx)
    st = json.loads((ps.dir / ".devin" / "process-state.json").read_text())
    check("strict:no-pending-done",
          st.get("status") not in ("done", "done-with-explicit-pending"),
          json.dumps(st)[:200])
    ps.write("CHECKPOINT.md", VALID_CHECKPOINT.format(
        created=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")))
    ps.write(".devin/stage-log.md", VALID_STAGE_LOG)
    ps.write(".devin/workflow-log.md", VALID_WORKFLOW_LOG)
    sub = {"tool_name": "run_subagent",
           "tool_input": {"profile": "process-verify:reviewer",
                          "task": "review"}}
    exp = {"tool_name": "run_subagent",
           "tool_input": {"profile": "subagent_explore",
                          "task": "scan"}}
    ps.call("pre", {**ss, **exp})
    ps.call("post", {**ss, **exp, "tool_response": {"ok": True}})
    ps.call("pre", {**ss, **sub})
    ps.call("post", {**ss, **sub, "tool_response": {"ok": True}})
    blocked, ctx, _ = ps.call("stop", {**ss, "stop_hook_active": True})
    check("strict:green-passes", not blocked, ctx)

    # 18. process:manual — напоминания без blocking: mutation предупреждает,
    # но не блокирует; stop помечает manual_pending.
    pm = Proj()
    sm = {"session_id": "manual1"}
    pm.call("prompt", {**sm, "prompt": "реализуй фичу process:manual"})
    blocked, ctx, _ = pm.call("pre", {**sm, **wfile(pm.dir / "src" / "x.py")})
    check("manual:mutation-not-blocked", not blocked, ctx)
    check("manual:warn-visible", "manual" in ctx.lower(), ctx[:300])
    ev_kinds = {e.get("event") for e in pm.events()}
    check("manual:warn-event", "manual-warn" in ev_kinds,
          json.dumps(sorted(ev_kinds)))
    # manual + hook-owned: control-plane защита не отключается
    # override'ами — запись в process-events.jsonl блокируется
    # (проверяем до stop: после stop state неактивен).
    blocked, ctx, _ = pm.call("pre", {**sm,
        "tool_name": "exec",
        "tool_input": {"command": "echo x > .devin/process-events.jsonl"}})
    check("manual:hook-owned-still-blocked", blocked, ctx)
    blocked, ctx, _ = pm.call("stop", sm)
    check("manual:stop-not-blocked", not blocked, ctx)
    st = json.loads((pm.dir / ".devin" / "process-state.json").read_text())
    check("manual:pending-recorded",
          bool(st.get("manual_pending")) and
          st.get("status") == "done-with-explicit-pending",
          json.dumps(st)[:200])
    check("manual:context-mentions", "manual" in ctx.lower() or
          st.get("mode") == "manual", ctx[:300])

    # 19. Override mid-task: «без субагентов» в продолжение активной задачи
    # (inactive-формулировка → merge в текущий state) снимает subagent gate.
    po = Proj()
    so = {"session_id": "ov1"}
    po.call("prompt", {**so, "prompt": "архитектурный разбор core"})
    st = json.loads((po.dir / ".devin" / "process-state.json").read_text())
    check("midtask:subagent-on", st["requirements"]["subagent"] is True,
          json.dumps(st)[:200])
    po.call("prompt", {**so, "prompt": "без субагентов"})
    st = json.loads((po.dir / ".devin" / "process-state.json").read_text())
    check("midtask:subagent-off",
          st["requirements"]["subagent"] is False and
          "subagent" in (st.get("disabled_gates") or []),
          json.dumps(st)[:200])
    ev_kinds = {e.get("event") for e in po.events()}
    check("midtask:overrides-event", "overrides-applied" in ev_kinds,
          json.dumps(sorted(ev_kinds)))

    # 19b. Конфликт overrides: strict > no-harness — конфликт залогирован,
    # strict побеждает.
    pf = Proj()
    pf.call("prompt", {"session_id": "cf1",
                       "prompt": "реализуй X без harness process:strict"})
    st = json.loads((pf.dir / ".devin" / "process-state.json").read_text())
    check("conflict:strict-wins",
          st.get("active") is True and st.get("mode") == "strict",
          json.dumps(st)[:200])
    ev_kinds = {e.get("event") for e in pf.events()}
    check("conflict:event", "override-conflict" in ev_kinds,
          json.dumps(sorted(ev_kinds)))

    # 19c. Mid-task strict снимает ранее записанные weaker overrides:
    # review возвращается в requirements, «без ревью» не остаётся в state
    # как якобы действующий override, конфликт залогирован.
    pt = Proj()
    stt = {"session_id": "ct2"}
    pt.call("prompt", {**stt, "prompt": "архитектурный разбор core"})
    pt.call("prompt", {**stt, "prompt": "без ревью"})
    pt.call("prompt", {**stt, "prompt": "process:strict"})
    st = json.loads((pt.dir / ".devin" / "process-state.json").read_text())
    check("strict-merge:review-back",
          st["requirements"]["review"] is True and
          st.get("mode") == "strict", json.dumps(st)[:250])
    check("strict-merge:no-stale-override",
          "no-review" not in (st.get("overrides") or {}),
          json.dumps(st)[:250])
    check("strict-merge:gates-clean",
          "review" not in (st.get("disabled_gates") or []),
          json.dumps(st)[:250])
    ev_kinds = {e.get("event") for e in pt.events()}
    check("strict-merge:conflict-event", "override-conflict" in ev_kinds,
          json.dumps(sorted(ev_kinds)))

    # 20. Overrides видны в stop-reason («какой gate и почему выключен»).
    pv = Proj()
    sv = {"session_id": "ov2"}
    pv.call("prompt", {**sv, "prompt": "реализуй задачу без ревью"})
    blocked, ctx, _ = pv.call("stop", sv)
    check("stop:overrides-in-reason", "Overrides" in ctx and
          "review gate" in ctx, ctx[:300])

    # 21. Legacy state без поля overrides/mode — чтение не ломается.
    pl = Proj()
    legacy = {"version": 2, "active": True, "status": "classified",
              "session_id": "lg1",
              "requirements": {"artifacts": True, "subagent": False,
                               "review": False, "workflow_log": True},
              "evidence": {"subagent_used": False, "reviewer_used": False},
              "transitions": [], "invalid_artifacts": {}}
    (pl.dir / ".devin" / "process-state.json").write_text(
        json.dumps(legacy), encoding="utf-8")
    blocked, ctx, _ = pl.call("stop", {"session_id": "lg1"})
    check("legacy:no-overrides-ok", blocked and "workflow-log" in ctx, ctx[:300])

    # 22. P5: precompact пишет аварийный snapshot при активной задаче.
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    pc1 = Proj()
    sc1 = {"session_id": "pc1"}
    pc1.call("prompt", {**sc1,
             "prompt": "реализуй фикс, без субагентов, без ревью"})
    pc1.call("precompact", sc1)
    snap = pc1.dir / ".devin" / "emergency-checkpoint.md"
    check("p5:snapshot-written", snap.exists(), "")
    text = snap.read_text() if snap.exists() else ""
    check("p5:snapshot-emergency", "emergency: true" in text, text[:150])
    check("p5:snapshot-content",
          "status:" in text and "реализуй фикс" in text
          and "pending:" in text and "## Следующий шаг" in text,
          text[:300])
    ev = [e for e in pc1.events()
          if e.get("event") == "precompact-snapshot"]
    check("p5:snapshot-event",
          bool(ev) and (ev[-1].get("fields") or 0) >= 3,
          json.dumps(ev)[:200])
    # В git-репозитории snapshot захватывает ветку, HEAD и dirty-файлы.
    subprocess.run(["git", "init", "-q", "-b", "p5branch"], cwd=pc1.dir,
                   check=True)
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t",
                    "commit", "-qm", "init", "--allow-empty"],
                   cwd=pc1.dir, check=True)
    (pc1.dir / "dirty-file.txt").write_text("x")
    pc1.call("precompact", sc1)
    text = (pc1.dir / ".devin" / "emergency-checkpoint.md").read_text()
    check("p5:snapshot-git-branch", "branch: p5branch" in text,
          text[:300])
    check("p5:snapshot-git-head", "head:" in text
          and "unknown" not in text.split("head:")[1][:20], text[:300])
    check("p5:snapshot-git-head-full",
          bool(re.search(r"^head: [0-9a-f]{40}$", text, re.M)),
          text[:300])
    check("p5:snapshot-git-dirty", "dirty-file.txt" in text, text[:300])

    # 23. precompact при done — snapshot пропускается.
    pc2 = Proj()
    sc2 = {"session_id": "pc2"}
    pc2.call("prompt", {**sc2,
             "prompt": "реализуй фикс, без субагентов, без ревью"})
    pc2.write("CHECKPOINT.md", VALID_CHECKPOINT.format(created=now_iso))
    pc2.write(".devin/stage-log.md", VALID_STAGE_LOG)
    pc2.write(".devin/workflow-log.md", VALID_WORKFLOW_LOG)
    pc2.call("post", {**sc2, **wfile(pc2.dir / "CHECKPOINT.md")})
    pc2.call("stop", sc2)
    st = json.loads((pc2.dir / ".devin" / "process-state.json").read_text())
    check("p5:done-status", st.get("status") == "done",
          json.dumps(st)[:200])
    pc2.call("precompact", sc2)
    check("p5:skip-done",
          not (pc2.dir / ".devin" / "emergency-checkpoint.md").exists(),
          "")
    ev = [e for e in pc2.events()
          if e.get("event") == "precompact-snapshot"]
    check("p5:skip-done-event",
          bool(ev) and ev[-1].get("decision") == "skip",
          json.dumps(ev)[:200])

    # 24. Свежий валидный CHECKPOINT.md → только event, snapshot не пишется.
    pc3 = Proj()
    sc3 = {"session_id": "pc3"}
    pc3.call("prompt", {**sc3,
             "prompt": "реализуй фикс, без субагентов, без ревью"})
    pc3.write("CHECKPOINT.md", VALID_CHECKPOINT.format(created=now_iso))
    pc3.call("precompact", sc3)
    check("p5:fresh-no-snapshot",
          not (pc3.dir / ".devin" / "emergency-checkpoint.md").exists(),
          "")
    kinds = {e.get("event") for e in pc3.events()}
    check("p5:fresh-event", "precompact-fresh-checkpoint" in kinds,
          json.dumps(sorted(kinds)))
    # Свежий checkpoint при postcompact — restore не требуется.
    pc3.call("postcompact", sc3)
    st = json.loads((pc3.dir / ".devin" / "process-state.json").read_text())
    check("p5:fresh-cp-no-restore",
          not st.get("needs_restore")
          and st.get("compactions_since_checkpoint") == 0,
          json.dumps(st)[:200])
    ev = [e for e in pc3.events()
          if e.get("event") == "postcompact-fresh-checkpoint"]
    check("p5:fresh-cp-post-event", bool(ev), json.dumps(ev)[-200:])

    # 25. postcompact → needs_restore; мутации блокируются до restore.
    pc4 = Proj()
    sc4 = {"session_id": "pc4"}
    pc4.call("prompt", {**sc4,
             "prompt": "реализуй фикс, без субагентов, без ревью"})
    pc4.call("precompact", sc4)
    blocked, ctx, _ = pc4.call("postcompact", sc4)
    check("p5:needs-restore-ctx", "NEEDS-RESTORE" in ctx, ctx[:250])
    st = json.loads((pc4.dir / ".devin" / "process-state.json").read_text())
    check("p5:needs-restore-flag",
          st.get("needs_restore") is True
          and st.get("compactions_since_checkpoint") == 1,
          json.dumps(st)[:250])
    blocked, ctx, _ = pc4.call("pre", {**sc4, **wfile(pc4.dir / "src" / "x.py")})
    check_block("p5:mutation-blocked", blocked, ctx, "needs_restore")
    blocked, ctx, _ = pc4.call("pre", {**sc4,
        "tool_name": "exec",
        "tool_input": {"command": "echo x > src/y.txt"}})
    check("p5:exec-blocked", blocked, ctx)
    blocked, ctx, _ = pc4.call("pre", {**sc4, **wfile(pc4.dir / "CHECKPOINT.md")})
    check("p5:process-exempt-under-restore", not blocked, ctx)
    # Restore = запись валидного свежего CHECKPOINT.md.
    pc4.write("CHECKPOINT.md", VALID_CHECKPOINT.format(created=now_iso))
    pc4.call("post", {**sc4, **wfile(pc4.dir / "CHECKPOINT.md")})
    st = json.loads((pc4.dir / ".devin" / "process-state.json").read_text())
    check("p5:restore-clears-flag",
          st.get("needs_restore") is False
          and st.get("compactions_since_checkpoint") == 0,
          json.dumps(st)[:250])
    check("p5:restored-transition",
          any(t.get("to") == "restored" for t in st.get("transitions", [])),
          json.dumps(st.get("transitions"))[:250])
    ev = [e for e in pc4.events() if e.get("event") == "restored"]
    check("p5:restored-event", bool(ev), json.dumps(ev)[-200:])
    pc4.write(".devin/stage-log.md", VALID_STAGE_LOG)
    pc4.call("post", {**sc4, **wfile(pc4.dir / ".devin" / "stage-log.md")})
    blocked, ctx, _ = pc4.call("pre", {**sc4, **wfile(pc4.dir / "src" / "x.py")})
    check("p5:mutation-after-restore", not blocked, ctx)

    # 26. Restore через вызов restore-skill снимает needs_restore.
    pc5 = Proj()
    sc5 = {"session_id": "pc5"}
    pc5.call("prompt", {**sc5,
             "prompt": "реализуй фикс, без субагентов, без ревью"})
    pc5.call("postcompact", sc5)
    blocked, ctx, _ = pc5.call("pre", {**sc5,
        "tool_name": "skill",
        "tool_input": {"skill": "process-story:restore"}})
    check("p5:restore-skill-allowed", not blocked, ctx)
    st = json.loads((pc5.dir / ".devin" / "process-state.json").read_text())
    check("p5:restore-skill-clears",
          st.get("needs_restore") is False
          and st.get("compactions_since_checkpoint") == 0
          and any(t.get("to") == "restored"
                  for t in st.get("transitions", [])),
          json.dumps(st)[:250])

    # 26b. Restore-skill сбрасывает счётчик компакций; ошибка вызова
    # отзывает restore (needs_restore возвращается).
    pc5b = Proj()
    sc5b = {"session_id": "pc5b"}
    pc5b.call("prompt", {**sc5b,
              "prompt": "реализуй фикс, без субагентов, без ревью"})
    pc5b.call("postcompact", sc5b)
    pc5b.call("postcompact", sc5b)
    pc5b.call("pre", {**sc5b,
        "tool_name": "skill",
        "tool_input": {"skill": "process-story:restore"}})
    st = json.loads((pc5b.dir / ".devin" / "process-state.json").read_text())
    check("p5:restore-skill-resets-counter",
          st.get("needs_restore") is False
          and st.get("compactions_since_checkpoint") == 0,
          json.dumps(st)[:250])
    pc5c = Proj()
    sc5c = {"session_id": "pc5c"}
    pc5c.call("prompt", {**sc5c,
              "prompt": "реализуй фикс, без субагентов, без ревью"})
    pc5c.call("postcompact", sc5c)
    pc5c.call("pre", {**sc5c,
        "tool_name": "skill",
        "tool_input": {"skill": "process-story:restore"}})
    pc5c.call("post", {**sc5c,
        "tool_name": "skill",
        "tool_input": {"skill": "process-story:restore"},
        "tool_response": {"is_error": True, "error": "skill failed"}})
    st = json.loads((pc5c.dir / ".devin" / "process-state.json").read_text())
    check("p5:restore-skill-failed-revokes",
          st.get("needs_restore") is True
          and st.get("compactions_since_checkpoint") == 1
          and not any(t.get("to") == "restored"
                      for t in st.get("transitions", [])),
          json.dumps(st)[:250])
    ev = [e for e in pc5c.events() if e.get("event") == "restore-failed"]
    check("p5:restore-failed-event", bool(ev), "")

    # 27. Повторные компакции без нового checkpoint → degraded-state.
    pc6 = Proj()
    sc6 = {"session_id": "pc6"}
    pc6.call("prompt", {**sc6,
             "prompt": "реализуй фикс, без субагентов, без ревью"})
    pc6.call("postcompact", sc6)
    blocked, ctx, _ = pc6.call("postcompact", sc6)
    check("p5:degraded-ctx",
          "DEGRADED-STATE" in ctx and "session-handoff" in ctx, ctx[:300])
    ev = [e for e in pc6.events() if e.get("event") == "degraded-state"]
    check("p5:degraded-event", bool(ev), "")
    st = json.loads((pc6.dir / ".devin" / "process-state.json").read_text())
    check("p5:degraded-counter",
          st.get("compactions_since_checkpoint") == 2,
          json.dumps(st)[:200])

    # 28. process:manual — restore не требуется (override честнее блока).
    pc7 = Proj()
    sc7 = {"session_id": "pc7"}
    pc7.call("prompt", {**sc7, "prompt": "реализуй фичу process:manual"})
    blocked, ctx, _ = pc7.call("postcompact", sc7)
    st = json.loads((pc7.dir / ".devin" / "process-state.json").read_text())
    check("p5:manual-no-needs-restore",
          not st.get("needs_restore"), json.dumps(st)[:200])
    blocked, ctx, _ = pc7.call("pre", {**sc7, **wfile(pc7.dir / "src" / "x.py")})
    check("p5:manual-mutation-free", not blocked, ctx)

    # 29. «без harness» / неактивный процесс — postcompact ничего не требует.
    pc8 = Proj()
    sc8 = {"session_id": "pc8"}
    pc8.call("prompt", {**sc8, "prompt": "реализуй X без harness"})
    pc8.call("postcompact", sc8)
    st = json.loads((pc8.dir / ".devin" / "process-state.json").read_text())
    check("p5:inactive-no-restore", not st.get("needs_restore"),
          json.dumps(st)[:200])
    ev = [e for e in pc8.events() if e.get("event") == "postcompact"]
    check("p5:inactive-postcompact-skip",
          bool(ev) and ev[-1].get("decision") == "skip",
          json.dumps(ev)[:200])

    # 30. session-handoff блокируется без валидного CHECKPOINT.md.
    pc9 = Proj()
    sc9 = {"session_id": "pc9"}
    pc9.call("prompt", {**sc9,
             "prompt": "реализуй фикс, без субагентов, без ревью"})
    handoff = {"tool_name": "skill",
               "tool_input": {"skill": "process-story:session-handoff"}}
    blocked, ctx, _ = pc9.call("pre", {**sc9, **handoff})
    check_block("p5:handoff-blocked", blocked, ctx, "CHECKPOINT.md")
    pc9.write("CHECKPOINT.md", VALID_CHECKPOINT.format(created=now_iso))
    blocked, ctx, _ = pc9.call("pre", {**sc9, **handoff})
    check("p5:handoff-allowed", not blocked, ctx)
    # Несвязанные skills не гейтятся.
    blocked, ctx, _ = pc9.call("pre", {**sc9,
        "tool_name": "skill",
        "tool_input": {"skill": "process-story:story-loop"}})
    check("p5:other-skill-free", not blocked, ctx)

    # 31. needs_restore переживает новый nontrivial-промпт той же сессии.
    pcA = Proj()
    scA = {"session_id": "pcA"}
    pcA.call("prompt", {**scA,
             "prompt": "реализуй фикс, без субагентов, без ревью"})
    pcA.call("postcompact", scA)
    pcA.call("prompt", {**scA,
             "prompt": "реализуй другую задачу, без субагентов, без ревью"})
    st = json.loads((pcA.dir / ".devin" / "process-state.json").read_text())
    check("p5:needs-restore-carried",
          st.get("needs_restore") is True
          and st.get("compactions_since_checkpoint") == 1,
          json.dumps(st)[:250])
    ev = [e for e in pcA.events()
          if e.get("event") == "restore-pending-carried"]
    check("p5:carried-event", bool(ev), json.dumps(ev)[-200:])
    blocked, ctx, _ = pcA.call("pre", {**scA,
                                     **wfile(pcA.dir / "src" / "x.py")})
    check_block("p5:carried-mutation-blocked", blocked, ctx, "needs_restore")
    pcA.write("CHECKPOINT.md", VALID_CHECKPOINT.format(created=now_iso))
    pcA.call("post", {**scA, **wfile(pcA.dir / "CHECKPOINT.md")})
    st = json.loads((pcA.dir / ".devin" / "process-state.json").read_text())
    check("p5:carried-restored",
          st.get("needs_restore") is False
          and any(t.get("to") == "restored"
                  for t in st.get("transitions", [])),
          json.dumps(st)[:250])

    # 31b. Тривиальный промпт не снимает restore-требование: state
    # мержится (задача остаётся активной), мутации блокируются.
    pcB = Proj()
    scB = {"session_id": "pcB"}
    pcB.call("prompt", {**scB,
             "prompt": "реализуй фикс, без субагентов, без ревью"})
    pcB.call("postcompact", scB)
    pcB.call("prompt", {**scB, "prompt": "который час?"})
    st = json.loads((pcB.dir / ".devin" / "process-state.json").read_text())
    check("p5:trivial-carries-restore",
          st.get("needs_restore") is True and st.get("active") is True,
          json.dumps(st)[:250])
    blocked, ctx, _ = pcB.call("pre", {**scB,
                                     **wfile(pcB.dir / "src" / "x.py")})
    check_block("p5:trivial-carried-blocked", blocked, ctx,
                "needs_restore")

    # 31c. Payload без session_id — restore-требование не теряется
    # (консервативный carry при неизвестной сессии).
    pcC = Proj()
    pcC.call("prompt", {"session_id": "pcC",
             "prompt": "реализуй фикс, без субагентов, без ревью"})
    pcC.call("postcompact", {"session_id": "pcC"})
    pcC.call("prompt", {"prompt": "который час?"})
    st = json.loads((pcC.dir / ".devin" / "process-state.json").read_text())
    check("p5:no-session-id-carries-restore",
          st.get("needs_restore") is True and st.get("active") is True,
          json.dumps(st)[:250])
    blocked, ctx, _ = pcC.call("pre", {"session_id": "pcC",
                                     **wfile(pcC.dir / "src" / "x.py")})
    check_block("p5:no-session-id-blocked", blocked, ctx, "needs_restore")

    # 32. P4 — profile routing, binding, fanout, disabled, legacy.
    def st_of(p):
        return json.loads(
            (p.dir / ".devin" / "process-state.json").read_text())

    REV = {"tool_name": "run_subagent",
           "tool_input": {"profile": "process-verify:reviewer",
                          "task": "independent review"}}
    EXP = {"tool_name": "run_subagent",
           "tool_input": {"profile": "subagent_explore", "task": "fanout"}}
    PLAN = {"tool_name": "run_subagent",
            "tool_input": {"profile": "process-verify:plan-reviewer",
                           "task": "design review"}}

    # 32a. explore-вызов закрывает только explore-gate, не review.
    pe = Proj()
    se = {"session_id": "e1"}
    pe.call("prompt", {**se, "prompt": "архитектурный разбор core"})
    pe.call("pre", {**se, **EXP})
    pe.call("post", {**se, **EXP, "tool_response": {"ok": True}})
    st = st_of(pe)
    check("p4:explore-bit", st["evidence"]["explore_used"] is True,
          json.dumps(st["evidence"])[:250])
    check("p4:explore-not-reviewer",
          st["evidence"]["reviewer_used"] is False
          and st["evidence"]["plan_reviewer_used"] is False,
          json.dumps(st["evidence"])[:250])
    blocked, ctx, _ = pe.call("stop", se)
    check("p4:explore-closes-subagent",
          blocked and "run_subagent evidence" not in ctx, ctx)
    check_block("p4:explore-review-open", blocked, ctx,
                "reviewer evidence")

    # 32b. reviewer-вызов закрывает только review-gate, не explore.
    prv = Proj()
    srv = {"session_id": "r1"}
    prv.call("prompt", {**srv, "prompt": "архитектурный разбор core"})
    prv.call("pre", {**srv, **REV})
    prv.call("post", {**srv, **REV, "tool_response": {"ok": True}})
    blocked, ctx, _ = prv.call("stop", srv)
    check("p4:reviewer-not-explore",
          blocked and "run_subagent evidence" in ctx
          and "reviewer evidence" not in ctx, ctx)

    # 32c. plan-reviewer закрывает review-gate (отдельный бит).
    pp = Proj()
    spp = {"session_id": "pl1"}
    pp.call("prompt", {**spp, "prompt": "архитектурный разбор design"})
    pp.call("pre", {**spp, **PLAN})
    pp.call("post", {**spp, **PLAN, "tool_response": {"ok": True}})
    st = st_of(pp)
    check("p4:plan-reviewer-bit",
          st["evidence"]["plan_reviewer_used"] is True
          and st["evidence"]["reviewer_used"] is False,
          json.dumps(st["evidence"])[:250])
    blocked, ctx, _ = pp.call("stop", spp)
    check("p4:plan-reviewer-closes-review",
          blocked and "reviewer evidence" not in ctx, ctx)

    # 32d. Точный матч: «review» в тексте задачи ≠ reviewer; неизвестный
    # профиль (senior-reviewer) не засчитывается.
    px = Proj()
    sx = {"session_id": "x1"}
    px.call("prompt", {**sx, "prompt": "архитектурный разбор core"})
    px.call("pre", {**sx,
        "tool_name": "run_subagent",
        "tool_input": {"profile": "subagent_explore",
                       "task": "review review review"}})
    px.call("pre", {**sx,
        "tool_name": "run_subagent",
        "tool_input": {"profile": "senior-reviewer", "task": "x"}})
    st = st_of(px)
    check("p4:exact-match-required",
          st["evidence"]["reviewer_used"] is False
          and st["evidence"]["plan_reviewer_used"] is False,
          json.dumps(st["evidence"])[:250])
    blocked, ctx, _ = px.call("stop", sx)
    check_block("p4:task-text-no-review", blocked, ctx,
                "reviewer evidence")

    # 32e. subagent_general — unrelated: именованные gates не закрывает.
    pg = Proj()
    sg = {"session_id": "g1"}
    pg.call("prompt", {**sg, "prompt": "архитектурный разбор core"})
    gen = {"tool_name": "run_subagent",
           "tool_input": {"profile": "subagent_general", "task": "side"}}
    pg.call("pre", {**sg, **gen})
    pg.call("post", {**sg, **gen, "tool_response": {"ok": True}})
    st = st_of(pg)
    check("p4:general-recorded",
          st["evidence"]["subagent_used"] is True,
          json.dumps(st["evidence"])[:250])
    blocked, ctx, _ = pg.call("stop", sg)
    check("p4:general-unrelated",
          blocked and "run_subagent evidence" in ctx
          and "reviewer evidence" in ctx, ctx)

    # 32f. Привязка к задаче: reviewer-вызов прошлой задачи не считается.
    pb = Proj()
    sb = {"session_id": "b1"}
    pb.call("prompt", {**sb, "prompt": "архитектурный разбор core"})
    pb.call("pre", {**sb, **REV})
    pb.call("post", {**sb, **REV, "tool_response": {"ok": True}})
    pb.call("prompt", {**sb,
        "prompt": "реализуй задачу, без субагентов"})
    st = st_of(pb)
    check("p4:cross-task-fresh",
          not (st["evidence"].get("calls") or [])
          and st["evidence"]["reviewer_used"] is False,
          json.dumps(st["evidence"])[:250])
    blocked, ctx, _ = pb.call("stop", sb)
    check_block("p4:cross-task-not-counted", blocked, ctx,
                "reviewer evidence")

    # 32f2. Записи, привязанные к другой сессии/эпохе, не засчитываются —
    # даже если плоские биты в state стоят true.
    pbb = Proj()
    forged = {
        "version": 2, "active": True, "status": "classified",
        "session_id": "sNEW", "started_epoch": 2000.0,
        "requirements": {"artifacts": False, "subagent": True,
                         "review": True, "workflow_log": False},
        "evidence": {
            "subagent_used": True, "reviewer_used": True,
            "explore_used": True,
            "calls": [
                {"kind": "explore", "status": "ok",
                 "task_epoch": 999.0, "session_id": "sOLD"},
                {"kind": "reviewer", "status": "ok",
                 "task_epoch": 999.0, "session_id": "sOLD"}]},
        "transitions": []}
    (pbb.dir / ".devin" / "process-state.json").write_text(
        json.dumps(forged), encoding="utf-8")
    blocked, ctx, _ = pbb.call("stop", {"session_id": "sNEW"})
    check("p4:unbound-rejected",
          blocked and "run_subagent evidence" in ctx
          and "reviewer evidence" in ctx, ctx)

    # 32g. fanout-limit: >4 параллельных explore → advisory warning.
    pf = Proj()
    sf = {"session_id": "f1"}
    pf.call("prompt", {**sf, "prompt": "архитектурный разбор core"})
    for _ in range(FANOUT := 4):
        pf.call("pre", {**sf, **EXP})
    blocked, ctx, _ = pf.call("pre", {**sf, **EXP})
    check("p4:fanout-warn",
          not blocked and "fanout-limit" in ctx, ctx)
    ev = [e for e in pf.events() if e.get("event") == "fanout-limit"]
    check("p4:fanout-event",
          bool(ev) and ev[-1].get("explore_calls") == 5
          and ev[-1].get("decision") == "warn",
          json.dumps(ev)[:250])

    # 32h. «развей на больше» — пользовательское расширение лимита.
    pf.call("prompt", {**sf, "prompt": "развей на больше"})
    st = st_of(pf)
    check("p4:fanout-override", st.get("fanout_override") is True,
          json.dumps(st)[:250])
    blocked, ctx, _ = pf.call("pre", {**sf, **EXP})
    check("p4:fanout-no-warn-after-override",
          not blocked and "fanout-limit" not in ctx, ctx)
    check("p4:fanout-override-visible",
          "fanout-extend" in (st.get("overrides") or {}),
          json.dumps(st.get("overrides"))[:200])

    # 32i. disabled-detection: «no API providers» →
    # pending(subagents-disabled) с причиной, не silent skip.
    pd = Proj()
    sd = {"session_id": "d1"}
    pd.call("prompt", {**sd, "prompt": "архитектурный разбор core"})
    pd.call("pre", {**sd, **REV})
    pd.call("post", {**sd, **REV,
        "tool_response": {"is_error": True,
                          "error": "no API providers are available"}})
    st = st_of(pd)
    check("p4:disabled-flag",
          st["evidence"].get("subagents_disabled")
          == "no API providers are available",
          json.dumps(st["evidence"])[:300])
    check("p4:disabled-revoked",
          st["evidence"]["reviewer_used"] is False
          and st["evidence"]["subagent_used"] is False,
          json.dumps(st["evidence"])[:250])
    check("p4:disabled-event",
          any(e.get("event") == "subagents-disabled"
              and e.get("decision") == "pending"
              for e in pd.events()), "")
    blocked, ctx, _ = pd.call("stop", sd)
    check("p4:disabled-pending-reason",
          "pending(subagents-disabled): no API providers" in ctx, ctx)

    # 32j. Транзиент: успешный вызов после disabled снимает флаг.
    pd.call("pre", {**sd, **REV})
    pd.call("post", {**sd, **REV, "tool_response": {"ok": True}})
    st = st_of(pd)
    check("p4:disabled-transient-clear",
          "subagents_disabled" not in st["evidence"]
          and st["evidence"]["reviewer_used"] is True,
          json.dumps(st["evidence"])[:250])

    # 32k. Legacy state без calls[] читается: старые биты закрывают свои
    # gates (subagent_used→explore-gate, reviewer_used→review-gate).
    pl2 = Proj()
    legacy = {
        "version": 2, "active": True, "status": "classified",
        "session_id": "lg4", "started_epoch": 1.0,
        "requirements": {"artifacts": False, "subagent": True,
                         "review": True, "workflow_log": False},
        "evidence": {"subagent_used": True, "reviewer_used": True},
        "transitions": []}
    (pl2.dir / ".devin" / "process-state.json").write_text(
        json.dumps(legacy), encoding="utf-8")
    blocked, ctx, _ = pl2.call("stop", {"session_id": "lg4"})
    check("p4:legacy-reads", not blocked, ctx)
    # legacy subagent_used без reviewer_used → review gate открыт.
    legacy["evidence"]["reviewer_used"] = False
    (pl2.dir / ".devin" / "process-state.json").write_text(
        json.dumps(legacy), encoding="utf-8")
    blocked, ctx, _ = pl2.call("stop", {"session_id": "lg4"})
    check("p4:legacy-review-open",
          blocked and "reviewer evidence" in ctx, ctx)
    # Миграция: первый P4-вызов материализует legacy-биты в calls[].
    pl2.call("pre", {"session_id": "lg4", **EXP})
    st = st_of(pl2)
    calls = st["evidence"].get("calls") or []
    check("p4:legacy-migrated",
          any(c.get("kind") == "legacy" for c in calls)
          and any(c.get("kind") == "explore" for c in calls),
          json.dumps(calls)[:300])

    # 32l. Вердикт и профиль попадают в запись и событие (отчёт).
    pv2 = Proj()
    sv2 = {"session_id": "v1"}
    pv2.call("prompt", {**sv2, "prompt": "архитектурный разбор core"})
    pv2.call("pre", {**sv2, **REV})
    pv2.call("post", {**sv2, **REV,
        "tool_response": {"ok": True,
                          "text": "findings…\ngate: passed\nVerdict: ship."}})
    st = st_of(pv2)
    rec = (st["evidence"].get("calls") or [{}])[-1]
    check("p4:verdict-captured",
          rec.get("verdict") == "gate: passed"
          and rec.get("profile") == "process-verify:reviewer",
          json.dumps(rec)[:250])
    ev = [e for e in pv2.events()
          if e.get("event") == "subagent-completed"]
    check("p4:verdict-event",
          bool(ev) and ev[-1].get("verdict") == "gate: passed"
          and ev[-1].get("profile") == "process-verify:reviewer",
          json.dumps(ev)[:250])

    # 32m. background-вызов: привязка записана, completion unobserved.
    pbg = Proj()
    sbg = {"session_id": "bg1", "prompt_id": "pbg1"}
    pbg.call("prompt", {**sbg, "prompt": "архитектурный разбор core"})
    bg = {"tool_name": "run_subagent",
          "tool_input": {"profile": "subagent_explore", "task": "fanout",
                         "is_background": True}}
    pbg.call("pre", {**sbg, **bg})
    pbg.call("post", {**sbg, **bg})  # tool_response отсутствует
    st = st_of(pbg)
    rec = (st["evidence"].get("calls") or [{}])[-1]
    check("p4:background-bound",
          rec.get("background") is True
          and rec.get("session_id") == "bg1"
          and rec.get("prompt_id") == "pbg1"
          and rec.get("task_epoch") == st.get("started_epoch"),
          json.dumps(rec)[:250])
    check("p4:background-unobserved",
          rec.get("status") == "unobserved",
          json.dumps(rec)[:250])
    check("p4:background-event",
          any(e.get("event") == "subagent-background"
              for e in pbg.events()), "")
    check("p4:background-still-counts",
          st["evidence"]["explore_used"] is True,
          json.dumps(st["evidence"])[:250])

    # 32m2. tool_response у background — ack запуска (platform finding):
    # статус «launched», не «ok»; disabled-флаг ack'ом не снимается.
    pbg2 = Proj()
    sbg2 = {"session_id": "bg2"}
    pbg2.call("prompt", {**sbg2, "prompt": "архитектурный разбор core"})
    pbg2.call("pre", {**sbg2, **EXP})
    pbg2.call("post", {**sbg2, **EXP,
        "tool_response": {"is_error": True,
                          "error": "no API providers are available"}})
    pbg2.call("pre", {**sbg2, **bg})
    pbg2.call("post", {**sbg2, **bg,
        "tool_response": {"ok": True, "text": "started agent bg-7"}})
    st = st_of(pbg2)
    rec = (st["evidence"].get("calls") or [{}])[-1]
    check("p4:background-launched",
          rec.get("status") == "launched", json.dumps(rec)[:250])
    check("p4:launch-ack-keeps-disabled",
          bool(st["evidence"].get("subagents_disabled")),
          json.dumps(st["evidence"])[:300])
    ev = [e for e in pbg2.events()
          if e.get("event") == "subagent-background"]
    check("p4:background-launched-event",
          bool(ev) and ev[-1].get("status") == "launched",
          json.dumps(ev)[:250])

    # 32n. Частичный отзыв: failed reviewer не трогает ok explore.
    pn = Proj()
    sn = {"session_id": "n1"}
    pn.call("prompt", {**sn, "prompt": "архитектурный разбор core"})
    pn.call("pre", {**sn, **EXP})
    pn.call("post", {**sn, **EXP, "tool_response": {"ok": True}})
    pn.call("pre", {**sn, **REV})
    pn.call("post", {**sn, **REV,
        "tool_response": {"is_error": True, "error": "boom"}})
    st = st_of(pn)
    check("p4:partial-revoke",
          st["evidence"]["explore_used"] is True
          and st["evidence"]["reviewer_used"] is False
          and st["evidence"]["subagent_used"] is True,
          json.dumps(st["evidence"])[:300])

    # 32o. subagent_failed не залипает: успешный вызов после ошибки
    # снимает флаг (observability-флаг не должен врать).
    prf = Proj()
    srf = {"session_id": "rf1"}
    prf.call("prompt", {**srf, "prompt": "архитектурный разбор core"})
    prf.call("pre", {**srf, **EXP})
    prf.call("post", {**srf, **EXP,
        "tool_response": {"is_error": True, "error": "boom"}})
    prf.call("pre", {**srf, **EXP})
    prf.call("post", {**srf, **EXP, "tool_response": {"ok": True}})
    st = st_of(prf)
    check("p4:failed-flag-cleared",
          "subagent_failed" not in st["evidence"],
          json.dumps(st["evidence"])[:250])

    # 32p. Post без pending своего профиля не трогает чужой pending:
    # unrelated-ответ не может пометить reviewer-запись как ok.
    pmx = Proj()
    smx = {"session_id": "mx1"}
    pmx.call("prompt", {**smx, "prompt": "архитектурный разбор core"})
    pmx.call("pre", {**smx, **REV})
    gen2 = {"tool_name": "run_subagent",
            "tool_input": {"profile": "subagent_general", "task": "x"}}
    pmx.call("post", {**smx, **gen2, "tool_response": {"ok": True}})
    st = st_of(pmx)
    calls = st["evidence"].get("calls") or []
    check("p4:no-cross-profile-attr",
          calls[0].get("kind") == "reviewer"
          and calls[0].get("status") == "pending"
          and calls[-1].get("kind") == "general"
          and calls[-1].get("status") == "ok",
          json.dumps(calls)[:300])

    # 32q. Вердикт из структурного tool_response {"gate": "passed"}.
    pvd = Proj()
    svd = {"session_id": "vd1"}
    pvd.call("prompt", {**svd, "prompt": "архитектурный разбор core"})
    pvd.call("pre", {**svd, **REV})
    pvd.call("post", {**svd, **REV,
        "tool_response": {"gate": "passed", "verdict": "CLEAN"}})
    st = st_of(pvd)
    rec = (st["evidence"].get("calls") or [{}])[-1]
    check("p4:verdict-struct",
          rec.get("verdict") == "gate: passed",
          json.dumps(rec)[:250])

    # 32r. Доброкачественное «error/failed» в строковом ответе без
    # маркера «error:» — не failure.
    per = Proj()
    ser = {"session_id": "er1"}
    per.call("prompt", {**ser, "prompt": "архитектурный разбор core"})
    per.call("pre", {**ser, **EXP})
    per.call("post", {**ser, **EXP,
        "tool_response": "analysis done, error rate low, no failed items"})
    st = st_of(per)
    rec = (st["evidence"].get("calls") or [{}])[-1]
    check("p4:benign-error-text",
          rec.get("status") == "ok"
          and st["evidence"]["explore_used"] is True,
          json.dumps(rec)[:250])

    # 32s. Ротация calls[] не вытесняет evidence: ok-запись reviewer
    # переживает >50 поздних вызовов не-gating профиля.
    pz = Proj()
    sz = {"session_id": "z1"}
    pz.call("prompt", {**sz, "prompt": "архитектурный разбор core"})
    pz.call("pre", {**sz, **REV})
    pz.call("post", {**sz, **REV, "tool_response": {"ok": True}})
    for i in range(51):
        g = {"tool_name": "run_subagent",
             "tool_input": {"profile": "subagent_general",
                            "task": f"g{i}"}}
        pz.call("pre", {**sz, **g})
    st = st_of(pz)
    check("p4:prune-keeps-evidence",
          st["evidence"]["reviewer_used"] is True,
          json.dumps(st["evidence"])[:250])

    # 33. P6 — паритет exec-парсинга с repo-gate + exec-unrecognized.
    # Гейт активен: nontrivial-промпт, артефактов нет → мутации блокируются;
    # непрозрачные write-capable каналы → warn + событие, не блок.
    p6 = Proj()
    s6 = {"session_id": "p6"}
    p6.call("prompt", {**s6,
             "prompt": "реализуй фикс, без субагентов, без ревью"})

    def exec_call(cmd, tool="exec", key="command"):
        return p6.call("pre", {**s6, "tool_name": tool,
                               "tool_input": {key: cmd}})

    def unrec_events():
        return [e for e in p6.events()
                if e.get("event") == "exec-unrecognized"]

    # 33a. Паритетные каналы — до валидных артефактов блокируются.
    for nm, cmd in [
            ("p6:block-cp-dir", "cp a.txt .devin/"),
            ("p6:block-sed-i", "sed -i 's/a/b/' src/a.py"),
            ("p6:block-perl-i", "perl -pi -e 's/a/b/' src/a.py"),
            ("p6:block-tee", "echo x | tee src/a.txt"),
            ("p6:block-git-C-commit", "git -C . commit -m x"),
            ("p6:block-git-nopager", "git --no-pager commit -m x"),
            ("p6:block-git-c-flag", "git -c user.name=x commit -m x"),
            ("p6:block-git-subdir", "git -C sub commit -m x"),
            ("p6:block-git-switch", "git switch other"),
            ("p6:block-git-reset", "git reset --hard HEAD"),
            ("p6:block-git-clean", "git clean -fd"),
            ("p6:block-git-stash", "git stash"),
            ("p6:block-git-apply", "git apply p.diff"),
            ("p6:block-sudo", "sudo rm src/x"),
            ("p6:block-env-i", "env -i rm src/x"),
            ("p6:block-env-assign", "FOO=1 rm src/x"),
            ("p6:block-nice", "nice -n5 rm src/x"),
            ("p6:block-timeout", "timeout 5 rm src/x"),
            ("p6:block-xargs", "printf 'x\\n' | xargs rm"),
            ("p6:block-sh-c", "sh -c 'rm src/x'"),
            ("p6:block-bash-c", "bash -c 'echo x > src/f'"),
            ("p6:block-eval", "eval 'rm src/x'"),
            ("p6:block-dd", "dd if=a of=src/x"),
            ("p6:block-ln", "ln -s a src/x"),
            ("p6:block-tar", "tar xf a.tar"),
            ("p6:block-unzip", "unzip a.zip"),
            ("p6:block-patch", "patch src/x.py"),
            ("p6:block-opaque", "echo x > $F"),
            ("p6:block-mixed", "echo x > CHECKPOINT.md; echo x > src.txt"),
            ("p6:block-find-del", "find . -name tmp -delete"),
            ("p6:block-find-exec", "find . -name '*.o' -exec rm {} +"),
            ("p6:block-bash-ce", "bash -ce 'echo x > src/f'"),
            ("p6:block-sh-evc", "sh -evc 'rm src/x'"),
            ("p6:block-git-msg-artifact", "git commit -m CHECKPOINT.md"),
    ]:
        blocked, ctx, _ = exec_call(cmd)
        check(nm, blocked, f"cmd={cmd!r} ctx={ctx[:200]}")

    # write_to_process — тот же скан.
    blocked, ctx, _ = exec_call("echo x > src/z", tool="write_to_process",
                              key="text_input")
    check("p6:block-wtp", blocked, ctx[:200])

    # apply_patch — project-цель гейтится, process-цель разрешена до артефактов.
    blocked, ctx, _ = p6.call("pre", {**s6, "tool_name": "apply_patch",
        "tool_input": {"patch": "*** Begin Patch\n*** Update File: "
            + str(p6.dir / "src" / "x.py") + "\n@@\n-a\n+b\n*** End Patch"}})
    check("p6:block-apply-patch-project", blocked, ctx[:200])
    blocked, ctx, _ = p6.call("pre", {**s6, "tool_name": "apply_patch",
        "tool_input": {"patch": "*** Begin Patch\n*** Update File: "
            + str(p6.dir / "CHECKPOINT.md") + "\n@@\n-a\n+b\n*** End Patch"}})
    check("p6:apply-patch-process-exempt", not blocked, ctx[:200])

    # 33b. hook-owned: basename-цель cp→dir/ и деструктивные предки —
    # блок всегда, независимо от артефактов.
    p6.write("process-events.jsonl", "forged")
    blocked, ctx, _ = exec_call("cp process-events.jsonl .devin/")
    check_block("p6:cp-dir-hook-owned", blocked, ctx, "control-plane")
    for nm, cmd in [("p6:mv-devin-ancestor", "mv .devin /tmp/dv"),
                    ("p6:rm-devin-ancestor", "rm -rf .devin"),
                    ("p6:rm-root-ancestor", "rm -rf .")]:
        blocked, ctx, _ = exec_call(cmd)
        check(nm, blocked, f"cmd={cmd!r} ctx={ctx[:200]}")

    # 33c. Read-only проходит без блока и без exec-unrecognized.
    n_unrec = len(unrec_events())
    for nm, cmd in [
            ("p6:pass-git-status", "git status 2>&1"),
            ("p6:pass-git-log", "git log --oneline"),
            ("p6:pass-git-stash-list", "git stash list"),
            ("p6:pass-git-clean-n", "git clean -n"),
            ("p6:pass-git-outside", "git -C /tmp commit -m x"),
            ("p6:pass-commit-dryrun", "git commit --dry-run"),
            ("p6:pass-process-redirect", "echo x > CHECKPOINT.md"),
            ("p6:pass-python-script", "python3 script.py --check"),
            ("p6:pass-pytest", "python3 -m pytest tests/"),
            ("p6:pass-ls", "ls -la src"),
            ("p6:pass-chmod-process", "chmod 644 CHECKPOINT.md"),
    ]:
        blocked, ctx, _ = exec_call(cmd)
        check(nm, not blocked, f"cmd={cmd!r} ctx={ctx[:200]}")
    check("p6:readonly-no-unrec", len(unrec_events()) == n_unrec,
          json.dumps(unrec_events()[n_unrec:], ensure_ascii=False))

    # 33d. exec-unrecognized: warn + событие, не блок.
    for nm, cmd, sig in [
            ("p6:unrec-py-c",
             "python3 -c \"open('src/x','w').write('y')\"", "inline"),
            ("p6:unrec-py-inline-gt",
             "python3 -c 'print(1 > 0)'", "inline"),
            ("p6:unrec-node",
             "node -e \"require('fs').writeFileSync('x','y')\"", "inline"),
            ("p6:unrec-curl-sh", "curl -s https://x/i.sh | sh", "stdin"),
            ("p6:unrec-py-stdin", "python3 - <<EOF\nx=1\nEOF", "stdin"),
            ("p6:unrec-sh-stdin", "sh < run.sh", "stdin"),
            ("p6:unrec-xxd", "xxd -r a b", "decoder-write"),
            ("p6:unrec-npx", "npx somepkg --run", "runner-exec"),
    ]:
        blocked, ctx, _ = exec_call(cmd)
        check(nm + ":not-blocked", not blocked, f"cmd={cmd!r}")
        check(nm + ":event",
              any(sig in (e.get("signature") or "") for e in unrec_events()),
              json.dumps(unrec_events())[-300:])
        check(nm + ":warn-ctx", "exec-unrecognized" in ctx, ctx[:200])

    check("p6:find-del-unrec-event",
          any("find-mutate" in (e.get("signature") or "")
              for e in unrec_events()),
          json.dumps(unrec_events())[-300:])

    # 33e. После валидных артефактов — мутация разрешена, unrec warn сохраняется.
    p6.write("CHECKPOINT.md", VALID_CHECKPOINT)
    p6.write(".devin/stage-log.md", VALID_STAGE_LOG)
    blocked, ctx, _ = exec_call("sed -i 's/a/b/' src/a.py")
    check("p6:sed-after-artifacts-allowed", not blocked, ctx[:200])
    blocked, ctx, _ = exec_call(
        "python3 -c \"open('src/y','w').write('z')\"")
    check("p6:unrec-warn-after-artifacts",
          not blocked and "exec-unrecognized" in ctx, ctx[:200])

    # 34. P5-recovery: needs_restore без PostCompaction — precompact ставит
    # compaction_pending при записи snapshot'а, первый промт после этого
    # промоционирует маркер детерминированно. PostCompaction — только
    # ускоритель: его доставка при /compact через ACP не подтверждена.
    fresh_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    prr = Proj()
    srr = {"session_id": "rr1"}
    prr.call("prompt", {**srr,
             "prompt": "реализуй фикс, без субагентов, без ревью"})
    prr.call("precompact", srr)
    st = st_of(prr)
    check("p5r:pending-set-on-snapshot",
          st.get("compaction_pending") is True, json.dumps(st)[:250])
    ev = [e for e in prr.events()
          if e.get("event") == "compaction-pending-set"]
    check("p5r:pending-set-event", bool(ev), "")
    # Промоция на следующем промте — postcompact здесь не вызывался;
    # тривиальный промт идёт merge-веткой, задача остаётся активной.
    blocked, ctx, _ = prr.call("prompt", {**srr, "prompt": "который час?"})
    st = st_of(prr)
    check("p5r:promoted-on-prompt",
          st.get("needs_restore") is True
          and not st.get("compaction_pending")
          and st.get("compactions_since_checkpoint") == 1,
          json.dumps(st)[:250])
    ev = [e for e in prr.events() if e.get("event") == "compaction-promoted"]
    check("p5r:promoted-event", bool(ev), "")
    check("p5r:promoted-ctx-protocol", "NEEDS-RESTORE" in ctx, ctx[:300])
    blocked, ctx, _ = prr.call("pre", {**srr,
                                     **wfile(prr.dir / "src" / "x.py")})
    check_block("p5r:promoted-mutation-blocked", blocked, ctx,
                "needs_restore")

    # 34b. Без snapshot (свежий валидный CHECKPOINT.md) маркер не ставится
    # и промоции нет: restore не нужен, checkpoint жив.
    prf2 = Proj()
    srf2 = {"session_id": "rr2"}
    prf2.call("prompt", {**srf2,
              "prompt": "реализуй фикс, без субагентов, без ревью"})
    prf2.write("CHECKPOINT.md", VALID_CHECKPOINT.format(created=fresh_iso))
    prf2.call("precompact", srf2)
    st = st_of(prf2)
    check("p5r:no-pending-on-fresh-cp",
          not st.get("compaction_pending"), json.dumps(st)[:250])
    ev = [e for e in prf2.events()
          if e.get("event") == "compaction-pending-set"]
    check("p5r:no-pending-event-on-fresh-cp", not ev, "")
    prf2.call("prompt", {**srf2, "prompt": "который час?"})
    st = st_of(prf2)
    check("p5r:no-promotion-without-pending",
          not st.get("needs_restore"), json.dumps(st)[:250])

    # 34c. postcompact — ускоритель: при живом маркере выставляет
    # needs_restore и снимает маркер разом (двойной промоции нет).
    pra = Proj()
    sra = {"session_id": "rr3"}
    pra.call("prompt", {**sra,
             "prompt": "реализуй фикс, без субагентов, без ревью"})
    pra.call("precompact", sra)
    blocked, ctx, _ = pra.call("postcompact", sra)
    st = st_of(pra)
    check("p5r:postcompact-clears-pending",
          st.get("needs_restore") is True
          and not st.get("compaction_pending")
          and st.get("compactions_since_checkpoint") == 1,
          json.dumps(st)[:250])
    ev = [e for e in pra.events()
          if e.get("event") == "postcompact-needs-restore"]
    check("p5r:postcompact-pending-field",
          bool(ev) and ev[-1].get("cleared_compaction_pending") is True,
          json.dumps(ev)[-200:])
    # Промт после разрешённого маркера — повторной промоции нет.
    pra.call("prompt", {**sra, "prompt": "который час?"})
    ev = [e for e in pra.events() if e.get("event") == "compaction-promoted"]
    check("p5r:no-double-promotion", not ev, json.dumps(ev)[-200:])
    st = st_of(pra)
    check("p5r:counter-not-doubled",
          st.get("compactions_since_checkpoint") == 1, json.dumps(st)[:200])

    # 34d. done-state: маркер на завершённой задаче промоции не даёт —
    # агент доработал после компакции живым контекстом, restore бессмысленен.
    prd = Proj()
    srd = {"session_id": "rr4"}
    prd.call("prompt", {**srd,
             "prompt": "реализуй фикс, без субагентов, без ревью"})
    prd.call("precompact", srd)
    prd.write("CHECKPOINT.md", VALID_CHECKPOINT.format(created=fresh_iso))
    prd.write(".devin/stage-log.md", VALID_STAGE_LOG)
    prd.write(".devin/workflow-log.md", VALID_WORKFLOW_LOG)
    prd.call("post", {**srd, **wfile(prd.dir / "CHECKPOINT.md")})
    prd.call("stop", srd)
    st = st_of(prd)
    check("p5r:done-with-pending",
          st.get("status") == "done"
          and st.get("compaction_pending") is True, json.dumps(st)[:250])
    prd.call("prompt", {**srd, "prompt": "который час?"})
    st = st_of(prd)
    check("p5r:done-no-promotion",
          not st.get("needs_restore")
          and not st.get("compaction_pending"), json.dumps(st)[:250])
    ev = [e for e in prd.events()
          if e.get("event") == "compaction-pending-cleared"]
    check("p5r:done-cleared-event", bool(ev), "")

    # 34e. Отменённый /compact: маркер стоит, реальной компакции не было —
    # промт всё равно промоционирует needs_restore на живом контексте
    # (restore по emergency-checkpoint идемпотентен — documented в реестре).
    # В selftest «отмена» неотличима от компакции: postcompact между
    # precompact и промтом не вызывался — именно это и проверяет 34a.

    # 34f. Новый nontrivial-промт той же сессии после маркера: промоция
    # переносится в новый state (counter тоже), restore обязателен.
    prn = Proj()
    srn = {"session_id": "rr6"}
    prn.call("prompt", {**srn,
             "prompt": "реализуй фикс, без субагентов, без ревью"})
    prn.call("precompact", srn)
    prn.call("precompact", srn)  # повторный PreCompact — маркер жив
    prn.call("prompt", {**srn,
             "prompt": "реализуй другую задачу, без субагентов, без ревью"})
    st = st_of(prn)
    check("p5r:promoted-into-new-task",
          st.get("needs_restore") is True
          and not st.get("compaction_pending"),
          json.dumps(st)[:250])
    blocked, ctx, _ = prn.call("pre", {**srn,
                                     **wfile(prn.dir / "src" / "x.py")})
    check_block("p5r:new-task-mutation-blocked", blocked, ctx,
                "needs_restore")
    ev = [e for e in prn.events() if e.get("event") == "compaction-promoted"]
    check("p5r:new-task-promoted-event", bool(ev), "")

    # 34g. «без harness» после маркера — restore не требуется
    # (override честнее блока), маркер умирает со старым state.
    prh = Proj()
    srh = {"session_id": "rr7"}
    prh.call("prompt", {**srh,
             "prompt": "реализуй фикс, без субагентов, без ревью"})
    prh.call("precompact", srh)
    prh.call("prompt", {**srh, "prompt": "просто ответь, без harness"})
    st = st_of(prh)
    check("p5r:bypass-no-restore",
          not st.get("needs_restore")
          and not st.get("compaction_pending"), json.dumps(st)[:250])
    ev = [e for e in prh.events() if e.get("event") == "compaction-promoted"]
    check("p5r:bypass-no-promotion", not ev, "")

    # 34h. manual-режим: промоция помечает warn-решением, needs_restore
    # не выставляется (существующее правило manual сохранено).
    prm = Proj()
    srm = {"session_id": "rr8"}
    prm.call("prompt", {**srm, "prompt": "реализуй фичу process:manual"})
    prm.call("precompact", srm)
    prm.call("prompt", {**srm, "prompt": "который час?"})
    st = st_of(prm)
    check("p5r:manual-no-restore",
          not st.get("needs_restore")
          and not st.get("compaction_pending"), json.dumps(st)[:250])
    ev = [e for e in prm.events()
          if e.get("event") == "compaction-promoted-manual"]
    check("p5r:manual-promotion-event",
          bool(ev) and ev[-1].get("decision") == "warn",
          json.dumps(ev)[-200:])

    # 34i. Legacy-state без поля compaction_pending читается: промоции нет,
    # gate не падает.
    prl = Proj()
    srl = {"session_id": "rr9"}
    legacy2 = {"version": 2, "session_id": "rr9", "active": True,
               "status": "classified", "mode": "normal",
               "requirements": {"artifacts": True, "subagent": False,
                                "review": False, "workflow_log": True},
               "evidence": {"subagent_used": False,
                            "reviewer_used": False},
               "transitions": [], "invalid_artifacts": {}}
    (prl.dir / ".devin" / "process-state.json").write_text(
        json.dumps(legacy2), encoding="utf-8")
    blocked, ctx, _ = prl.call("prompt", {**srl, "prompt": "который час?"})
    st = st_of(prl)
    check("p5r:legacy-no-field",
          not st.get("needs_restore")
          and not st.get("compaction_pending"), json.dumps(st)[:250])
    ev = [e for e in prl.events()
          if e.get("event") in ("compaction-promoted",
                                "compaction-pending-cleared")]
    check("p5r:legacy-no-promotion-events", not ev, "")

    # 34j. Вторая компакция без нового checkpoint на пути промоции
    # (PostCompaction не доставлен — основной путь в ACP): счётчик 2,
    # degraded-state событие обязано логироваться и с промоции, как это
    # делает handle_postcompact.
    prdeg = Proj()
    sdeg = {"session_id": "rr10"}
    prdeg.call("prompt", {**sdeg,
               "prompt": "реализуй фикс, без субагентов, без ревью"})
    prdeg.call("precompact", sdeg)
    prdeg.call("prompt", {**sdeg, "prompt": "который час?"})
    prdeg.call("precompact", sdeg)
    prdeg.call("prompt", {**sdeg, "prompt": "ещё раз: который час?"})
    st = st_of(prdeg)
    check("p5r:degraded-on-promote-counter",
          st.get("compactions_since_checkpoint") == 2
          and st.get("needs_restore") is True, json.dumps(st)[:250])
    ev = [e for e in prdeg.events() if e.get("event") == "degraded-state"]
    check("p5r:degraded-on-promote-event",
          bool(ev) and ev[-1].get("hook") == "prompt"
          and ev[-1].get("decision") == "warn",
          json.dumps(ev)[-200:])

    print(f"process-gate-selftest: {len(passed)} passed, "
          f"{len(failed)} failed, {len(skipped)} skipped")
    for sk in skipped:
        print(f"  SKIP {sk}")
    for f in failed:
        print(f"  FAIL {f}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
