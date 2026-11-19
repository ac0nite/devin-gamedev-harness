# IDE: Rider — правила работы с C# (ide-rider)

Действует, когда в сессии доступны инструменты `mcp__rider__*` (запущенный
Rider, открытый проиндексированный солюшен, разрешение `rider-mcp` не в
`deny`). Инструментов в сессии нет — правила ниже отключаются, работаем
обычными grep/Edit; диагностика подключения — `/ide-rider:rider-connect`.

## Навигация

- Идентификаторы — через `mcp__rider__*`, не через grep: `find_usages`
  (кто использует/вызывает/пишет), `find_implementations` (реализации
  интерфейса, наследники, переопределения), `search_symbol` (где
  объявлен), `get_symbol_info`. Детали вызовов —
  `/ide-rider:rider-navigating`. `rootFolder` — каталог с `.sln` —
  передавать всегда: без него сервер отвечает `Unable to determine the
  target project`.
- grep по идентификатору — только fallback: инструмента нет в сессии,
  таймаут, файл вне солюшена, язык вне Rider. Поиск текста (строки,
  комментарии, конфиги, сообщения логов) — `search_text`/`search_regex`
  или grep.
- Индекс не видит ссылки через рефлексию, сериализацию, Unity-сообщения
  и ассеты — «ноль usages» сам по себе не доказательство мёртвого кода
  в Unity-проекте.

## Правки существующего кода

- Rename, safe-delete, extract interface/base/method, move-to-namespace,
  change-signature — через `/ide-rider:rider-refactoring` одним вызовом,
  а не текстовыми правками по всем ссылкам.
- `[SerializeField]`-rename ломает сериализованные данные сцен/ассетов —
  ограничение «без FormerlySerializedAs» из unity-baseline действует
  и для IDE-рефакторинга.

## Режимы сессии (Ask/read-only)

- `execute_tool` — роутер без `readOnlyHint`: в Ask/read-only режиме
  заблокирован всегда, вызывать прямые инструменты по имени. Его ошибка
  «unavailable» НЕ означает «Rider недоступен» — не повод для фолбэка
  на grep.
- В Ask-режиме работает навигация: `find_usages`,
  `find_implementations`, `search_symbol`, `search_text`,
  `search_regex`, `get_symbol_info` (плюс `read_file`,
  `list_directory_tree`).
- Без `readOnlyHint` (нужен Code-режим): `findTests`, `test_run_*`,
  `build_solution_*`, `get_*_problems`, `lint_files`, `xdebug_*`,
  рефакторинги, `unity_profiler_*`.

## Сбои вызовов

- Вызов возвращает `Unable to determine the target project`: сначала
  проверь, что `rootFolder` указывает на каталог открытого в Rider
  солюшена с `.sln`. Если `rootFolder` не передавался — повтори один
  раз с явными аргументами. Если `rootFolder` проверен, аргументы в
  вызове сформированы явно, но ошибка повторяется как при пустых
  аргументах — это сбой эмита аргументов на стороне клиента/модели:
  сервер и Rider исправны, grep-фолбэк не нужен и не поможет. Один
  повтор максимум, дальше сообщи пользователю, что вызовы доходят без
  аргументов.

## Проверки

- Компиляционная проверка без запуска Unity: `build_solution_start` →
  `build_solution_state`; проблемы — `get_project_problems` /
  `get_file_problems`. Не заменяет прогон тестов и игры.
