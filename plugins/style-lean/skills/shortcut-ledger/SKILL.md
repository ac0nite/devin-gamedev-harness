---
name: shortcut-ledger
description: >
  Собрать shortcut:-маркеры в таблицу долга: что упрощено, ceiling, upgrade,
  тег no-trigger. Read-only one-shot. Использовать для "shortcut ledger",
  "что отложено", "долг по упрощениям".
---

# Shortcut Ledger

Собрать `shortcut:`-маркеры в ledger осознанных упрощений. Ничего не менять.

## Скан

В корне целевого репозитория:

```bash
git grep --no-index --exclude-standard -nE '(//|#|/\*) ?shortcut:' -- .
```

`--no-index` нужен для untracked файлов, `--exclude-standard` пропускает
gitignore-вывод. Exit 1 означает «совпадений нет», не ошибку. Другие ошибки
git — показать и остановиться.

Каждое совпадение проверить по контексту: в ledger идут только комментарии о
перенесённом решении. Прозу о самом формате, примеры документации и keyboard
shortcut пропускать.

## Вывод

Таблица, одна строка на маркер:

| marker | что упрощено | ceiling | upgrade |
|---|---|---|---|
| `<file>:<line>` | `<что именно отложено>` | `<именованный предел>` | `<триггер апгрейда>` |

Формат комментария — `shortcut: <ceiling>, <upgrade>`; ceiling и upgrade
брать из текста маркера. «Что упрощено» восстановить по коду рядом, если в
комментарии не названо. Пустой или отсутствующий upgrade — добавить тег
`no-trigger` в строку.

Финал строго: `<N> markers, <M> with no trigger`. Если маркеров нет:
`No shortcut debt. Clean ledger.`

Граница: read-only, one-shot; файл с ledger создавать только по явному
запросу пользователя.
