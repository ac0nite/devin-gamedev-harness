---
name: shortcut-ledger
description: >
  Собрать shortcut:-маркеры в таблицу долга: что упрощено, ceiling, upgrade,
  тег no-trigger. Read-only one-shot. Использовать для "shortcut ledger",
  "что отложено", "долг по упрощениям".
activation:
  class: manual
  priority: 40
  task_types: []
  packages: []
  namespaces: []
  path_patterns: []
  symbols: []
  conflicts: []
  negative_triggers: []
---

# Shortcut Ledger

Собрать `shortcut:`-маркеры в ledger осознанных упрощений. Ничего не менять.

## Скан

В корне целевого репозитория:

```bash
git grep -I --no-index --exclude-standard -nE '(//|#|/\*) ?shortcut:' -- '*.cs' '*.py' '*.js' '*.jsx' '*.ts' '*.tsx' '*.sh' '*.rb' '*.go' '*.rs' '*.java' '*.kt' '*.c' '*.cc' '*.cpp' '*.h' '*.hpp' '*.shader' '*.hlsl' '*.cginc' '*.compute'
```

`--no-index` нужен для untracked файлов, `--exclude-standard` пропускает
gitignore-вывод, `-I` — binary files. Pathspec ограничивает scan исходниками,
поэтому примеры из документации не попадают в вывод; trailing comment после
кода считается маркером. Для другого стека добавить префикс комментария в
regex и нужные расширения в pathspec.

Exit 1 означает «совпадений нет», не ошибку. Если `git` недоступен или
команда не запускается — сообщить и остановиться. Другие ошибки git —
показать и остановиться.

Каждое совпадение проверить по контексту: в ledger идут только комментарии о
перенесённом решении. Прозу о самом формате, примеры документации и keyboard
shortcut пропускать.

## Вывод

Таблица, одна строка на маркер:

| marker | что упрощено | ceiling | upgrade |
|---|---|---|---|
| `<file>:<line>` | `<что именно отложено>` | `<именованный предел>` | `<триггер апгрейда>` |

Формат комментария — `shortcut: <ceiling>, <upgrade>`; ceiling не содержит
запятых. Текст до первой запятой после `shortcut:` — ceiling, весь остаток —
upgrade (внутренние запятые upgrade сохраняются). «Что упрощено» восстановить
по коду рядом, если в комментарии не названо. Нет запятой или upgrade пуст —
добавить тег `no-trigger` в строку.

Финал строго: `<N> markers, <M> with no trigger` без точки. Если маркеров
нет: `No shortcut debt: clean ledger` без точки.

Граница: read-only, one-shot; файл с ledger создавать только по явному
запросу пользователя.
