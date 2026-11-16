#!/usr/bin/env bash
# process-verify: protect Unity-generated files from direct edits.
# Blocks edits to .meta/.csproj/.sln and Library|Temp|obj|UserSettings
# paths under the Unity root; warns on generated code (*.g.cs, Generated/).
# Logs/ is intentionally NOT protected — project convention writes there.
# stdin: {"tool_name":..., "tool_input":{"file_path"|"command"}}
# --warn = approve with reason (advisory); default = block.
mode="block"
[ "$1" = "--warn" ] && mode="warn"

input="$(cat)"
if command -v python3 >/dev/null 2>&1; then
  path="$(printf '%s' "$input" | python3 -c 'import sys,json; d=json.load(sys.stdin).get("tool_input",{}); print(d.get("file_path") or d.get("path") or "")' 2>/dev/null)"
  cmd="$(printf '%s' "$input" | python3 -c 'import sys,json; print(json.load(sys.stdin).get("tool_input",{}).get("command",""))' 2>/dev/null)"
else
  path="$(printf '%s' "$input" | sed -n 's/.*"file_path"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' | head -1)"
  cmd="$(printf '%s' "$input" | sed -n 's/.*"command"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' | head -1)"
fi
[ -z "$path$cmd" ] && exit 0

root="${DEVIN_PROJECT_DIR:-$(pwd)}"

# Unity root = shallowest dir containing ProjectSettings/ProjectVersion.txt
unity_root=""
[ -f "$root/ProjectSettings/ProjectVersion.txt" ] && unity_root="$root"
if [ -z "$unity_root" ]; then
  pv="$(find "$root" -maxdepth 3 -path '*/ProjectSettings/ProjectVersion.txt' 2>/dev/null | head -1)"
  [ -n "$pv" ] && unity_root="$(dirname "$(dirname "$pv")")"
fi
[ -z "$unity_root" ] && exit 0

# echo codes: 0 ok, 2 protected, 3 generated
check_path() {
  p="$1"
  case "$p" in /*) ;; *) p="$root/$p";; esac
  case "$p" in "$unity_root"/*) ;; *) return 0;; esac
  printf '%s' "$p" | grep -qiE '/(library|temp|obj|usersettings)(/|$)' && return 2
  case "$p" in
    *.meta|*.csproj|*.sln) return 2;;
    *.g.cs|*.generated.cs|*/[Gg]enerated/*) return 3;;
  esac
  return 0
}

hit=0
if [ -n "$path" ]; then
  check_path "$path" || hit=$?
elif [ -n "$cmd" ]; then
  # exec: flag only when a mutating op meets a protected/generated path
  if printf '%s' "$cmd" | grep -qE '(^|[ ;&|])(rm|mv|cp|touch|truncate|dd|chmod|chown|tee)[[:space:]]|sed[[:space:]][^|;&]*-i|>[>]?[[:space:]]*[^ ]'; then
    for tok in $(printf '%s' "$cmd" | grep -oE '[~./A-Za-z0-9_-]+[/~.A-Za-z0-9_-]*'); do
      check_path "$tok" || { hit=$?; path="$tok"; break; }
    done
  fi
fi
[ "$hit" -eq 0 ] && exit 0

if [ "$hit" -eq 3 ]; then
  reason="unity-files-guard: правится сгенерированный код ($path) — лучше перегенерировать из источника"
  printf '{"decision":"approve","reason":"%s"}\n' "$reason"
  exit 0
fi
reason="unity-files-guard: защищённый Unity-файл/папка ($path) — генерируется движком, не править напрямую"
esc="$(printf '%s' "$reason" | sed -e 's/\\/\\\\/g' -e 's/"/\\"/g')"
if [ "$mode" = "warn" ]; then
  printf '{"decision":"approve","reason":"%s"}\n' "$esc"
else
  printf '{"decision":"block","reason":"%s"}\n' "$esc"
fi
exit 0
