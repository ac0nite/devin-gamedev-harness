#!/usr/bin/env bash
# process-story: post-compaction reminder. Advisory only — never blocks.
root="${DEVIN_PROJECT_DIR:-$(pwd)}"
if [ -f "$root/.devin/workflow-log.md" ]; then
  msg="Контекст был сжат. Перед продолжением перечитать .devin/workflow-log.md и актуальный план/историю."
  esc="$(printf '%s' "$msg" | sed -e 's/\\/\\\\/g' -e 's/"/\\"/g')"
  printf '{"hookSpecificOutput":{"hookEventName":"PostCompaction","additionalContext":"%s"}}\n' "$esc"
fi
exit 0
