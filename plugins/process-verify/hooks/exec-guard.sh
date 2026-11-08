#!/usr/bin/env bash
# process-verify: deny destructive git patterns anywhere in a shell command.
# Prefix permission rules only see the start of a command; this hook covers
# &&-chains, pipes and subshells. --warn = approve with reason; default = block.
mode="block"
[ "$1" = "--warn" ] && mode="warn"

input="$(cat)"
if command -v python3 >/dev/null 2>&1; then
  cmd="$(printf '%s' "$input" | python3 -c 'import sys,json; print(json.load(sys.stdin).get("tool_input",{}).get("command",""))' 2>/dev/null)"
else
  cmd="$(printf '%s' "$input" | sed -n 's/.*"command"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' | head -1)"
fi
[ -z "$cmd" ] && exit 0
printf '%s' "$cmd" | grep -q 'git' || exit 0

reason=""
check() { printf '%s' "$cmd" | grep -Eq "$1" && reason="$2"; }

check 'push[^|;&]*--force' 'git push --force/--force-with-lease запрещён'
check 'reset[^|;&]*--hard' 'git reset --hard запрещён'
check 'git[[:space:]][^|;&]*clean([[:space:]]|$)' 'git clean запрещён'
check 'reflog[[:space:]]+expire' 'git reflog expire запрещён'
check 'filter-(branch|repo)' 'перезапись истории запрещена'
check 'git[[:space:]][^|;&]*config([[:space:]]|$)' 'git config запрещён'

[ -z "$reason" ] && exit 0
esc="$(printf '%s' "$reason" | sed -e 's/\\/\\\\/g' -e 's/"/\\"/g')"
if [ "$mode" = "warn" ]; then
  printf '{"decision":"approve","reason":"exec-guard: %s"}\n' "$esc"
else
  printf '{"decision":"block","reason":"exec-guard: %s"}\n' "$esc"
fi
exit 0
