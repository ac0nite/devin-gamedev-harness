#!/usr/bin/env bash
# tool-rtk: PreToolUse-хук — переписывает read-only exec-команды через rtk
# (https://github.com/rtk-ai/rtk), прокси, сокращающий вывод CLI.
#
# Два обязательных контура защиты (Devin сверяет права с УЖЕ подменённой
# командой — Exec() это prefix match на начало строки, `rtk git push` не
# совпадает с deny `Exec(git push)`):
#
# 1. deny/ask проекта и пользователя: если исходная команда совпадает с
#    Exec()-правилом из permissions.deny/ask (.devin/config.json,
#    .devin/config.local.json, ~/.config/devin/config.json,
#    %APPDATA%/devin/config.json) — подмены нет, Devin отклонит/спросит
#    по исходному тексту. Нечитаемый конфиг = неоднозначность = без подмены.
#    Ограничение: организационные (team) правила локально не читаются.
# 2. Белый список read-only: подменяются только команды из «плоских»
#    токенов (без кавычек, экранирования, $-подстановок и {}-экспансии —
#    `find . '-delete'` и `git log '--output=f'` иначе обходили бы проверку
#    флагов), где КАЖДЫЙ сегмент цепочки (&&, ||, ;, |, &) безусловно
#    read-only.
#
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

# Плоские токены: кавычка, backslash, backtick, $, { или } в любом месте
# команды — без подмены (одна проверка закрывает кавычки, экранирование,
# подстановки и brace-expansion). Редиректы и многострочность — тоже:
# редирект пишет в файл или подаёт подстановку на вход. `|`, `&&`, `;`
# не трогаем — это сегментаторы, не редиректы.
case "$cmd" in
  *\'*|*\"*|*\\*|*\`*|*\$*|*\{*|*\}*|*$'\n'*|*'<'*|*'>'*) exit 0 ;;
esac

# Exec()-правило: prefix match с границей слова (`Exec(git)` матчит
# «git status», но не «gitk»); `*`/`?`/`[` внутри — glob (Exec(**)).
# Границей слова считаем любой не-[A-Za-z0-9_] символ — шире документации
# (конец строки / пробел), зато в сторону отказа.
exec_rule_matches() {
  local pat
  case "$1" in
    Exec\(*\)) pat="${1#Exec(}"; pat="${pat%)}" ;;
    *) return 1 ;;
  esac
  case "$pat" in
    *\**|*\?*|*\[*)
      case "$2" in $pat) return 0 ;; esac ;;
    *)
      [ "$2" = "$pat" ] && return 0
      case "$2" in "$pat"[![:alnum:]_]*) return 0 ;; esac ;;
  esac
  return 1
}

# Контур 1: deny/ask конфигов. Нечитаемый JSON → не можем проверить →
# без подмены (fail-safe). Отсутствующий файл = нет правил.
for cfg in ".devin/config.json" ".devin/config.local.json" \
           "$HOME/.config/devin/config.json" \
           "${APPDATA:+$APPDATA/devin/config.json}"; do
  [ -n "$cfg" ] && [ -f "$cfg" ] || continue
  rules="$(jq -r '[(.permissions.deny // [])[]?, (.permissions.ask // [])[]?]
                  | .[] | strings' "$cfg" 2>/dev/null)" || exit 0
  [ -n "$rules" ] || continue
  hit=0
  while IFS= read -r rule; do
    if exec_rule_matches "$rule" "$cmd"; then hit=1; break; fi
  done <<EOF
$rules
EOF
  [ "$hit" -eq 1 ] && exit 0
done

# Контур 2: сегмент безусловно read-only?
seg_ok() {
  set -- $1
  case "$1" in
    ls|grep|cat|head|wc|jq|cd|pwd|echo|printf|true|uname)
      return 0 ;;
    tail)
      # -f/-F/--follow (и короткие кластеры типа -fn5) вешают exec до таймаута.
      local a
      for a in "$@"; do
        case "$a" in
          -*[fF]*) return 1 ;;
        esac
      done
      return 0 ;;
    date)
      # -s/--set ставит системное время.
      local a
      for a in "$@"; do
        case "$a" in
          -*[sS]*) return 1 ;;
        esac
      done
      return 0 ;;
    find)
      local a
      for a in "$@"; do
        case "$a" in
          -exec|-execdir|-ok|-okdir|-delete|-fls|-fprint|-fprint0|-fprintf) return 1 ;;
        esac
      done
      return 0 ;;
    git)
      shift
      # Глобальные опции — только явный белый список. -c/--config/--config-env
      # подменяют конфиг (core.pager, core.fsmonitor, diff.external →
      # исполнение), --exec-path подменяет поиск сабкоманд — не пропускаем.
      while [ $# -gt 0 ]; do
        case "$1" in
          -C|--git-dir|--work-tree)
            [ $# -ge 2 ] || return 1
            shift 2 ;;
          --git-dir=*|--work-tree=*|-P|--paginate|--no-pager|\
          --literal-pathspecs|--glob-pathspecs|--noglob-pathspecs|\
          --icase-pathspecs|--no-optional-locks|--no-replace-objects|--bare)
            shift ;;
          *)
            break ;;
        esac
      done
      # git log/diff/show -o|--output[=*] пишет в файл — сегмент не read-only.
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
# сегменты (пропускаем).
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
