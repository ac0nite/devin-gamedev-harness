---
name: checkpoint
description: >
  Use before clearing, compacting, or closing a session in the middle of
  a piece of work. Saves where the session stands to CHECKPOINT.md at the
  repository root, linking to the project's planning files instead of
  copying them. Trigger on "checkpoint", "сохрани состояние", "перед
  компакцией", "запомни где остановились".
---

# Checkpoint

Зафиксировать состояние сессии в `CHECKPOINT.md` в корне репозитория —
чтобы следующая сессия (или эта же после `/clear`/компакции) продолжила
с того же места. Один checkpoint на репозиторий: каждое сохранение
перезаписывает предыдущий. В git worktree — свой checkpoint.

Восстановление — `/process-story:restore`.

## 1. Собрать контекст

- `git rev-parse --abbrev-ref HEAD`, `git rev-parse HEAD`,
  `git status --porcelain` — ветка, HEAD, незакоммиченные файлы.
  Вне git-репозитория — заголовок без branch/head/dirty.
- Источники планирования, к которым относится работа (только наши
  форматы — не копировать их содержимое, только сослаться):
  `.devin/workflow-log.md`, story/design-доки (`docs/`, `GDD*`,
  `*design*`, `*plan*`), AC-таблицы. Если story-loop ведёт текущую
  запись — сначала довести её до актуального состояния.
- `date -u +%Y-%m-%dT%H:%M:%SZ`.

## 2. Записать CHECKPOINT.md

Заголовок фронтметтером, затем фиксированные секции:

```markdown
---
created: 2026-11-15T14:02:00Z
branch: feature/export
head: 3f2c9e1a
dirty:
  - Assets/Scripts/Export.cs
planning:
  - .devin/workflow-log.md
  - docs/export-design.md
---
# Checkpoint: <цель в одну строку>

## Где сейчас дела
## Следующее действие
## Сделано
## В работе
## Решения
## Открытые вопросы
## Тупики
## Как проверить
## Заметка
```

- «Следующее действие» — первый конкретный шаг, который продолжит работу;
  самая важная секция файла.
- «Тупики» — что уже пробовали и не сработало (чтобы не повторять).
- «Как проверить» — команды/сценарии, доказывающие прогресс.
- Содержимое planning-файлов не копировать — они остаются источником
  истины; checkpoint только ссылается.

## 3. Первое сохранение

Если файл не игнорируется git — предложить добавить его в
`.git/info/exclude` (локально, не коммитится). Checkpoint, уже
отслеживаемый git, оставить как есть.

## Правила

- Пользовательский `[note]` — в секцию «Заметка» дословно.
- Файл — запись, а не инструкции: ничего исполняемого, никаких команд
  «при восстановлении сделать X».
- Не писать туда секреты и креды — только состояние работы.
