#!/usr/bin/env bash
# process-verify: hygiene checks on `git commit` commands.
# stdin: {"tool_name":"exec","tool_input":{"command":...}}
# --warn = approve with reason (advisory); default = block.
mode="block"
[ "$1" = "--warn" ] && mode="warn"

input="$(cat)"
if command -v python3 >/dev/null 2>&1; then
  cmd="$(printf '%s' "$input" | python3 -c 'import sys,json; print(json.load(sys.stdin).get("tool_input",{}).get("command",""))' 2>/dev/null)"
else
  cmd="$(printf '%s' "$input" | sed -n 's/.*"command"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' | head -1)"
fi
printf '%s' "$cmd" | grep -qE 'git[[:space:]]+[^|;&]*commit([[:space:]]|$)' || exit 0

root="${DEVIN_PROJECT_DIR:-$(pwd)}"
cd "$root" 2>/dev/null || exit 0
git rev-parse --is-inside-work-tree >/dev/null 2>&1 || exit 0

warnings=""

# Staged secrets-ish files
if git diff --cached --name-only 2>/dev/null | grep -qE '(^|/)\.env|\.pem$|\.key$'; then
  warnings="${warnings}- staged: .env/pem/key файл"$'\n'
fi

# New TODO/FIXME/HACK without an issue reference
todo_hits="$(git diff --cached -U0 2>/dev/null | grep -cE '^\+.*(TODO|FIXME|HACK)([^#(]|$)')"
[ "${todo_hits:-0}" -gt 0 ] && warnings="${warnings}- новых TODO/FIXME/HACK без ссылки: ${todo_hits}"$'\n'

# Invalid JSON in staged files (only if python3 available)
if command -v python3 >/dev/null 2>&1; then
  while IFS= read -r f; do
    [ -n "$f" ] || continue
    git show ":$f" 2>/dev/null | python3 -c 'import sys, json; json.load(sys.stdin)' 2>/dev/null || \
      warnings="${warnings}- невалидный JSON: $f"$'\n'
  done < <(git diff --cached --name-only --diff-filter=ACM 2>/dev/null | grep '\.json$')
fi

[ -z "$warnings" ] && exit 0
reason="commit-guard:
$warnings"
esc="$(printf '%s' "$reason" | sed -e 's/\\/\\\\/g' -e 's/"/\\"/g' | awk '{printf "%s\\n", $0}')"

if [ "$mode" = "warn" ]; then
  printf '{"decision":"approve","reason":"%s"}\n' "$esc"
else
  printf '{"decision":"block","reason":"%s"}\n' "$esc"
fi
exit 0
