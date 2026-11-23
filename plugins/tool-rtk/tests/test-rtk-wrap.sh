#!/usr/bin/env bash
# Автотесты белого списка и deny/ask-контура hooks/rtk-wrap.sh.
# Запуск: bash plugins/tool-rtk/tests/test-rtk-wrap.sh (из любого cwd).
#
# Фейковый rtk-стаб имитирует `rtk rewrite` (код 0, вывод "rtk <cmd>"),
# команда прогоняется через хук в изолированном TMP-проекте со своим
# .devin/config.json и HOME. «Переписывает» = stdout с updatedInput.command,
# начинающимся с абсолютного пути стаба; «не трогает» = пустой stdout.
set -u

HOOK="$(cd "$(dirname "$0")/../hooks" && pwd)/rtk-wrap.sh"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

mkdir -p "$TMP/bin" "$TMP/proj/.devin" "$TMP/home/.config/devin"
cat > "$TMP/bin/rtk" <<'EOF'
#!/usr/bin/env bash
[ "$1" = "rewrite" ] || exit 1
printf 'rtk %s\n' "$2"
EOF
chmod +x "$TMP/bin/rtk"

PASS=0
FAIL=0

run_hook() {
  local json dir="${2:-$TMP/proj}" path="${3:-$TMP/bin:$PATH}"
  json="$(jq -nc --arg c "$1" '{"tool_input":{"command":$c}}')"
  (cd "$dir" && printf '%s' "$json" | \
    PATH="$path" HOME="$TMP/home" bash "$HOOK")
}

is_rewritten() {
  printf '%s' "$1" | jq -e \
    --arg p "$TMP/bin/rtk " \
    '.hookSpecificOutput.updatedInput.command | startswith($p)' \
    >/dev/null 2>&1
}

expect_rewrite() {
  local out
  out="$(run_hook "$1" "${2:-}" "${3:-}")"
  if is_rewritten "$out"; then
    PASS=$((PASS + 1))
  else
    FAIL=$((FAIL + 1)); echo "FAIL [ожидалась подмена]: $1 (cwd ${2:-proj})"
  fi
}

expect_plain() {
  local out
  out="$(run_hook "$1" "${2:-}" "${3:-}")"
  if [ -z "$out" ]; then
    PASS=$((PASS + 1))
  else
    FAIL=$((FAIL + 1)); echo "FAIL [ожидался пропуск]: $1 (cwd ${2:-proj}) -> $out"
  fi
}

# Права проекта: $1 — JSON deny-массив, $2 — JSON ask-массив;
# без аргументов — убрать config.json/config.local.json.
set_perms() {
  rm -f "$TMP/proj/.devin/config.json" "$TMP/proj/.devin/config.local.json"
  [ $# -eq 0 ] && return
  printf '{"permissions":{"deny":%s,"ask":%s}}\n' "$1" "${2:-[]}" \
    > "$TMP/proj/.devin/config.json"
}

# Базовый набор прав типового проекта (образец — ZooWorld).
set_perms '["Exec(git push)","Exec(git push --force)","Exec(git commit)","Exec(git stash)","Exec(git config)","Exec(cat .env)"]'

echo "== переписывает =="
expect_rewrite 'git status'
expect_rewrite 'git diff --stat'
expect_rewrite 'git -C /tmp log -5'
expect_rewrite 'git --no-pager log --oneline'
expect_rewrite 'git describe --tags'
expect_rewrite 'ls -la'
expect_rewrite 'find . -name Test.cs'
expect_rewrite 'cat src/main.c && wc -l src/main.c'
expect_rewrite 'ls | grep foo'
expect_rewrite 'tail -20 f.log'
expect_rewrite 'date -u'
expect_rewrite 'jq -r .a f.json'

echo "== не трогает: вне белого списка =="
expect_plain 'git push --dry-run'
expect_plain 'git commit -m x'
expect_plain 'git stash list'
expect_plain 'dotnet test'
expect_plain 'npm test'
expect_plain 'rg --pre chmod .'
expect_plain 'rg --pre=chmod .'
expect_plain 'rg foo bar'
expect_plain 'tree -o /tmp/x'
expect_plain 'tree'

echo "== не трогает: опасные флаги =="
expect_plain 'find . -delete'
expect_plain 'find . -exec rm x'
expect_plain 'find . -execdir rm x'
expect_plain 'find . -ok rm x'
expect_plain 'find . -okdir rm x'
expect_plain 'find . -fls f'
expect_plain 'find . -fprint f'
expect_plain 'find . -fprint0 f'
expect_plain 'find . -fprintf f %p'
expect_plain 'git log -o /tmp/x'
expect_plain 'git log --output=/tmp/x'
expect_plain 'git log --output /tmp/x'
expect_plain 'git show --output=/tmp/x'
expect_plain 'git -c core.pager=sh log'
expect_plain 'git -c core.fsmonitor=./x.sh status'
expect_plain 'git --config core.pager=sh log'
expect_plain 'git --config-env=A=B status'
expect_plain 'git --exec-path=/tmp/x status'
expect_plain 'tail -f log'
expect_plain 'tail -F log'
expect_plain 'tail -fn5 log'
expect_plain 'tail --follow log'
expect_plain 'tail --follow=name log'
expect_plain 'date -s 12:00'
expect_plain 'date --set=now'

echo "== не трогает: не-плоские токены =="
expect_plain "find . '-delete'"
expect_plain 'find . "-delete"'
expect_plain "git log '--output=/tmp/x'"
expect_plain "git log \"--output=/tmp/x\""
expect_plain 'find . -name x "-delete"'
expect_plain 'cat file\ name'
expect_plain 'cat $HOME'
expect_plain 'cat `id`'
expect_plain 'ls {a,b}'
expect_plain 'echo a > f'
expect_plain 'echo a >> f'
expect_plain 'cat < f'
expect_plain 'echo $(id)'
expect_plain "cat 'a b'"
# glob-символы — pathname expansion в чужом cwd; `find . -del*` иначе
# проходил бы фильтр флагов при подложенном файле `-delete`.
expect_plain 'ls *.cs'
expect_plain 'find . -del*'
expect_plain 'find . -name Test?.cs'
expect_plain 'ls file[0-9].txt'
expect_plain 'git log --outp=/tmp/x'
# установка времени голым операндом (без -s).
expect_plain 'date 11231230'
expect_rewrite 'date +%H'

echo "== не трогает: цепочки =="
expect_plain 'ls && git push'
expect_plain 'git status; rm f'
expect_plain 'ls | wc -l && dotnet test'

echo "== deny-контур =="
# cat .env — в белом списке и под deny базового набора.
expect_plain 'cat .env'
# git stash — под deny (и вне белого списка — двойная защита).
expect_plain 'git stash list'
# deny-сегмент внутри цепочки — Devin матчит deny по каждой части.
expect_plain 'ls && cat .env'
expect_plain 'cat .env && ls'
# команда вне deny — всё ещё переписывается.
expect_rewrite 'git status'

set_perms '["Exec(git log)"]'
expect_plain 'git log'
expect_plain 'cd src && git log'
expect_rewrite 'git diff'

set_perms '["Exec(git)"]'
expect_plain 'git status'
expect_plain 'git log --oneline'

set_perms '["Exec(gitk)"]'
expect_rewrite 'git status'

set_perms '["Exec(**)"]'
expect_plain 'git status'

set_perms '["Exec(git push *)"]'
expect_plain 'git push --dry-run'

# ask-контур: подменять нельзя — Devin должен спросить по исходному тексту.
set_perms '[]' '["Exec(git diff)"]'
expect_plain 'git diff'
expect_rewrite 'git status'

# config.local.json — тот же deny-контур.
set_perms
printf '{"permissions":{"deny":["Exec(git show)"]}}\n' \
  > "$TMP/proj/.devin/config.local.json"
expect_plain 'git show'
expect_rewrite 'git status'
rm -f "$TMP/proj/.devin/config.local.json"

# пользовательский конфиг (~/.config/devin/config.json).
printf '{"permissions":{"deny":["Exec(cat /etc/passwd)"]}}\n' \
  > "$TMP/home/.config/devin/config.json"
expect_plain 'cat /etc/passwd'
expect_rewrite 'cat file.txt'
rm -f "$TMP/home/.config/devin/config.json"

# нечитаемый конфиг — неоднозначность, без подмены.
printf '{broken json' > "$TMP/proj/.devin/config.json"
expect_plain 'git status'
rm -f "$TMP/proj/.devin/config.json"

# нормализация пробелов: хвостовой пробел сегмента ломал glob-правило,
# двойной пробел — prefix.
set_perms '["Exec(cat *.env)"]'
expect_plain 'cat prod.env | head -5'
expect_plain 'cat prod.env && ls'
set_perms '["Exec(cat .env)"]'
expect_plain 'cat  .env'
expect_plain 'cat .env | head -5'
set_perms '["Exec(git push)","Exec(git push --force)","Exec(git commit)","Exec(git stash)","Exec(git config)","Exec(cat .env)"]'

# поиск конфига вверх от cwd: сессия в подкаталоге проекта.
mkdir -p "$TMP/proj/sub/dir"
set_perms '["Exec(cat .env)","Exec(git log)"]'
expect_plain 'cat .env' "$TMP/proj/sub/dir"
expect_plain 'ls && cat .env' "$TMP/proj/sub/dir"
expect_rewrite 'git status' "$TMP/proj/sub/dir"
set_perms

# корень проекта не найден (ни одного .devin вверх от cwd) — fail-closed.
mkdir -p "$TMP/orphan/sub"
expect_plain 'git status' "$TMP/orphan/sub"

# path-scope правила: хук не моделирует классификацию путей Devin
# (`cat f` — это «Read ./f») → любое не-Exec не-mcp правило = без подмены.
set_perms '["Read(.env)"]'
expect_plain 'cat .env'
expect_plain 'git status'
set_perms '["Read(secrets)"]' '["Write(build)"]'
expect_plain 'ls secrets'
expect_plain 'git status'
# mcp-правила к exec не относятся — подмена продолжается.
set_perms '["mcp__rider__execute_tool","Exec(cat .env)"]'
expect_plain 'cat .env'
expect_rewrite 'git status'
set_perms '["Exec(git push)","Exec(git push --force)","Exec(git commit)","Exec(git stash)","Exec(git config)","Exec(cat .env)"]'

# нет rtk в PATH — пустой вывод (AC-7); нет jq — тоже (PATH c bash и
# rtk-стабом, но без /usr/bin, где живёт jq).
expect_plain 'git status' "$TMP/proj" "/usr/bin:/bin"
expect_plain 'git status' "$TMP/proj" "$TMP/bin:/bin"

echo
echo "итог: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
