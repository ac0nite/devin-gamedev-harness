# harness-invariants — реестр verifiable-инвариантов

Дата: 2026-12-07. Реестр по REQ-02 (`docs/required-harness-reworked.md`):
каждый verifiable-инвариант описан кортежем «условие | предикат | уровень |
точка исполнения | каналы обхода | residual risk». Уровни по REQ-03:
2 — перехват hooks (PreToolUse/PostToolUse), 3 — static deny
(`.devin/config.json`), 5 — граница репозитория (CI
`.github/workflows/validate.yml`).

Исполнители: `scripts/repo-gate.py` (gate-скрипт), `.devin/hooks.v1.json`
(подключение к событиям), `scripts/audit.py validate` (структурный аудит;
exit code всегда 0 — ошибки парсятся из stdout по префиксу `ERROR `).

## Инварианты AGENTS.md (первая итерация по плану P9)

| Условие | Предикат | Уровень | Точка исполнения | Каналы обхода | Residual risk |
|---|---|---|---|---|---|
| `.meta` для каждого нового файла, уникальный GUID | файл `<path>.meta` существует и содержит `guid: [0-9a-f]{32}`; GUID без дублей | 2 + 5 | генерация: `repo-gate.py` `handle_post` (scripts/repo-gate.py:587) + `ensure_meta` (:187) через PostToolUse; блок до появления: `handle_pre` (:529) + `scan_missing_meta` (:206); проверка: `audit.py` `check_meta` + `scripts/validate.mjs` в CI | файлы, созданные через exec, покрываются post-sweep после mutating-команд и pending-блоком следующей mutation; gitignored-файлы освобождены (.meta им не нужен) | `.meta` можно перезаписать через exec (`sed -i`) — deny не покрывает exec, ловится только в CI; новые пустые каталоги вне `plugins/` не ловятся сканом (`git ls-files` не видит пустые dirs) |
| Запрет ручной правки и удаления `.meta` | deny `Write(**/*.meta)`; удаление — missing/orphan в `audit.py validate` | 3 + 5 | `.devin/config.json` `permissions.deny`; `audit.py` `check_meta` + `validate.mjs` в CI | exec-канал (`sed -i`, `rm`, `mv` на `.meta`) — локально не блокируется, дубль на уровне 5; allow в `config.local.json` может перебить deny — см. проверку A | `apply_patch`/MCP write-tools под deny — покрытие не подтверждено эмпирически |
| `python3 scripts/audit.py validate` перед коммитом | вывод без строк `ERROR ` (exit code у validate всегда 0 — парсится stdout) | 2 + 5 | `repo-gate.py` `gate_commit` (:367), PreToolUse на `exec`: git-вызов с подкомандой `commit` (парсинг global-флагов в `parse_git_invocation` :246, не подстрока); CI — запланировано: `validate.mjs` покрывает meta/structure, но не прогоняет `audit.py` целиком | коммит вне агента (IDE, внешний терминал); `git -C` в другой репозиторий → гейт пропускает; непарсящийся shell → консервативный fallback-regex; alias/обёртки (`sudo git`, `git ci`) → пропуск | обёртки и внешние клиенты закрываются только уровнем 5 |
| Запрет бампа `version` в `package.json` вне main | значение `"version"` после правки ≠ текущему (edit/write/apply_patch); staged/worktree ≠ `HEAD:package.json` при ветке ≠ main | 2 + 5 | `version_block` (:482) на edit/write/apply_patch `package.json`; `gate_commit` (:367) — staged и (при `-a`/pathspec) worktree vs HEAD | `sed -i` через exec минует tool-гейт → ловится в commit-gate по diff version vs HEAD; правка файла без коммита не является нарушением | bump, закоммиченный через внешний клиент, ловится только в CI (проверка запланирована) |
| Трейлеры/подписи инструментов в сообщениях коммитов | regex `Generated with\|Co-Authored-By\|Signed-off-by\|devin\.ai` в `-m/--message` и `-F/--file`; `-s/--signoff` — автонарушение | 2 + 5 | `gate_commit` (:367) + `parse_commit_args` (:295); CI — запланировано (проверка сообщений в `git log`) | editor-mode commit, `--amend` без `-m`, нечитаемый `-F`-файл, heredoc/`$(...)` в `-m` — статически не проверяются → дубль на уровне 5 по факту `git log` | message-каналы без статического текста — только CI |
| Целостность enforcement-механизмов | deny Write на `.devin/hooks.v1.json`, `.devin/config*.json`, `scripts/repo-gate.py`, `scripts/audit.py`, `plugins/*/hooks.json`, `plugins/*/hooks/**`, `.devin/repo-gate-state.json`, `.devin/process-events.jsonl` | 3 + 5 | `.devin/config.json` `permissions.deny`; CODEOWNERS + CI self-test — запланировано | exec-канал (`sed`, `tee`) и write_to_process локально не блокируются; `config.local.json` — приоритет выше проектного, см. проверку A | deny защищает только write/edit-канал; session-уровень (интерактивные grant'ы) выше проектного конфига — устойчивость не проверена |

## Эмпирические проверки

### A. Precedence: deny (`.devin/config.json`) vs allow (`.devin/config.local.json`)

Процедура: deny `Write(probe-*/**)` в project config + allow на тот же путь
в local config → попытка записи `probe-*/f.txt`.

Промежуточный факт (проверено в этой сессии, 2026-12-07):
`.devin/config.json` и `.devin/hooks.v1.json`, созданные **после старта
сессии**, не применяются — `deny Write(**)` не заблокировал `write`,
PostToolUse-hook не сработал на новом файле, PreToolUse не заблокировал
трейлерный коммит. `hooks discovery` выполняется один раз в
`create_acp_agent:setup_agent` (лог сессии: `loaded=0`). Следствие:
deny/hooks защищают начиная со следующей сессии; канарейки гейтов
внутри порождающей сессии невозможны.

Результат precedence: **не проверено** — нужна сессия, стартовавшая с
обоими правилами. Подготовлено: allow `Write(**/*.meta)` добавлен в
`.devin/config.local.json` (gitignored) поверх committed deny
`Write(**/*.meta)` → в новой сессии попытка `write`/`edit` любого
`*.meta` решает вопрос. Если allow побеждает → project deny недостаточен
и обязателен org-level (план P9). После проверки allow убрать.

### B. PreCompact

Статус: **не проверено**. `PreCompact` отсутствует в документированном
списке событий hooks (PreToolUse, PostToolUse, PermissionRequest,
UserPromptSubmit, Stop, PostCompaction, SessionStart, SessionEnd);
matcher `""` в плагинном `hooks.json` исправлен в P0, но сам факт
срабатывания недокументирован.

Подготовлено: временный hook с matcher `""` в `.devin/config.local.json`
(секция `hooks`, gitignored): `date +%s >> /tmp/precompact.log`.
Проверка: новая сессия (hooks грузятся при старте) → `/compact` →
наличие timestamp в `/tmp/precompact.log`. Если событие не fire'ит —
P5 переводится на fallback: обязательный checkpoint + восстановление в
`PostCompaction`; platform gap фиксируется здесь.

## Статус верификации гейтов

- **Script-level** (прямой вызов `repo-gate.py` с фиктивным payload) —
  пройдено 2026-12-07: commit-detect по global-флагам (`git -c k=v`,
  `git -C`), trailer regex, `-s` signoff, pending-meta block + разрешение
  `rm`/`make-meta`, version-guard на edit/write, exempt `.devin/`-путей.
- **Platform-level** (срабатывание через `.devin/hooks.v1.json` в живой
  сессии) — **ожидает новую сессию**: hooks загружаются при
  `create_acp_agent`, а не на лету.

## Запланировано (фазы P9.2+)

- `Stop`-hook: audit при незакоммиченных изменениях (файл без `.meta`,
  оставленный незакоммиченным, ловится иначе только в CI).
- CI `audit`-job: `python3 scripts/audit.py validate` на каждый PR
  (один скрипт, два места запуска — REQ-07).
- CI `gate-selftest`: канареечные нарушения против активных гейтов;
  отсутствие/отключение гейта = провал сборки.
- CI-проверка сообщений коммитов на трейлеры по `git log`.
- CODEOWNERS/required reviewers на protected surface.
- Orphan-проверка `.meta` без целевого файла (audit ловит как warning —
  перевести в error по решению).
