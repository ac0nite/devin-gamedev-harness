#!/usr/bin/env bash
# process-story: pre-compaction reminder. Advisory only — never blocks.
root="${DEVIN_PROJECT_DIR:-$(pwd)}"
msg="Перед компакцией запустить /process-story:checkpoint — зафиксировать состояние в CHECKPOINT.md."
if [ -f "$root/.devin/workflow-log.md" ]; then
  msg="${msg} Запись о текущем этапе должна быть актуальной в .devin/workflow-log.md."
fi
esc="$(printf '%s' "$msg" | sed -e 's/\\/\\\\/g' -e 's/"/\\"/g')"
printf '{"hookSpecificOutput":{"hookEventName":"PreCompact","additionalContext":"%s"}}\n' "$esc"
exit 0
