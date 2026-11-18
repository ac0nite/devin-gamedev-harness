#!/usr/bin/env bash
# process-verify: auto-format edited C# files with CSharpier.
# PostToolUse on edit/write for *.cs: formats the file in place.
# CSharpier is parser-based (no .sln/.csproj needed) and reads
# .editorconfig for indent settings. If dotnet/csharpier is missing,
# warns once per machine and does nothing.
# stdin: {"tool_name":..., "tool_input":{"file_path"|"path"}}

input="$(cat)"
if command -v python3 >/dev/null 2>&1; then
  path="$(printf '%s' "$input" | python3 -c 'import sys,json; d=json.load(sys.stdin).get("tool_input",{}); print(d.get("file_path") or d.get("path") or "")' 2>/dev/null)"
else
  path="$(printf '%s' "$input" | sed -n 's/.*"file_path"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' | head -1)"
fi
[ -z "$path" ] && exit 0

case "$path" in *.cs) ;; *) exit 0;; esac
# skip generated code and Unity churn dirs
printf '%s' "$path" | grep -qiE '/(library|temp|obj|usersettings|logs)(/|$)' && exit 0
case "$path" in *.g.cs|*.generated.cs|*/[Gg]enerated/*) exit 0;; esac

case "$path" in /*) ;; *) path="${DEVIN_PROJECT_DIR:-$(pwd)}/$path";; esac
[ -f "$path" ] || exit 0

# Rider MCP branch: when the project registers a `rider` server in
# .devin/mcp_config*.json and the endpoint answers, reformat through the
# IDE (its own cleanup scheme + .editorconfig) and surface lint
# diagnostics. Any failure (no server, dead endpoint, call error) falls
# through to the CSharpier path below. Budget: ~3s probe + ~20s calls,
# inside the 30s hook timeout.
if command -v python3 >/dev/null 2>&1; then
  projdir="${DEVIN_PROJECT_DIR:-$(pwd)}"
  rel="$path"; case "$rel" in "$projdir/"*) rel="${rel#"$projdir"/}";; esac
  rider_json="$(RIDER_PROJDIR="$projdir" RIDER_FILE="$rel" python3 - <<'RIDERPY' 2>/dev/null
import json, os, sys, urllib.request

projdir = os.environ["RIDER_PROJDIR"]
target = os.environ["RIDER_FILE"]

url = None
for name in ("mcp_config.local.json", "mcp_config.json"):
    try:
        cfg = json.load(open(os.path.join(projdir, ".devin", name)))
    except Exception:
        continue
    srv = (cfg.get("mcpServers") or {}).get("rider") or {}
    if srv.get("disabled"):
        continue
    if srv.get("url"):
        url = srv["url"]
        break
if not url:
    sys.exit(0)

def post(payload, session=None, timeout=10):
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json",
                 "Accept": "application/json, text/event-stream"})
    if session:
        req.add_header("mcp-session-id", session)
    resp = urllib.request.urlopen(req, timeout=timeout)
    sid = resp.headers.get("mcp-session-id", session)
    raw = resp.read().decode(errors="replace")
    for line in raw.splitlines():
        if line.startswith("data:"):
            return json.loads(line[5:].strip()), sid
    return (json.loads(raw) if raw.strip() else None), sid

def call(name, args, sid, req_id, timeout):
    res, _ = post({"jsonrpc": "2.0", "id": req_id, "method": "tools/call",
                   "params": {"name": name, "arguments": args}}, sid, timeout)
    return (res or {}).get("result") or {}

def text_of(result):
    return " ".join(c.get("text", "")
                    for c in result.get("content", [])
                    if c.get("type") == "text").strip()

try:
    _, sid = post({"jsonrpc": "2.0", "id": 0, "method": "initialize",
                   "params": {"protocolVersion": "2025-03-26",
                              "capabilities": {},
                              "clientInfo": {"name": "csharp-format",
                                             "version": "1"}}},
                  timeout=3)
    post({"jsonrpc": "2.0", "method": "notifications/initialized"}, sid, 3)
    fmt = call("reformat_file", {"files": [target], "rootFolder": projdir},
               sid, 1, 12)
    if fmt.get("isError"):
        sys.exit(0)
    reason = ("csharp-format: %s отформатирован через Rider MCP, "
              "перечитать файл перед следующей правкой" % target)
    try:
        lint = call("lint_files",
                    {"files": [target], "min_severity": "warning",
                     "timeout": 5000, "rootFolder": projdir},
                    sid, 2, 8)
        lt = text_of(lint)
        summary = ""
        try:
            counts = {}
            for it in json.loads(lt).get("items", []):
                for p in it.get("problems", []):
                    sev = p.get("severity", "?")
                    counts[sev] = counts.get(sev, 0) + 1
            summary = (", ".join("%s=%d" % (k, counts[k])
                                 for k in sorted(counts))
                       if counts else "чисто")
        except Exception:
            summary = " ".join(lt.split())[:300]
        if summary:
            reason += "; lint: " + summary
    except Exception:
        reason += "; lint: недоступен"
    print(json.dumps({"decision": "approve", "reason": reason},
                     ensure_ascii=False))
except Exception:
    sys.exit(0)
RIDERPY
)"
  if [ -n "$rider_json" ]; then
    printf '%s\n' "$rider_json"
    exit 0
  fi
fi

marker="${TMPDIR:-/tmp}/pv-csharpier-missing-$(id -u 2>/dev/null || echo u)"

warn_once() {
  [ -f "$marker" ] && exit 0
  touch "$marker"
  printf '{"decision":"approve","reason":"csharp-format: %s"}\n' "$1"
  exit 0
}

if ! command -v dotnet >/dev/null 2>&1; then
  warn_once "dotnet не найден, автоформатирование C# пропущено (установить .NET SDK + dotnet tool install -g csharpier)"
fi

# csharpier binary: PATH, dotnet tool dir, or `dotnet csharpier`
cs=""
if command -v dotnet-csharpier >/dev/null 2>&1; then cs="dotnet-csharpier"
elif command -v csharpier >/dev/null 2>&1; then cs="csharpier"
elif [ -x "$HOME/.dotnet/tools/dotnet-csharpier" ]; then cs="$HOME/.dotnet/tools/dotnet-csharpier"
elif dotnet csharpier --version >/dev/null 2>&1; then cs="dotnet csharpier"
fi
[ -z "$cs" ] && warn_once "csharpier не установлен, автоформатирование C# пропущено (dotnet tool install -g csharpier)"

# apphost ищет рантайм через DOTNET_ROOT; самый надёжный источник —
# путь shared из `dotnet --list-runtimes` (brew: libexec, не рядом с бинарём)
if [ -z "$DOTNET_ROOT" ]; then
  rt="$(dotnet --list-runtimes 2>/dev/null | sed -n 's/.*\[\(.*\)\]$/\1/p' | head -1)"
  rt="${rt%/*}"; rt="${rt%/*}"   # shared/<fx>/<ver> -> корень установки
  if [ -n "$rt" ] && [ -d "$rt/shared" ]; then export DOTNET_ROOT="$rt"; else
    for d in /usr/local/share/dotnet /opt/homebrew/share/dotnet "$HOME/.dotnet"; do
      [ -d "$d/shared" ] && export DOTNET_ROOT="$d" && break
    done
  fi
fi

$cs --version >/dev/null 2>&1 || warn_once "csharpier найден, но не стартует (проверить .NET runtime и DOTNET_ROOT)"

# CSharpier не читает .editorconfig — без .csharpierrc (ищем вверх от файла)
# принудительно задаём margin харнесса.
pw="--print-width 120"
d="$(dirname "$path")"
while [ "$d" != "/" ] && [ "$d" != "." ] && [ -n "$d" ]; do
  for cfg in "$d"/.csharpierrc "$d"/.csharpierrc.*; do
    if [ -f "$cfg" ]; then pw=""; break; fi
  done
  [ -z "$pw" ] && break
  d="$(dirname "$d")"
done

out="$($cs $pw "$path" 2>&1)"
rc=$?
if [ $rc -ne 0 ]; then
  short="$(printf '%s' "$out" | head -3 | tr '\n' ' ' | tr -d '"')"
  printf '{"decision":"approve","reason":"csharp-format: csharpier завершился с ошибкой rc=%s: %s"}\n' "$rc" "$short"
  exit 0
fi

printf '{"decision":"approve","reason":"csharp-format: %s отформатирован CSharpier, перечитать файл перед следующей правкой"}\n' "$path"
exit 0
