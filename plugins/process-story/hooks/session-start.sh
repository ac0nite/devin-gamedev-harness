#!/usr/bin/env bash
# process-story: session context. Advisory only — never blocks.
root="${DEVIN_PROJECT_DIR:-$(pwd)}"
cd "$root" 2>/dev/null || exit 0

lines=""
if git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  branch="$(git rev-parse --abbrev-ref HEAD 2>/dev/null)"
  recent="$(git log --oneline -5 2>/dev/null)"
  lines="Git: ${branch}"$'\n'"${recent}"
fi

if [ -f .devin/workflow-log.md ]; then
  wl_lines="$(wc -l < .devin/workflow-log.md | tr -d ' ')"
  lines="${lines}"$'\n'"workflow-log: .devin/workflow-log.md (${wl_lines} строк) — читать хвост и stage-log перед продолжением работы."
  if [ "${wl_lines:-0}" -gt 300 ]; then
    lines="${lines}"$'\n'"workflow-log: >300 строк — требуется ротация (старые записи → .devin/workflow-log-archive.md)."
  fi
else
  lines="${lines}"$'\n'"workflow-log: отсутствует — создаётся скиллом story-loop при первой записи."
fi

if [ -f CHECKPOINT.md ]; then
  cp_created="$(sed -n 's/^created:[[:space:]]*//p' CHECKPOINT.md | head -1)"
  cp_branch="$(sed -n 's/^branch:[[:space:]]*//p' CHECKPOINT.md | head -1)"
  lines="${lines}"$'\n'"checkpoint: CHECKPOINT.md (saved ${cp_created:-?}, branch ${cp_branch:-?}) — /process-story:restore для продолжения."
fi

lines="${lines}"$'\n'"process-gate: нетривиальная задача = story-loop → checkpoint+stage-log до mutations → run_subagent для разведки/архитектуры, если доступен → independent review перед done → workflow-log. Субагенты явно требуются этим правилом проекта для fanout/review; Plan/Ask выполняет read-only gates и помечает недоступные mutation/subagent gates как pending, не пропуская их молча."

code_count="$(find Assets src -name '*.cs' -not -path '*/obj/*' 2>/dev/null | head -50 | wc -l | tr -d ' ')"
doc_count="$(find . -maxdepth 2 \( -name '*.md' -path '*design*' -o -name 'GDD*' -o -name 'ARCHITECTURE*' -o -name '*plan*' \) 2>/dev/null | wc -l | tr -d ' ')"
if [ "${code_count:-0}" -gt 10 ] && [ "${doc_count:-0}" -eq 0 ]; then
  lines="${lines}"$'\n'"gap: код есть, design-доков не видно — при потребности /process-story:design-lite."
fi

router="$(cd "$(dirname "$0")" && pwd)/skill-router.py"
if [ -f "$router" ]; then
  scan_out="$(python3 "$router" session-scan 2>/dev/null || true)"
  [ -n "$scan_out" ] && lines="${lines}"$'\n'"${scan_out}"
fi

ctx="$(printf '%s' "$lines" | sed -e 's/\\/\\\\/g' -e 's/"/\\"/g' | awk '{printf "%s\\n", $0}')"
printf '{"hookSpecificOutput":{"hookEventName":"SessionStart","additionalContext":"%s"}}\n' "$ctx"
exit 0
