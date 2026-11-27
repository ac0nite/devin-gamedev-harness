#!/bin/bash
# docs version: Mirror v96.11.4 (latest release)
# SessionStart hook: detect a Mirror installation and inject context.
# stdin:  JSON {"source": "startup"|"resume", ...}
# stdout: hookSpecificOutput.additionalContext when Mirror is found

dir="${DEVIN_PROJECT_DIR:-$PWD}"
found=""
version=""

[ -d "$dir/Assets/Mirror" ] && found="Assets/Mirror/"
if [ -f "$dir/Packages/manifest.json" ]; then
  version=$(python3 -c '
import json, sys
try:
    deps = json.load(open(sys.argv[1])).get("dependencies", {})
    for k, v in deps.items():
        if "mirror" in k.lower():
            print(v); break
except Exception:
    pass' "$dir/Packages/manifest.json" 2>/dev/null)
  [ -n "$version" ] && { [ -n "$found" ] && found="$found, "; found="${found}Packages/manifest.json"; }
fi

[ -z "$found" ] && exit 0

python3 -c '
import json, sys
ver = sys.argv[2] or "unknown (Assets/unitypackage install - check Mirror version manually)"
ctx = ("Mirror Networking detected in this project (" + sys.argv[1] +
       "), installed version: " + ver + ". Plugin docs target the latest GitHub release tag; "
       "entries tagged >=96.x need a GitHub/OpenUPM release newer than the Asset Store build 96.0.1. "
       "Apply rules/mirror-*.md and the /lib-mirror:mirror-* skills. "
       "Deprecated Mirror/UNet APIs are forbidden - see plugins/lib-mirror/skills/mirror-migrate/references/deprecated-api.md.")
print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": ctx}}))
' "$found" "$version"
exit 0
