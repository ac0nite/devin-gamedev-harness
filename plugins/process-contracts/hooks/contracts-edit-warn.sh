#!/usr/bin/env bash
# process-contracts: PostToolUse context when a contract-scope file is edited.
# stdin: {"tool_name":"edit|write","tool_input":{"file_path":...}}
# No-op unless the project has .devin/docs-contracts.json.
root="${DEVIN_PROJECT_DIR:-$(pwd)}"
[ -f "$root/.devin/docs-contracts.json" ] || exit 0
command -v python3 >/dev/null 2>&1 || exit 0

here="$(cd "$(dirname "$0")" && pwd)"
python3 "$here/contracts-check.py" hook-posttool --root "$root"
exit 0
