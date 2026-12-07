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
| `.meta` для каждого нового файла, уникальный GUID | файл `<path>.meta` существует и содержит `guid: [0-9a-f]{32}`; GUID без дублей | 2 + 5 | генерация: `repo-gate.py` `handle_post` (scripts/repo-gate.py:620) + `ensure_meta` (:193) через PostToolUse; блок до появления: `handle_pre` (:541) + `scan_missing_meta` (:212); проверка: `audit.py` `check_meta` + `scripts/validate.mjs` в CI | файлы, созданные через exec, покрываются post-sweep после mutating-команд и pending-блоком следующей mutation; gitignored-файлы освобождены (.meta им не нужен) | новые пустые каталоги вне `plugins/` не ловятся сканом (`git ls-files` не видит пустые dirs) |
| Запрет ручной правки `.meta` | hook-блок `meta-readonly` на целевые пути write/edit/apply_patch/notebook_edit и на каналы тихой правки в exec (redirect, `sed -i`, `tee`, `cp`, `mv`-цель); deny `Write(**/*.meta)` — дубль; удаление — missing/orphan в `audit.py validate` | 2 + 3 + 5 | `handle_pre` (:600–606 на tool-пути, :575–588 на exec) + `_meta_edit_reason` (:222); `.devin/config.json` `permissions.deny`; `audit.py` `check_meta` + `validate.mjs` в CI | `rm`/`git rm`/`mv` `.meta` сознательно разрешены — детектируются pending-сканом и audit (missing/orphan); Write-deny держится только в normal-режиме и перебивается local allow — проверки A1/A2 | пути внутри apply_patch парсятся `PATCH_TARGET_RE` — покрытие по построению, на платформе не прогонялось; MCP write-tools вне matcher — только уровень 5 |
| `python3 scripts/audit.py validate` перед коммитом | вывод без строк `ERROR ` (exit code у validate всегда 0 — парсится stdout) | 2 + 5 | `repo-gate.py` `gate_commit` (:379), PreToolUse на `exec`: git-вызов с подкомандой `commit` (парсинг global-флагов в `parse_git_invocation` :258, не подстрока); CI — запланировано: `validate.mjs` покрывает meta/structure, но не прогоняет `audit.py` целиком | коммит вне агента (IDE, внешний терминал); `git -C` в другой репозиторий → гейт пропускает; непарсящийся shell → консервативный fallback-regex; alias/обёртки (`sudo git`, `git ci`) → пропуск | обёртки и внешние клиенты закрываются только уровнем 5 |
| Запрет бампа `version` в `package.json` вне main | значение `"version"` после правки ≠ текущему (edit/write/apply_patch); staged/worktree ≠ `HEAD:package.json` при ветке ≠ main | 2 + 5 | `version_block` (:494) на edit/write/apply_patch `package.json`; `gate_commit` (:379) — staged и (при `-a`/pathspec) worktree vs HEAD | `sed -i` через exec минует tool-гейт → ловится в commit-gate по diff version vs HEAD; правка файла без коммита не является нарушением | bump, закоммиченный через внешний клиент, ловится только в CI (проверка запланирована) |
| Трейлеры/подписи инструментов в сообщениях коммитов | regex `Generated with\|Co-Authored-By\|Signed-off-by\|devin\.ai` в `-m/--message` и `-F/--file`; `-s/--signoff` — автонарушение | 2 + 5 | `gate_commit` (:379) + `parse_commit_args` (:307); CI — запланировано (проверка сообщений в `git log`) | editor-mode commit, `--amend` без `-m`, нечитаемый `-F`-файл, heredoc/`$(...)` в `-m` — статически не проверяются → дубль на уровне 5 по факту `git log` | message-каналы без статического текста — только CI |
| Целостность enforcement-механизмов | deny Write на `.devin/hooks.v1.json`, `.devin/config*.json`, `scripts/repo-gate.py`, `scripts/audit.py`, `plugins/*/hooks.json`, `plugins/*/hooks/**`, `.devin/repo-gate-state.json`, `.devin/process-events.jsonl` | 3 + 5 | `.devin/config.json` `permissions.deny`; CODEOWNERS + CI self-test — запланировано | exec-канал (`sed`, `tee`) и write_to_process локально не блокируются; `config.local.json` — приоритет выше проектного, см. проверку A | deny защищает только write/edit-канал; session-уровень (интерактивные grant'ы) выше проектного конфига — устойчивость не проверена |

## Эмпирические проверки

### A. Precedence: deny (`.devin/config.json`) vs allow (`.devin/config.local.json`)

Процедура: deny `Write(probe-*/**)` в project config + allow на тот же путь
в local config → попытка записи `probe-*/f.txt`.

Промежуточный факт (проверено 2026-12-07): `.devin/config.json` и
`.devin/hooks.v1.json`, созданные **после старта сессии**, не
применяются — `deny Write(**)` не заблокировал `write`, PostToolUse-hook
не сработал на новом файле. `hooks discovery` выполняется один раз в
`create_acp_agent:setup_agent` (лог сессии: `loaded=0`). Следствие:
deny/hooks защищают начиная со следующей сессии; канарейки гейтов внутри
порождающей сессии невозможны — нужен headless `devin -p` (каждый вызов
— новая сессия) или новая интерактивная.

**A1. Результат: allow из `config.local.json` побеждает deny из
`config.json`.** Стенд `/tmp/probeproj`, headless CLI,
`--permission-mode normal`: deny-only `Write(probe-*/**)` → «denied by a
project permission rule»; добавление allow в `config.local.json` → файл
создан. Документированный precedence (local > project) подтверждён:
project deny обходится локальным конфигом → для реальной защиты нужен
org-level (план P9) или hook-уровень.

**A2. Авто-аппрув режимы перекрывают project Write-deny целиком.**
Матрица на `Write(**/*.meta)` в этом репо, headless CLI:

| permission-mode | правка `.meta` |
|---|---|
| `normal` | denied («denied by a deny rule in the project settings») |
| `accept-edits` | прошла — и корневой, и вложенный `.meta` |
| `dangerous` | прошла бы (auto-approve выше); реальный стоп — hook-блок |

Вывод: `Write()` deny — контроль только для режимов с prompt'ом.
Поэтому защита `.meta` продублирована на уровне 2 (`meta-readonly` в
`handle_pre`), который стреляет во всех режимах — проверено канарейкой:
`write` на `*.meta` заблокирован и в `dangerous`.

### B. PreCompact

**Результат: `PreCompact` срабатывает** (2026-12-07, devin v3000.16.16).
Временный hook с matcher `""` (секция `hooks` в
`.devin/config.local.json`, команда `date +%s >> /tmp/precompact.log`)
записал timestamp `1796657268` в момент вывода «Context compacted» в
интерактивной CLI-сессии (`/compact`).

Особенности:
- `PreCompact` отсутствует в документированном списке событий (там только
  `PostCompaction`) — имя работает, но не задокументировано.
- `/compact` на пустом диалоге выводит «Nothing to compact» и событие
  не fire'ит — нужен хотя бы один обмен.
- Временный hook после проверки удалён из `config.local.json`.

## Статус верификации гейтов

- **Script-level** (прямой вызов `repo-gate.py` с фиктивным payload) —
  пройдено 2026-12-07: commit-detect по global-флагам (`git -c k=v`,
  `git -C`), trailer regex, `-s` signoff, pending-meta block + разрешение
  `rm`/`make-meta`, version-guard на edit/write, `meta-readonly` на
  write/edit/exec-каналах (`sed -i`, redirect, `tee`), `rm` `.meta` —
  разрешён, exempt `.devin/`-путей и `workdir` вне репо.
- **Platform-level** (headless `devin -p`, свежая сессия каждый вызов) —
  пройдено 2026-12-07: PostToolUse создал `docs/zz-probe.txt.meta`
  автоматически (события `invoke`/`meta-created` в
  `.devin/process-events.jsonl`); канарейки в `dangerous`-режиме —
  `git commit -m "...Co-Authored-By..."` заблокирован, правка `version`
  `0.1.60→9.9.9` заблокирована, `write` на `*.meta` заблокирован
  hook-уровнем (permission deny в этом режиме не держится — см. A2).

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
