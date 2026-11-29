# IDE: Rider — правила работы с C# (ide-rider)

Действует при живом Rider с открытым солюшеном. `rider_nav.py` может
вызывать Rider MCP по HTTP даже без `mcp__rider__*` в сессии. Нет живого
endpoint — grep/Edit; диагностика — `/ide-rider:rider-connect`.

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
- Простая read-only C#-навигация (count/list реализаций, usages,
  объявление символа) идёт через `rider_nav.py` по инструкции
  `/ide-rider:rider-navigating`: без `mcp_list_tools`/`tools/list`;
  `--project` обязателен, для «сколько» — `--count`, файлы ради числа
  не читать.
- Идентификаторы — через semantic helper или прямые `mcp__rider__*`,
  не grep. grep — fallback: нет живого endpoint, таймаут, файл вне
  солюшена, язык вне Rider.
- Строки, комментарии, конфиги и сообщения логов — через helper
  `text`/`regex` или `mcp__rider__search_text` / `search_regex`;
  grep — fallback.
- «Ноль usages» не доказывает мёртвый код: рефлексия, сериализация,
  Unity-сообщения и ассеты вне индекса.
- Rename `[SerializeField]`-поля ломает сериализованные данные — запрет
  `[FormerlySerializedAs]` из unity-baseline действует и для
  IDE-рефакторинга.
- Доступность инструмента в Ask/read-only — по `readOnlyHint` в
  `references/toolset.json`; без хинта нужен Code-режим.
- `Unable to determine the target project`: если `rootFolder` не был
  передан — повторить один раз с каталогом открытого солюшена; если
  `rootFolder` проверен и аргументы явны — сбой эмита аргументов
  клиента, не сервера: один повтор, дальше сообщить пользователю;
  grep-фолбэк не поможет (`/ide-rider:rider-connect`).
- Компиляционная проверка без Unity: `build_solution_start` →
  `build_solution_state`; проблемы — `get_project_problems` /
  `get_file_problems`. Не заменяет прогон тестов и игры.
