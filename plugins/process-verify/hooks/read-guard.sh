#!/usr/bin/env bash
# process-verify: guard against whole-file reads of large docs.
# stdin: {"tool_name":"read","tool_input":{"file_path":...,"offset":...,"limit":...}}
# --warn = approve with reason (advisory, plugin tier);
# default = block with headings (enforcing, project .devin/hooks.v1.json).
mode="block"
[ "$1" = "--warn" ] && mode="warn"

input="$(cat)"
path="$(printf '%s' "$input" | sed -n 's/.*"file_path"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' | head -1)"
[ -z "$path" ] && exit 0

# Explicit offset/limit means a sectioned read — fine.
printf '%s' "$input" | grep -q '"offset"' && exit 0
printf '%s' "$input" | grep -q '"limit"' && exit 0

case "$path" in
  *.md|*.MD) ;;
  *) exit 0 ;;
esac
[ -f "$path" ] || exit 0

size="$(wc -c < "$path" 2>/dev/null | tr -d ' ')"
[ "${size:-0}" -le 40960 ] && exit 0

headings="$(grep -n '^#' "$path" | head -40)"
reason="Файл $path — $((size / 1024)) KB. Читать по секциям (offset/limit), не целиком. Заголовки:
$headings"
esc="$(printf '%s' "$reason" | sed -e 's/\\/\\\\/g' -e 's/"/\\"/g' | awk '{printf "%s\\n", $0}')"

if [ "$mode" = "warn" ]; then
  printf '{"decision":"approve","reason":"%s"}\n' "$esc"
else
  printf '{"decision":"block","reason":"%s"}\n' "$esc"
fi
exit 0
