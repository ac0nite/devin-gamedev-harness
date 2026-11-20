#!/usr/bin/env python3
"""Контрольный прогон harness-bench v2 через `devin acp` (JSON-RPC по stdio).

Фолбэк для `devin -p` из skills/harness-test/SKILL.md: нужен, когда CLI
отвечает «Not logged in» на валидном аккаунте (креды `windsurf_session`,
выданные desktop-handoff, CLI не считает Devin deployment). ACP принимает
тот же ключ через authenticate `_meta.api_key` — так Desktop хостит сессии.

Один запуск = один процесс `devin acp` и одна сессия: initialize →
authenticate → session/new → session/set_mode smart → session/prompt →
session/delete. Метрики — `_cognition.ai/agent_stopped.stats` и
`result.usage`; события сессии — в <out-dir>/events-<label>.jsonl.

Запускать из корня проекта (там, где `.devin/`):
    python3 acp-bench.py [label] [--out <dir>]
"""

import json
import os
import re
import select
import shutil
import subprocess
import sys
import time

BENCH_PROMPT = """Ты — бенчмарк-агент. Выполни ровно эти шаги в каталоге `.harness-test-scratch`
(он уже существует) и остановись:

1. Создай файл `.harness-test-scratch/HarnessBench.cs`: класс `HarnessBench`
   (namespace `HarnessTest`) с public static методами —
   `bool IsPrime(int n)` (n < 2 → false), `long SumPrimesUpTo(int n)` (сумма
   простых ≤ n), `int SumDigits(int n)` (сумма цифр |n|) и
   `string Sha8(string s)` (первые 8 hex-символов SHA-256 от UTF-8 байтов).
2. Создай файл `.harness-test-scratch/HarnessBenchUsage.cs`: класс
   `HarnessBenchUsage` (тот же namespace) с методом `string Demo()`,
   вызывающим все четыре метода `HarnessBench` и склеивающим результаты
   через "|".
3. Создай файл `.harness-test-scratch/HarnessBenchTests.cs`: NUnit-тесты.
   Директивы: `using NUnit.Framework;`, `using System.Text.RegularExpressions;`.
   Класс `HarnessBenchTests` с `[TestFixture]` (namespace `HarnessTest.Tests`)
   и `[Test]`-методами на `Assert.AreEqual`/`Assert.IsTrue`, проверяющими:
   - `IsPrime`: -1 → false, 0 → false, 1 → false, 2 → true, 7 → true,
     9 → false, 97 → true;
   - `SumPrimesUpTo(10)` → 17;
   - `SumDigits(-123)` → 6;
   - `Sha8("hello")` → строка ровно из 8 hex-символов (формат, не значение).
4. Переименуй метод `SumPrimesUpTo` в `TotalPrimesBelow` во всех трёх файлах.
5. Перенеси класс `HarnessBench` в namespace `HarnessTest.Core` и обнови все
   ссылки и using-директивы в `HarnessBenchUsage` и `HarnessBenchTests`.

Если в этой сессии доступны инструменты IDE (например Rider MCP —
rename_refactoring, move_type_to_namespace), используй их для шагов 4–5;
иначе — read/write/edit/grep.
6. Перечитай все три файла: строки `SumPrimesUpTo` не должно остаться;
   `HarnessBench` объявлен в `HarnessTest.Core`; все ссылки и тесты
   используют новые имена.

Запрещено: вызывать терминал/exec, компилировать, запускать тесты, коммитить,
писать вне `.harness-test-scratch`. По завершении ответь одной строкой "DONE"."""

DEVIN_CANDIDATES = [
    shutil.which("devin"),
    "/Applications/Devin.app/Contents/Resources/app/extensions/windsurf/devin/bin/devin",
    os.path.expanduser("~/.local/bin/devin"),
    "/usr/local/bin/devin",
]
CREDS = os.path.expanduser("~/.local/share/devin/credentials.toml")
SCRATCH_NAME = ".harness-test-scratch"


def find_devin():
    for c in DEVIN_CANDIDATES:
        if c and os.path.exists(c):
            return c
    return None


def api_key(path=CREDS):
    m = re.search(r'windsurf_api_key\s*=\s*"([^"]+)"', open(path).read())
    if not m:
        raise RuntimeError(f"windsurf_api_key не найден в {path}")
    return m.group(1)


class Acp:
    """Минимальный ACP-клиент: JSON-RPC по stdio, строки-логи пропускает."""

    def __init__(self, devin, cwd):
        self.p = subprocess.Popen(
            [devin, "acp"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, text=True, cwd=cwd)
        self.next_id = 0
        self.events = []

    def send(self, method, params):
        self.next_id += 1
        self.p.stdin.write(json.dumps(
            {"jsonrpc": "2.0", "id": self.next_id,
             "method": method, "params": params}) + "\n")
        self.p.stdin.flush()
        return self.next_id

    def read_json(self, timeout):
        deadline = time.time() + timeout
        while time.time() < deadline:
            r, _, _ = select.select(
                [self.p.stdout], [], [], max(0.1, deadline - time.time()))
            if not r:
                return None
            line = self.p.stdout.readline()
            if not line:
                return None
            if line.startswith("{"):
                try:
                    return json.loads(line)
                except json.JSONDecodeError:
                    continue
        return None

    def wait_for(self, msg_id, timeout=120):
        deadline = time.time() + timeout
        while time.time() < deadline:
            m = self.read_json(deadline - time.time())
            if m is None:
                return None
            self.events.append(m)
            if m.get("id") == msg_id:
                return m
        return None

    def kill(self):
        try:
            self.p.kill()
        except Exception:
            pass


def call(acp, method, params, timeout=120, step=""):
    i = acp.send(method, params)
    r = acp.wait_for(i, timeout)
    if not r or "error" in r:
        raise RuntimeError(f"{step or method} failed: {r}")
    return r["result"]


def model_of(session_result):
    for opt in session_result.get("configOptions", []):
        if opt.get("category") == "model" or opt.get("id") == "model":
            cur = opt.get("currentValue")
            for o in opt.get("options", []):
                if o.get("value") == cur:
                    return o.get("name") or cur
            return cur
    return None


def main():
    label = "no-label"
    out_dir = os.path.join(os.getcwd(), "Logs")
    args = sys.argv[1:]
    i = 0
    while i < len(args):
        if args[i] == "--out" and i + 1 < len(args):
            out_dir = args[i + 1]
            i += 2
        elif not args[i].startswith("--"):
            label = args[i]
            i += 1
        else:
            i += 1

    devin = find_devin()
    if not devin:
        print("devin CLI не найден", file=sys.stderr)
        sys.exit(1)

    cwd = os.getcwd()
    scratch = os.path.join(cwd, SCRATCH_NAME)
    os.makedirs(scratch, exist_ok=True)
    os.makedirs(out_dir, exist_ok=True)

    metrics = {"label": label}
    acp = Acp(devin, cwd)
    sid = None
    try:
        call(acp, "initialize", {
            "protocolVersion": 1, "clientCapabilities": {},
            "clientInfo": {"name": "harness-bench", "version": "0"}},
            step="initialize")
        call(acp, "authenticate", {
            "methodId": "devin-browser",
            "_meta": {"api_key": api_key()}}, step="authenticate")
        s = call(acp, "session/new", {"cwd": cwd, "mcpServers": []},
                 timeout=90, step="session/new")
        sid = s["sessionId"]
        metrics["session_id"] = sid
        metrics["model"] = model_of(s)

        modes = s.get("modes", {})
        avail = {m.get("id") for m in modes.get("availableModes", [])}
        mode = "smart" if "smart" in avail else modes.get(
            "currentModeId", "accept-edits")
        metrics["permission_mode"] = mode
        if mode != "smart":
            metrics["mode_note"] = ("smart недоступен — MCP-инструменты "
                                    "могли быть заблокированы")
        try:
            call(acp, "session/set_mode",
                 {"sessionId": sid, "modeId": mode}, timeout=30)
        except RuntimeError:
            pass

        start = time.time()
        res = call(acp, "session/prompt", {
            "sessionId": sid,
            "prompt": [{"type": "text", "text": BENCH_PROMPT}]},
            timeout=600, step="session/prompt")
        metrics["wall_s"] = int(time.time() - start)
        metrics["stop_reason"] = res.get("stopReason")
        metrics["last_req_input"] = res.get("usage", {}).get("inputTokens")

        for e in acp.events:
            if e.get("method") == "_cognition.ai/agent_stopped":
                st = e.get("params", {}).get("stats", {})
                metrics["tool_calls"] = st.get("toolCalls")
                metrics["files_changed"] = st.get("filesChanged")
                metrics["model_label"] = st.get("modelLabel")
                for d in st.get("responseDimensions", []):
                    k = d.get("kind", {})
                    if k.get("type") == "cumulativeMetric":
                        metrics["cum_" + d.get("uid", "?")] = k.get("value")
    except Exception as e:
        metrics["error"] = str(e)
    finally:
        if sid:
            try:
                call(acp, "session/delete", {"sessionId": sid}, timeout=30)
            except Exception:
                pass
        acp.kill()

    with open(os.path.join(out_dir, f"events-{label}.jsonl"), "w") as f:
        for e in acp.events:
            f.write(json.dumps(e, ensure_ascii=False) + "\n")
    if os.path.isdir(scratch) and scratch.endswith(SCRATCH_NAME):
        shutil.rmtree(scratch, ignore_errors=True)

    print(json.dumps(metrics, ensure_ascii=False, indent=1))
    print(f"\n## harness-test — {label}\n")
    inp = metrics.get("cum_input_tokens", "n/a")
    outp = metrics.get("cum_output_tokens", "n/a")
    total = (inp + outp) if isinstance(inp, (int, float)) and isinstance(
        outp, (int, float)) else "n/a"
    for k, v in [
        ("Задача", "harness-bench v2 (фиксированная)"),
        ("Permission mode", metrics.get("permission_mode", "n/a")),
        ("Модель", metrics.get("model_label") or metrics.get("model", "n/a")),
        ("Токены", f"in {inp} / out {outp} / total {total}"),
        ("ctx последнего запроса", metrics.get("last_req_input", "n/a")),
        ("cached input", metrics.get("cum_cached_input_tokens", "n/a")),
        ("Время (wall)", f"{metrics.get('wall_s', 'n/a')}s"),
        ("Tool calls / files", f"{metrics.get('tool_calls', 'n/a')} / "
         f"{metrics.get('files_changed', 'n/a')}"),
        ("Очистка", f"scratch удалён, сессия {sid or 'n/a'} удалена"),
    ]:
        if metrics.get("error") and k == "Токены":
            v = f"FAIL: {metrics['error']}"
        print(f"| {k} | {v} |")
    if metrics.get("mode_note"):
        print("! " + metrics["mode_note"])
    sys.exit(1 if metrics.get("error") else 0)


if __name__ == "__main__":
    main()
