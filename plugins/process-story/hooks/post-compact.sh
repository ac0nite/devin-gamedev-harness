#!/usr/bin/env bash
# process-story: post-compaction reminder. Advisory only — never blocks.
root="${DEVIN_PROJECT_DIR:-$(pwd)}"
msg=""
if [ -f "$root/.devin/workflow-log.md" ]; then
  msg="Контекст был сжат. Перед продолжением перечитать .devin/workflow-log.md и актуальный план/историю."
fi
if [ -f "$root/CHECKPOINT.md" ]; then
  msg="${msg}${msg:+ }Есть CHECKPOINT.md — для продолжения работы /process-story:restore."
fi
if [ -f "$root/.devin/emergency-checkpoint.md" ]; then
  msg="${msg}${msg:+ }Есть .devin/emergency-checkpoint.md — аварийный минимум перед компакцией; восстановить состояние и затем записать полноценный CHECKPOINT.md."
fi
if [ -n "$msg" ]; then
  esc="$(printf '%s' "$msg" | sed -e 's/\\/\\\\/g' -e 's/"/\\"/g')"
  printf '{"hookSpecificOutput":{"hookEventName":"PostCompaction","additionalContext":"%s"}}\n' "$esc"
fi
exit 0
