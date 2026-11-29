---
name: rider-update
description: Точечный репорт plugins/ide-rider по отчёту /rider-check — адаптация диффов upstream-скиллов и пересъёмка toolset.json живого Rider. Репо-локальный инструмент мейнтейнера.
argument-hint: "[url MCP-endpoint Rider — опционально]"
---

# /rider-update — применение дрейфа по отчёту /rider-check

Вход — отчёт `/rider-check`. Если его нет — сначала прогони check.
Обновление ТОЧЕЧНОЕ, не регенерация: порт несёт стабильный дифф
против upstream, зафиксированный в `plugins/ide-rider/SOURCE.md`:

- `description` на русском, ≤ 400 символов (WARN `validate` при > 500):
  что делает + когда вызывать + триггер-фразы; поле локальное —
  `/rider-check` сверяет только `metadata.json`, upstream-текст не
  возвращать; frontmatter по конвенции репо
  (`triggers`, `allowed-tools` с `mcp__rider__*`);
- прямые вызовы `mcp__rider__<tool>` вместо роутера `execute_tool`:
  `--flag`-аргументы становятся JSON-свойствами с тем же именем;
- `rider-navigating` несёт локальный экономный путь
  `scripts/rider_nav.py` для простой read-only C#-навигации: явный
  `--project`/`--root`, прямой Streamable HTTP `tools/call`, без
  `mcp_list_tools`/`tools/list`, одна компактная копия результата вместо
  дубля `content`+`structuredContent`; при репорте этот блок не заменять
  upstream-текстом;
- dormant-by-default (локальное решение 2026-11-29): тяжёлые скиллы
  (`rider-refactoring`, `rider-debugging`, `rider-finding-tests`,
  `unity-profiler`) держат `triggers: [user]` — не возвращать
  `[user, model]` из upstream-конвенции; `rider-navigating` и
  `rider-connect` остаются `[user, model]`; `AGENTS.md` плагина —
  короткий stub, не раздувать переносом правил обратно из скиллов;
- выкинуты UE-части и `analyze_calls` (нет в toolset 2026.3);
- upstream `reference/` → наш `references/` (множественное число).

## По изменённым upstream-скиллам

1. Скачай файлы изменённого upstream-скилла на новом SHA:
   `https://raw.githubusercontent.com/JetBrains/rider-skills/<sha>/skills/<name>/<file>`
   (список файлов — из git trees API, как в rider-check).
2. Дифф upstream старый→новый переноси по смыслу поверх нашего
   SKILL.md/references с сохранением адаптаций выше — текст не
   копируй дословно.
3. `skills/<порт>/metadata.json` → версия и hash из нового
   upstream `metadata.json` (это маркер дрейф-сверки, не хеш
   нашего текста).
4. Новый upstream-скилл в маппинг — порт по тем же правилам
   + запись в SOURCE.md; осиротевший (удалён в upstream) —
   удали каталог со всеми .meta и пометь в отчёте.

## По изменённому toolset

1. Живой `tools/list` (рукопожатие из rider-check) → перезапиши
   `references/toolset.json` в том же формате: `serverInfo`,
   `capturedAt` (дата снятия), полный список `tools`. Endpoint
   и порт в снапшот не пиши — машинно-локальные.
2. `SOURCE.md`: новый `serverInfo.version` и дата снапшота;
   новый upstream SHA, если менялся.
3. Инструменты, ушедшие из сервера: `grep -r <tool>` по
   `plugins/ide-rider/skills/` — вычеркни упоминания из SKILL.md
   и references; файл-справку `references/tools/<tool>.md` удаляй
   целиком вместе с `.meta`.
4. Новые инструменты — справку и упоминание добавляй только в
   скилл, которому они по смыслу; остальное — строкой в отчёт.
5. Изменившиеся `inputSchema` у оставшихся инструментов —
   diff против снапшота до перезаписи; новые required-параметры
   отрази в references затронутых скиллов.

## Обязательный финал

- `.meta` на каждый новый файл/папку под `plugins/ide-rider/`:
  GUID `uuidgen | tr 'A-F' 'a-f' | tr -d '-'`, уникальный по репо;
  осиротевшие `.meta` удалить.
- Бамп `version` в `plugins/ide-rider/.devin-plugin/plugin.json`
  (patch) и в корневом `package.json` — по правилу репо бамп
  с каждым коммитом.
- `python3 scripts/audit.py validate` → 0 errors.
- Коммит на русском без трейлеров: что задрифтовало и что
  перепортировано.
- Если toolset-проверка была SKIP (нет живого endpoint) —
  применяй только upstream-часть, снапшот не трогай и не
  «обновляй» его по памяти: скажи это в отчёте явно.
