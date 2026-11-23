# IDE: Rider — правила работы с C# (ide-rider)

Действует при наличии в сессии инструментов `mcp__rider__*`. Нет их —
работаем grep/Edit; диагностика подключения — `/ide-rider:rider-connect`.

## Задача → скилл

| Задача | Скилл |
|---|---|
| Навигация: usages, реализации, объявление символа | `/ide-rider:rider-navigating` |
| Rename, safe-delete, extract, move, change-signature | `/ide-rider:rider-refactoring` |
| Отладка: брейкпоинты, сессия, attach к Unity Editor | `/ide-rider:rider-debugging` |
| Найти тесты для класса/метода | `/ide-rider:rider-finding-tests` |
| Unity Profiler: кадры, захват, анализ | `/ide-rider:unity-profiler` |
| MCP не подключается, сменился порт | `/ide-rider:rider-connect` |

## Жёсткие правила

- `rootFolder` (каталог с `.sln`) передавать всегда — без него сервер
  отвечает `Unable to determine the target project`.
- `execute_tool` не вызывать: роутер без `readOnlyHint`, в Ask/read-only
  заблокирован всегда; его «unavailable» ≠ «Rider недоступен» — не повод
  для фолбэка на grep.
- Идентификаторы — через `mcp__rider__*`, не grep. grep — fallback:
  инструмента нет в сессии, таймаут, файл вне солюшена, язык вне Rider.
- Строки, комментарии, конфиги и сообщения логов — через
  `mcp__rider__search_text` / `search_regex`; grep — fallback.
- «Ноль usages» не доказывает мёртвый код: рефлексия, сериализация,
  Unity-сообщения и ассеты вне индекса.
- Rename `[SerializeField]`-поля ломает сериализованные данные — запрет
  `[FormerlySerializedAs]` из unity-baseline действует и для
  IDE-рефакторинга.
- Доступность инструмента в Ask/read-only — по `readOnlyHint` в
  `references/toolset.json`; без хинта нужен Code-режим. `toolset.json`
  перечисляет все инструменты сервера, включая скрытые `disabledTools`
  каталога — их вызов отклоняется сервером; источник истины о доступности —
  `mcp__rider__*` в живой сессии.
- `Unable to determine the target project`: если `rootFolder` не был
  передан — повторить один раз с каталогом открытого солюшена; если
  `rootFolder` проверен и аргументы явны — сбой эмита аргументов
  клиента, не сервера: один повтор, дальше сообщить пользователю;
  grep-фолбэк не поможет (`/ide-rider:rider-connect`).
- Компиляционная проверка без Unity: `build_solution_start` →
  `build_solution_state`; проблемы — `get_project_problems` /
  `get_file_problems`. Не заменяет прогон тестов и игры.
