#!/bin/bash
# docs version: Mirror v96.11.4 (latest release)
# PostToolUse hook: warn when an edited .cs file contains deprecated Mirror/UNet APIs.
# stdin:  JSON {"tool_name": "...", "tool_input": {"file_path": "..."}, ...}
# stdout: hookSpecificOutput.additionalContext with offending lines (non-blocking)

input=$(cat)
file=$(printf '%s' "$input" | python3 -c 'import sys,json; print(json.load(sys.stdin).get("tool_input",{}).get("file_path",""))' 2>/dev/null)

[ -z "$file" ] && exit 0
case "$file" in
  *.cs) ;;
  *) exit 0 ;;
esac
[ -f "$file" ] || exit 0

# Deprecated/removed Mirror & UNet APIs — replacements in skills/mirror-migrate/references/deprecated-api.md
pattern='SyncListString|SyncListFloat|SyncListInt|SyncListUInt|SyncListBool|SyncListSTRUCT|\[SyncEvent\]|MsgType|hasAuthority|clientAuthorityOwner|playerController|clientOwnedObjects|OnNetworkDestroy|OnSetLocalVisibility|NetworkProximityChecker|NetworkSceneChecker|NetworkMatchChecker|NetworkOwnerChecker|ignoreAuthority|IsHeadless\( *\)|ConfigureServerFrameRate|NetworkClient\.singleton|allClients|readyConnection|isLocalClient|IsClientConnected\( *\)|GetRTT\( *\)|SetDirtyBit\( *\)|m_SyncObjects|FindLocalObject|SpawnWithClientAuthority|SendToClientOfPlayer|DisconnectAllExternalConnections|DisconnectAllConnections|activeTransport|networkPort|sendInterval|serverTickRate|GetSceneIdenity|AddPlayerMessage|NetworkServerSimple|NetworkProximityChecker|ReadPackedInt32|WritePackedInt32|ReadPackedUInt32|WritePackedUInt32|RemoveClientAuthority\([^) \t]|ClientScene\.|SyncListOP|OP_REMOVE[^A]|OP_DIRTY|\.clientAuthority([^A-Za-z0-9_]|$)|dontListen|OnApplicationQuit'

matches=$(grep -nE "$pattern" "$file" 2>/dev/null | head -20)
[ -z "$matches" ] && exit 0

printf '%s\n' "$matches" | python3 -c '
import sys, json
lines = sys.stdin.read().strip()
ctx = ("Deprecated Mirror/UNet API detected in the edited file:\n" + lines +
       "\nReplacements: skills/mirror-migrate/references/deprecated-api.md "
       "(docs: https://mirror-networking.gitbook.io/docs/manual/general/deprecations). "
       "Update the code to current APIs.")
print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": ctx}}))
'
exit 0
