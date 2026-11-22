#!/usr/bin/env bash
# tool-rtk: PreToolUse-хук — переписывает read-only exec-команды через rtk
# (https://github.com/rtk-ai/rtk), прокси, сокращающий вывод CLI.
#
# Почему белый список: Devin проверяет права по УЖЕ подменённой команде
# (Exec — prefix match на начало строки): `rtk git push` не совпадает с
# deny `Exec(git push)` — без списка хук обходил бы deny/ask-правила
# проекта (проверено deny-тестом 2026-11-23). Подменяются только команды,
# где КАЖДЫЙ сегмент цепочки (&&, ||, ;, |, &) безусловно read-only.
# Протокол `rtk rewrite`: 0 — замена, 1 — нет аналога, 2 — deny,
# 3 — замена с подтверждением. Подменяем только 0 и 3;
# permissionDecision не выставляем — права решает Devin.
# Нет rtk/jq или любая ошибка — выход 0 без вывода: команда идёт как есть.
input="$(cat)"

command -v jq >/dev/null 2>&1 || exit 0

# rtk по абсолютному пути: PATH у Devin Desktop может не содержать
# ~/.local/bin; в updatedInput.command пишем тоже абсолютный путь.
RTK=""
if command -v rtk >/dev/null 2>&1; then
  RTK="$(command -v rtk)"
elif [ -x "$HOME/.local/bin/rtk" ]; then
  RTK="$HOME/.local/bin/rtk"
elif [ -x "/opt/homebrew/bin/rtk" ]; then
  RTK="/opt/homebrew/bin/rtk"
fi
[ -n "$RTK" ] || exit 0

cmd="$(printf '%s' "$input" | jq -r '.tool_input.command // empty' 2>/dev/null)"
[ -n "$cmd" ] || exit 0

# Подстановки, перенаправления и многострочность не разбираем: сегмент
# внутри $( )/` ` скрыл бы от проверки не-read-only вызов, а любой
# редирект (>, >>, >&, <, <<, <&, <(, >() — пишет в файл или подаёт
# подстановку на вход) ломает гарантию read-only сегмента.
# `|`, `&&`, `;` не трогаем — это сегментаторы, не редиректы.
case "$cmd" in
  *'$('*|*\`*|*$'\n'*|*'<'*|*'>'*) exit 0 ;;
esac

# Сегмент безусловно read-only?
seg_ok() {
  # Словесный разбор наивный (кавычки внутри слов ломают сегмент в сторону
  # отказа — безопасное направление).
  set -- $1
  case "$1" in
    ls|tree|grep|rg|cat|head|tail|wc|jq|cd|pwd|echo|printf|true|date|uname)
      return 0 ;;
    find)
      shift
      local a
      for a in "$@"; do
        case "$a" in
          -exec|-execdir|-ok|-okdir|-delete|-fls|-fprint|-fprint0|-fprintf) return 1 ;;
        esac
      done
      return 0 ;;
    dotnet)
      [ "$2" = "test" ] || return 1
      return 0 ;;
    git)
      shift
      while [ $# -gt 0 ]; do
        case "$1" in
          -C|-c|--git-dir|--work-tree)
            [ $# -ge 2 ] || return 1
            shift 2 ;;
          --git-dir=*|--work-tree=*|-P|--no-pager|--literal-pathspecs|--no-optional-locks)
            shift ;;
          *)
            break ;;
        esac
      done
      # git log/diff -o|--output[=*] пишет в файл — сегмент не read-only.
      local a
      for a in "$@"; do
        case "$a" in
          -o|--output|--output=*) return 1 ;;
        esac
      done
      case "$1" in
        status|diff|log|show|blame|rev-parse|describe|ls-files) return 0 ;;
      esac
      return 1 ;;
  esac
  return 1
}

# Разбить на сегменты по операторам цепочки; && / || схлопываются в пустые
# сегменты (пропускаем). Кавычки могут резать лишнее — только в сторону отказа.
norm="$(printf '%s' "$cmd" | tr '&|;\n' ';;;;')"
oldifs="$IFS"
IFS=';'
set -- $norm
IFS="$oldifs"
for seg in "$@"; do
  [ -z "${seg//[[:space:]]/}" ] && continue
  seg_ok "$seg" || exit 0
done

# RTK_REWRITE_HOST вычищаем: переменная ослабляет gate апстрима и не должна
# доходить до rewrite из унаследованного env (shell rc, .envrc).
rewritten="$(env -u RTK_REWRITE_HOST "$RTK" rewrite "$cmd" 2>/dev/null)"
rc=$?
{ [ "$rc" -eq 0 ] || [ "$rc" -eq 3 ]; } || exit 0
[ -n "$rewritten" ] && [ "$rewritten" != "$cmd" ] || exit 0

# В каждом переписанном сегменте `rtk ...` заменяем на абсолютный путь —
# иначе подменённая команда не найдётся в shell Devin без rtk в PATH.
# Путь может содержать пробелы — вставляем shell-quoted форму (%q), при
# этом экранируем её саму под sed-замену (\ & и разделитель #).
RTK_Q="$(printf '%q' "$RTK" | sed 's/[&#\\]/\\&/g')"
rewritten="$(printf '%s' "$rewritten" | \
  sed -E "s#(^|&&|\|\||[;|&])[[:space:]]*rtk #\\1 ${RTK_Q} #g")"
rewritten="${rewritten#"${rewritten%%[![:space:]]*}"}"
[ -n "$rewritten" ] || exit 0

jq -nc --arg cmd "$rewritten" \
  '{"hookSpecificOutput":{"hookEventName":"PreToolUse","updatedInput":{"command":$cmd}}}'
exit 0
