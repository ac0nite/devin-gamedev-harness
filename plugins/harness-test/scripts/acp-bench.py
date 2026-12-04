#!/usr/bin/env python3
"""Контрольный прогон harness-bench v2 через `devin acp` (JSON-RPC по stdio).

Фолбэк для `devin -p` из skills/harness-test/SKILL.md: нужен, когда CLI
отвечает «Not logged in» на валидном аккаунте (креды `windsurf_session`,
выданные desktop-handoff, CLI не считает Devin deployment). ACP принимает
тот же ключ через authenticate `_meta.api_key` — так Desktop хостит сессии.

Один запуск = один процесс `devin acp` и одна сессия: initialize →
authenticate → session/new → session/set_mode smart → session/prompt →
session/delete. Метрики — `_cognition.ai/agent_stopped.stats`,
`result.usage` и первый `usage_update` (`cognition.ai/inputTokens` лежит
в `_meta`, не в `usage`); события — в <out-dir>/events-<label>.jsonl,
строка метрик дописывается в <out-dir>/runs.jsonl.

Запускать из корня проекта (там, где `.devin/`):
    python3 acp-bench.py [label] [--profile <имя>] [--out <dir>]
    python3 acp-bench.py --apply-profile <имя>   # только сменить профиль
"""

import argparse
import json
import os
import queue
import re
import shutil
import stat
import subprocess
import sys
import threading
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
    "/Applications/Devin.app/Contents/Resources/app/extensions/windsurf/devin/bin/devin",
    os.path.expanduser("~/.local/bin/devin"),
    "/usr/local/bin/devin",
    shutil.which("devin"),
]
CREDS = os.path.expanduser("~/.local/share/devin/credentials.toml")
SCRATCH_NAME = ".harness-test-scratch"
RIDER_URL = "http://127.0.0.1:64482/stream"

PROFILES = {
    "P-default": ["unity-baseline", "unity-mcp"],
    "P-terse": ["unity-baseline", "unity-mcp", "style-terse"],
    "P-rider": ["unity-baseline", "unity-mcp", "ide-rider"],
    # P-full — все plugins + libraries из catalog.json (как в
    # audit.py budget); список собирается в apply_profile, None — метка.
    "P-full": None,
    "P-zoo": [
        "unity-baseline", "unity-mcp", "unity-knowledge", "unity-workflow",
        "game-patterns", "process-story", "process-verify", "harness-guide",
        "lib-input-system",
    ],
}
RIDER_PROFILES = {"P-rider", "P-full"}
RIDER_RULE = "mcp__rider__*"


def find_devin():
    seen = set()
    for c in DEVIN_CANDIDATES:
        if not c or c in seen or not os.path.exists(c):
            continue
        seen.add(c)
        try:
            r = subprocess.run([c, "--version"], capture_output=True,
                               text=True, timeout=10)
        except (OSError, subprocess.TimeoutExpired):
            continue
        if r.returncode == 0:
            return c
    return None


def api_key(path=CREDS):
    try:
        if os.name == "posix" and os.stat(path).st_mode & 0o077:
            raise RuntimeError("credentials.toml доступен не только владельцу")
        with open(path) as f:
            text = f.read()
    except OSError:
        raise RuntimeError("credentials.toml Devin недоступен")
    for key in ("windsurf_api_key", "api_key"):
        m = re.search(key + r'\s*=\s*"((?:[^"\\]|\\.)*)"', text)
        if not m:
            m = re.search(key + r"\s*=\s*'([^']*)'", text)
        if m:
            return m.group(1)
    raise RuntimeError("API-ключ не найден в credentials.toml")


def _plugins_root(cfg):
    for e in cfg.get("requiredPlugins", []):
        p = str(e.get("path", "")).replace("\\", "/")
        if "/plugins/" in p:
            return p[:p.index("/plugins/")] + "/plugins"
    raise RuntimeError(
        "в .devin/config.json нет local-путей plugins/ — "
        "сделай Apply в Unity Editor (меню Devin →)")


def apply_profile(cwd, profile):
    cfg_path = os.path.join(cwd, ".devin", "config.json")
    mcp_path = os.path.join(cwd, ".devin", "mcp_config.local.json")
    with open(cfg_path) as f:
        cfg = json.load(f)
    root = _plugins_root(cfg)
    plugins = PROFILES[profile]
    if plugins is None:
        cat_path = os.path.join(os.path.dirname(root), "catalog.json")
        with open(cat_path) as f:
            cat = json.load(f)
        entries = cat.get("plugins", []) + cat.get("libraries", [])
        plugins = list(dict.fromkeys(
            os.path.basename(e.get("pluginPath", ""))
            for e in entries if e.get("pluginPath")))
    missing = [p for p in plugins
               if not os.path.isdir(os.path.join(root, p))]
    if missing:
        raise RuntimeError(
            "в plugins/ нет каталогов профиля: " + ", ".join(missing))
    cfg["requiredPlugins"] = [
        {"source": "local", "path": os.path.join(root, p)}
        for p in plugins
    ]
    perms = cfg.setdefault("permissions", {})
    allow = perms.get("allow", [])
    deny = perms.get("deny", [])
    if profile in RIDER_PROFILES:
        if RIDER_RULE not in allow:
            allow.append(RIDER_RULE)
        deny = [d for d in deny if d != RIDER_RULE]
    else:
        if RIDER_RULE not in deny:
            deny.append(RIDER_RULE)
        allow = [a for a in allow if a != RIDER_RULE]
    perms["allow"] = allow
    perms["deny"] = deny
    with open(cfg_path, "w") as f:
        json.dump(cfg, f, indent=1, ensure_ascii=False)

    mcp = {}
    if os.path.exists(mcp_path):
        with open(mcp_path) as f:
            mcp = json.load(f)
    servers = mcp.setdefault("mcpServers", {})
    if profile in RIDER_PROFILES:
        servers["rider"] = servers.get("rider") or {
            "url": RIDER_URL, "transport": "http"}
    else:
        servers.pop("rider", None)
    with open(mcp_path, "w") as f:
        json.dump(mcp, f, indent=1, ensure_ascii=False)
    print(f"profile {profile}: {len(plugins)} plugins, "
          f"rider={'on' if profile in RIDER_PROFILES else 'off'}")


class Acp:
    """Минимальный ACP-клиент: JSON-RPC по stdio, не-JSON строки пропускает."""

    def __init__(self, devin, cwd, auto_approve=False):
        self.p = subprocess.Popen(
            [devin, "acp"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, text=True, cwd=cwd)
        self.auto_approve = auto_approve
        self.next_id = 0
        self.events = []
        self.lines = queue.Queue()
        self.reader = threading.Thread(target=self._read_stdout, daemon=True)
        self.reader.start()

    def send(self, method, params):
        self.next_id += 1
        self.p.stdin.write(json.dumps(
            {"jsonrpc": "2.0", "id": self.next_id,
             "method": method, "params": params}) + "\n")
        self.p.stdin.flush()
        return self.next_id

    def _read_stdout(self):
        try:
            for line in self.p.stdout:
                self.lines.put(line)
        except (OSError, ValueError):
            pass

    def read_json(self, timeout):
        deadline = time.time() + timeout
        while True:
            rem = deadline - time.time()
            if rem <= 0:
                return None
            try:
                line = self.lines.get(timeout=min(0.5, rem))
            except queue.Empty:
                continue
            line = line.strip()
            if not line:
                continue
            try:
                return json.loads(line)
            except json.JSONDecodeError:
                continue

    def answer_permission(self, request):
        # По умолчанию запросы отклоняются: автоодобрение подменяло бы
        # проверку smart-режима и скрыло бы нарушение запретов промпта.
        # allow_once — только при auto_approve=True (флаг --auto-approve).
        options = request.get("params", {}).get("options", [])

        def find_option(kind):
            for option in options:
                if option.get("kind") == kind:
                    return option.get("optionId")
            for option in options:
                if "kind" not in option and option.get("optionId") == kind:
                    return option.get("optionId")
            return None

        if self.auto_approve:
            option = find_option("allow_once")
            if option is None:
                option = find_option("reject_once")
                if option is not None:
                    self.auto_reject_fallbacks = getattr(
                        self, "auto_reject_fallbacks", 0) + 1
                    print("WARN: auto-approve не нашёл allow_once; "
                          "запрос будет отклонён reject_once",
                          file=sys.stderr)
        else:
            option = find_option("reject_once")
        if option is not None:
            outcome = {"outcome": "selected", "optionId": option}
        else:
            # Подходящей опции нет (например, только allow_always/
            # reject_always): отменяем запрос — молчание вешало бы
            # session/prompt до таймаута.
            outcome = {"outcome": "cancelled"}
        self.p.stdin.write(json.dumps({
            "jsonrpc": "2.0",
            "id": request.get("id"),
            "result": {"outcome": outcome},
        }) + "\n")
        self.p.stdin.flush()
        return True

    def wait_for(self, msg_id, timeout=120):
        deadline = time.time() + timeout
        while time.time() < deadline:
            m = self.read_json(deadline - time.time())
            if m is None:
                return None
            self.events.append(m)
            if m.get("method") == "session/request_permission":
                self.permission_requests = getattr(
                    self, "permission_requests", 0) + 1
                if self.answer_permission(m):
                    self.permission_answers = getattr(
                        self, "permission_answers", 0) + 1
            if m.get("id") == msg_id and m.get("method") is None:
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


def current_mode(acp):
    mode = None
    for e in acp.events:
        upd = e.get("params", {}).get("update", {})
        if upd.get("sessionUpdate") == "current_mode_update":
            mode = upd.get("currentModeId", mode)
    return mode


def model_of(session_result):
    for opt in session_result.get("configOptions", []):
        if opt.get("category") == "model" or opt.get("id") == "model":
            cur = opt.get("currentValue")
            for o in opt.get("options", []):
                if o.get("value") == cur:
                    return o.get("name") or cur
            return cur
    return None


def remove_scratch(cwd):
    scratch = os.path.join(cwd, SCRATCH_NAME)
    real_cwd = os.path.realpath(cwd)
    real_scratch = os.path.realpath(scratch)
    try:
        inside = os.path.commonpath([real_cwd, real_scratch]) == real_cwd
    except ValueError:
        inside = False
    if (os.path.basename(real_scratch) != SCRATCH_NAME or not inside
            or os.path.islink(scratch) or not os.path.isdir(scratch)):
        return False
    try:
        st = os.lstat(scratch)
        if (not stat.S_ISDIR(st.st_mode) or stat.S_ISLNK(st.st_mode)
                or os.path.realpath(scratch) != real_scratch):
            return False
        shutil.rmtree(scratch)
    except OSError:
        return False
    return True


def parse_args():
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("label", nargs="?", default="no-label")
    parser.add_argument("--out", default=os.path.join(os.getcwd(), "Logs"))
    parser.add_argument("--profile", choices=sorted(PROFILES))
    parser.add_argument("--apply-profile", choices=sorted(PROFILES))
    parser.add_argument("--auto-approve", action="store_true",
                        help="auto-answer allow_once to permission requests "
                             "(default: reject_once)")
    parser.add_argument("--prompt-file",
                        help="файл с текстом промпта вместо встроенного "
                             "BENCH_PROMPT (поведенческие бенчи, например "
                             "cli-shortlist)")
    parser.add_argument("--timeout", type=float, default=600,
                        help="таймаут session/prompt в секундах "
                             "(default: 600)")
    parser.add_argument("--no-scratch", action="store_true",
                        help="не создавать/удалять .harness-test-scratch "
                             "(внешние задачи с собственной областью правок)")
    return parser.parse_args()


def main():
    args = parse_args()
    label = args.label
    out_dir = args.out
    profile = args.profile
    apply_only = args.apply_profile

    cwd = os.getcwd()
    if apply_only:
        apply_profile(cwd, apply_only)
        sys.exit(0)

    prompt_text = BENCH_PROMPT
    if args.prompt_file:
        if not os.path.isfile(args.prompt_file):
            print(f"--prompt-file не найден: {args.prompt_file}",
                  file=sys.stderr)
            sys.exit(2)
        with open(args.prompt_file, encoding="utf8") as pf:
            prompt_text = pf.read()
        if not prompt_text.strip():
            print(f"--prompt-file пуст: {args.prompt_file}", file=sys.stderr)
            sys.exit(2)

    devin = find_devin()
    if not devin:
        print("devin CLI не найден", file=sys.stderr)
        sys.exit(1)

    if profile:
        apply_profile(cwd, profile)
    metrics = {"label": label}
    if profile:
        metrics["profile"] = profile

    scratch = os.path.join(cwd, SCRATCH_NAME)
    scratch_created = not args.no_scratch
    if scratch_created:
        os.makedirs(scratch, exist_ok=True)
    os.makedirs(out_dir, exist_ok=True)

    acp = Acp(devin, cwd, auto_approve=args.auto_approve)
    sid = None
    try:
        call(acp, "initialize", {
            "protocolVersion": 1, "clientCapabilities": {},
            "clientInfo": {"name": "harness-bench", "version": "0"}},
            step="initialize")
        call(acp, "authenticate", {
            "methodId": "devin-browser",
            "_meta": {"api_key": api_key()}}, step="authenticate")
        # mcpServers — обязательное поле протокола (пустой список = без
        # доп. серверов сессии); серверы проекта грузятся из
        # .devin/mcp_config.local.json в cwd — проверено: mcp__rider__*
        # вызовы доходят до IDE.
        s = call(acp, "session/new", {"cwd": cwd, "mcpServers": []},
                 timeout=90, step="session/new")
        sid = s["sessionId"]
        metrics["session_id"] = sid
        metrics["model"] = model_of(s)

        modes = s.get("modes", {})
        avail = {m.get("id") for m in modes.get("availableModes", [])}
        if "smart" in avail:
            try:
                call(acp, "session/set_mode",
                     {"sessionId": sid, "modeId": "smart"}, timeout=30)
            except RuntimeError as e:
                metrics["mode_error"] = str(e)
        actual = current_mode(acp) or modes.get("currentModeId")
        metrics["permission_mode"] = actual or "n/a"
        if actual != "smart":
            metrics["mode_note"] = (
                f"режим {actual or 'unknown'} — MCP-инструменты могли "
                "быть заблокированы, A/B-дельта искажена")

        if args.prompt_file:
            metrics["prompt_file"] = args.prompt_file
        metrics["prompt_timeout_s"] = args.timeout
        start = time.time()
        res = call(acp, "session/prompt", {
            "sessionId": sid,
            "prompt": [{"type": "text", "text": prompt_text}]},
            timeout=args.timeout, step="session/prompt")
        metrics["wall_s"] = int(time.time() - start)
        metrics["stop_reason"] = res.get("stopReason")
        metrics["last_req_input"] = res.get("usage", {}).get("inputTokens")

        for e in acp.events:
            upd = e.get("params", {}).get("update", {})
            if ("first_req_input" not in metrics
                    and e.get("method") == "session/update"
                    and upd.get("sessionUpdate") == "usage_update"):
                tok = upd.get("_meta", {}).get("cognition.ai/inputTokens")
                if tok is not None:
                    metrics["first_req_input"] = tok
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
                metrics["session_deleted"] = True
            except Exception:
                metrics["session_deleted"] = False
        acp.kill()

    metrics["permission_requests"] = getattr(acp, "permission_requests", 0)
    metrics["permission_answers"] = getattr(acp, "permission_answers", 0)
    metrics["auto_reject_fallbacks"] = getattr(acp, "auto_reject_fallbacks", 0)

    try:
        git_new = subprocess.run(
            ["git", "status", "--porcelain"], cwd=cwd,
            capture_output=True, text=True, timeout=20).stdout
        metrics["git_status_tail"] = [
            l for l in git_new.splitlines()
            if SCRATCH_NAME not in l and ".devin/" not in l]
    except Exception:
        pass

    metrics["scratch_removed"] = (
        remove_scratch(cwd) if scratch_created else None)

    with open(os.path.join(out_dir, f"events-{label}.jsonl"), "w") as f:
        for e in acp.events:
            f.write(json.dumps(e, ensure_ascii=False) + "\n")
    with open(os.path.join(out_dir, "runs.jsonl"), "a") as f:
        f.write(json.dumps(metrics, ensure_ascii=False) + "\n")

    print(json.dumps(metrics, ensure_ascii=False, indent=1))
    print(f"\n## harness-test — {label}\n")
    inp = metrics.get("cum_input_tokens", "n/a")
    outp = metrics.get("cum_output_tokens", "n/a")
    total = (inp + outp) if isinstance(inp, (int, float)) and isinstance(
        outp, (int, float)) else "n/a"
    if metrics.get("scratch_removed") is None:
        scratch_msg = "scratch не создавался"
    else:
        scratch_msg = ("scratch удалён" if metrics.get("scratch_removed")
                       else "scratch НЕ удалён")
    sess_msg = (f"сессия {sid} удалена" if metrics.get("session_deleted")
                else "сессия НЕ удалена")
    for k, v in [
        ("Задача", "harness-bench v2 (фиксированная)"),
        ("Permission mode", metrics.get("permission_mode", "n/a")),
        ("Модель", metrics.get("model_label") or metrics.get("model") or "n/a"),
        ("Токены", f"in {inp} / out {outp} / total {total}"),
        ("ctx последнего запроса", metrics.get("last_req_input", "n/a")),
        ("ctx первого запроса", metrics.get("first_req_input", "n/a")),
        ("cached input", metrics.get("cum_cached_input_tokens", "n/a")),
        ("Время (wall)", f"{metrics.get('wall_s', 'n/a')}s"),
        ("Tool calls / files", f"{metrics.get('tool_calls', 'n/a')} / "
         f"{metrics.get('files_changed', 'n/a')}"),
        ("Permission requests", f"{metrics.get('permission_requests', 0)}"
         f" (answers {metrics.get('permission_answers', 0)},"
         f" auto-reject fallbacks {metrics.get('auto_reject_fallbacks', 0)})"),
        ("Очистка", f"{scratch_msg}, {sess_msg}"),
    ]:
        if metrics.get("error") and k == "Токены":
            v = f"FAIL: {metrics['error']}"
        print(f"| {k} | {v} |")
    if metrics.get("mode_note"):
        print("! " + metrics["mode_note"])
    sys.exit(1 if metrics.get("error") else 0)


if __name__ == "__main__":
    main()
