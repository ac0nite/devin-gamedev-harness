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

"$cs" --version >/dev/null 2>&1 || warn_once "csharpier найден, но не стартует (проверить .NET runtime и DOTNET_ROOT)"

out="$("$cs" "$path" 2>&1)"
rc=$?
if [ $rc -ne 0 ]; then
  short="$(printf '%s' "$out" | head -3 | tr '\n' ' ' | tr -d '"')"
  printf '{"decision":"approve","reason":"csharp-format: csharpier завершился с ошибкой rc=%s: %s"}\n' "$rc" "$short"
  exit 0
fi

printf '{"decision":"approve","reason":"csharp-format: %s отформатирован CSharpier, перечитать файл перед следующей правкой"}\n' "$path"
exit 0
