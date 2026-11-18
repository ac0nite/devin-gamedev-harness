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
  `/ide-rider:rider-navigating`.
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

## Проверки

- Компиляционная проверка без запуска Unity: `build_solution_start` →
  `build_solution_state`; проблемы — `get_project_problems` /
  `get_file_problems`. Не заменяет прогон тестов и игры.
