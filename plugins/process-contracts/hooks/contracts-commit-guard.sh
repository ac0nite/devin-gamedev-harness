#!/usr/bin/env bash
# process-contracts: docs-contract drift check on `git add`/`git commit` commands.
# stdin: {"tool_name":"exec","tool_input":{"command":...}}
# --warn = approve with reason (advisory); default = block.
# No-op unless the project has .devin/docs-contracts.json.
mode="block"
[ "$1" = "--warn" ] && mode="warn"

root="${DEVIN_PROJECT_DIR:-$(pwd)}"
[ -f "$root/.devin/docs-contracts.json" ] || exit 0
command -v python3 >/dev/null 2>&1 || exit 0

input="$(cat)"
printf '%s' "$input" | grep -q 'git[[:space:]]' || exit 0

here="$(cd "$(dirname "$0")" && pwd)"
if [ "$mode" = "warn" ]; then
  printf '%s' "$input" | python3 "$here/contracts-check.py" hook-pretool --root "$root" --warn
else
  printf '%s' "$input" | python3 "$here/contracts-check.py" hook-pretool --root "$root"
fi
rc=$?
exit "$rc"
