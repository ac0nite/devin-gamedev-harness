---
name: harness-check
description: Аудит репозитория harness — валидность структуры, мета-файлы и GUID, свежесть библиотек против апстрима, сбор правил для проверки противоречий, статический бюджет контекста. Запускать через /harness-check [validate|meta|freshness|claims|claims-diff|budget|all].
---

# /harness-check — аудит репозитория

Проверки выполняет MCP-сервер `harness-check` (см. `.devin/mcp_config.json`) либо,
если MCP недоступен, CLI-фолбэк `python3 scripts/audit.py`.

## Подкоманды

Аргумент после `/harness-check` выбирает проверку. Без аргумента — `all`.

| Аргумент | MCP-инструмент | CLI-фолбэк | Что делает |
|---|---|---|---|
| `validate` | `mcp__harness-check__validate` | `python3 scripts/audit.py validate` | Структурный аудит: манифесты, catalog↔fs, frontmatter, hooks.json, .meta-покрытие, дубли GUID, битые references |
| `meta` | `mcp__harness-check__meta_audit` | `python3 scripts/audit.py meta` | Unity .meta: пропавшие, сироты, дубли GUID |
| `freshness` | `mcp__harness-check__freshness` | `python3 scripts/audit.py freshness` | Свежесть lib-* против апстрим-тегов GitHub (нужна сеть) |
| `claims` | `mcp__harness-check__collect_claims` | `python3 scripts/audit.py claims` | Извлекает императивные правила из .md для проверки противоречий |
| `claims-diff` | `mcp__harness-check__claims_diff` | `python3 scripts/audit.py claims-diff <base> [current]` | Сравнивает claims по точной паре `(file, text)`, игнорируя номер строки; без `current` берёт живую выгрузку |
| `budget` | `mcp__harness-check__budget` | `python3 scripts/audit.py budget` | Бюджет контекста: байты always-on (AGENTS.md + rules always_on), длины description, топ-5, итоги по профилям P-default/P-rider/P-full с оценкой токенов `~` |
| `all` | все по порядку | `python3 scripts/audit.py` | Полный прогон (validate + meta + freshness + claims; `budget` — отдельно) |

## Порядок выполнения

1. Определи подкоманду из аргумента (пусто → `all`; `meta_audit` → `meta`).
2. Попробуй вызвать соответствующий `mcp__harness-check__*` инструмент.
   Если MCP-сервер не отвечает — запусти CLI-фолбэк из корня репозитория
   и скажи об этом одной строкой.
3. Для `claims`: после получения JSON сгруппируй правила по темам
   (коммиты, мета, хуки, сборки, стиль) и сам найди противоречия —
   дубли с разной формулировкой, взаимоисключающие запреты,
   устаревшие ссылки на несуществующие файлы. Отчёт — список
   `тема → файлы:строки → суть конфликта`, либо «противоречий нет».
4. Итог по каждой проверке: `N errors, N warnings` + детали ошибок
   построчно. Не сообщай «всё чисто», если проверка не выполнялась
   (упала, отменена) — статус `pending`.

## Правила отчёта

- `validate`/`meta`/`freshness` — механические: перескажи вывод как есть.
- `claims-diff`: CLI exit 1 при потерянных парах, росте кратности
  существующих пар или ошибке чтения/формата, иначе 0. Пара считается
  потерянной только при исчезновении целиком; снижение кратности —
  `deduplicated`, не lost. `FAIL` означает только необходимость смысловой
  сверки: перенос в другой файл и переформулировка дают пару lost+new даже
  когда правило сохранено. Файлы выгрузок должны лежать внутри репозитория;
  относительные пути резолвятся от корня. В MCP `isError: true` соответствует
  CLI exit 1 (ошибка входа или `FAIL`).
- `freshness`: severity `major/minor/patch` — по расстоянию версий;
  `no semver tags`/`no version pinned` — честный SKIP, не ошибка.
- Ошибки выводи с file:line, если они есть в выводе.
